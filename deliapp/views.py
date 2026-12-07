"""
DELI AREPAS JD
Vistas principales de la aplicación.

Este archivo contiene la lógica que conecta los modelos, formularios,
plantillas, inventario, pedidos, pagos, PQR y paneles de administración.
"""

# =========================================================
# IMPORTACIONES
# =========================================================
import time

from django.core.cache import cache
import hashlib
import json
import re
import uuid
from datetime import timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

import requests

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import user_passes_test
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Sum, Q, F
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST

from .correos import enviar_correo_deli
from .forms import (
    PQRForm,
    validar_nombre_persona,
    validar_telefono,
    limpiar_texto,
    contiene_caracteres_de_control,
)
from .models import (
    PedidoEstado,
    cliente,
    detallepedido,
    pedido,
    pqr,
    producto,
)

User = get_user_model()


# =========================================================
# CONFIGURACIÓN GENERAL Y UTILIDADES
# =========================================================

# Los precios del proyecto se manejan en pesos colombianos enteros.
UNIDAD_COP = Decimal("1")
CIEN = Decimal("100")

# Límites compatibles con los DecimalField de ocho dígitos.
MINIMO_COP = Decimal("1")
MAXIMO_COP = Decimal("99999999")

# Límites de los campos del modelo cliente.
MAX_NOMBRE_CLIENTE = 50
MAX_TELEFONO_CLIENTE = 16
MAX_DIRECCION_CLIENTE = 120

# Límite de cantidad del modelo detallepedido.
MAX_CANTIDAD_DETALLE = 50


def _decimal(valor, defecto=None):
    """
    Convierte un dato a Decimal.

    Se utiliza para evitar errores de precisión al trabajar con dinero.
    """
    try:
        if valor is None or isinstance(valor, bool):
            return defecto

        numero = Decimal(str(valor).strip())

        if not numero.is_finite():
            return defecto

        return numero

    except (InvalidOperation, TypeError, ValueError, AttributeError):
        return defecto


def _dinero(valor):
    """
    Redondea un valor a pesos colombianos enteros.

    No utiliza centavos porque los campos monetarios del modelo
    están configurados con decimal_places=0.
    """
    numero = _decimal(valor)

    if numero is None:
        raise ValueError("El valor monetario no es válido.")

    return numero.quantize(
        UNIDAD_COP,
        rounding=ROUND_HALF_UP
    )


def _validar_precio(valor, permitir_cero=False):
    """
    Comprueba que un precio esté dentro del rango permitido.

    El precio debe ser de máximo ocho dígitos.
    """
    precio = _dinero(valor)

    minimo = Decimal("0") if permitir_cero else MINIMO_COP

    if precio < minimo or precio > MAXIMO_COP:
        raise ValueError(
            "El precio debe estar entre $1 y $99.999.999."
        )

    return precio


def _precio_con_descuento(precio, descuento):
    """
    Calcula el precio final aplicando el descuento del producto.
    """
    precio = _validar_precio(precio)

    descuento = _decimal(descuento)

    if descuento is None or descuento < 0 or descuento > CIEN:
        raise ValueError(
            "El descuento debe estar entre 0 y 100."
        )

    precio_final = _dinero(
        precio * (Decimal("1") - descuento / CIEN)
    )

    # El detalle del pedido exige un precio mínimo de $1.
    if precio_final < MINIMO_COP:
        raise ValueError(
            "El precio final no puede ser inferior a $1."
        )

    return _validar_precio(precio_final)


def _respuesta_error(mensaje, status=400):
    """Devuelve un error en formato JSON."""
    return JsonResponse(
        {"error": str(mensaje)},
        status=status
    )


def _leer_json(request):
    """
    Lee el cuerpo JSON de una solicitud y comprueba su estructura.
    """
    try:
        datos = json.loads(request.body or "{}")

    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError(
            "Los datos enviados no tienen un formato válido."
        )

    if not isinstance(datos, dict):
        raise ValueError(
            "Los datos enviados no son válidos."
        )

    return datos


def _validar_cantidad(cantidad):
    """Valida la cantidad permitida por cada detalle de pedido."""
    try:
        cantidad = int(cantidad)
    except (TypeError, ValueError):
        raise ValueError("La cantidad ingresada no es válida.")

    if cantidad < 1 or cantidad > MAX_CANTIDAD_DETALLE:
        raise ValueError(
            f"Cada producto debe tener entre 1 y "
            f"{MAX_CANTIDAD_DETALLE} unidades."
        )

    return cantidad


def _validar_direccion(direccion):
    """Valida la dirección según el límite del modelo cliente."""
    direccion = limpiar_texto(direccion)

    if not direccion:
        raise ValueError("La dirección de entrega es obligatoria.")

    if len(direccion) < 5 or len(direccion) > MAX_DIRECCION_CLIENTE:
        raise ValueError(
            "La dirección debe tener entre 5 y "
            f"{MAX_DIRECCION_CLIENTE} caracteres."
        )

    if contiene_caracteres_de_control(direccion):
        raise ValueError(
            "La dirección contiene caracteres no permitidos."
        )

    if not any(caracter.isalnum() for caracter in direccion):
        raise ValueError("Ingresa una dirección válida.")

    return direccion


def _validar_datos_cliente(nombre, telefono, direccion):
    """Valida los tres datos obligatorios para registrar un pedido."""
    try:
        nombre = validar_nombre_persona(
            limpiar_texto(nombre),
            minimo=3,
            maximo=MAX_NOMBRE_CLIENTE,
        )

        telefono = validar_telefono(
            limpiar_texto(telefono),
            minimo=7,
            maximo=MAX_TELEFONO_CLIENTE,
        )

        direccion = _validar_direccion(direccion)

    except ValidationError as error:
        raise ValueError("; ".join(error.messages))

    return nombre, telefono, direccion


# =========================================================
# PERMISOS Y ROLES
# =========================================================

def es_administrador(user):
    """Comprueba si el usuario tiene permisos de administrador."""
    return user.is_authenticated and user.is_superuser


def es_empleado(user):
    """Comprueba si el usuario es empleado y no es administrador."""
    return (
        user.is_authenticated
        and user.is_staff
        and not user.is_superuser
    )


def es_empleado_o_admin(user):
    """Permite el acceso a empleados y administradores."""
    return (
        user.is_authenticated
        and (user.is_staff or user.is_superuser)
    )


# Decoradores para proteger las vistas según el rol.
solo_administrador = user_passes_test(
    es_administrador,
    login_url="login"
)

solo_empleado = user_passes_test(
    es_empleado,
    login_url="login"
)

solo_empleado_o_admin = user_passes_test(
    es_empleado_o_admin,
    login_url="login"
)


def _obtener_rol_usuario(user):
    """Devuelve el nombre del rol a partir de los permisos de Django."""
    if user.is_superuser:
        return "ADMIN"

    if user.is_staff:
        return "EMPLEADO"

    return "CLIENTE"


def _asignar_rol_usuario(user, rol):
    """Asigna los permisos de Django correspondientes al rol."""
    rol = str(rol).strip().upper()

    if rol == "ADMIN":
        user.is_superuser = True
        user.is_staff = True

    elif rol == "EMPLEADO":
        user.is_superuser = False
        user.is_staff = True

    elif rol == "CLIENTE":
        user.is_superuser = False
        user.is_staff = False

    else:
        raise ValueError("El rol seleccionado no es válido.")


# =========================================================
# INVENTARIO Y ESTADOS DE PEDIDOS
# =========================================================

def _cambiar_estado_pedido_con_inventario(pedido_id, nuevo_estado):
    """
    Actualiza el estado de un pedido y sincroniza el inventario.

    Al cancelar un pedido, devuelve las unidades al inventario.
    Al reactivar un pedido cancelado, comprueba y reserva el stock.
    """
    if nuevo_estado not in PedidoEstado.values:
        raise ValueError("El estado seleccionado no es válido.")

    with transaction.atomic():

        pedido_actual = pedido.objects.select_for_update().get(
            id=pedido_id
        )

        estado_anterior = pedido_actual.estado

        if estado_anterior == nuevo_estado:
            return pedido_actual

        detalles = list(
            detallepedido.objects.filter(
                pedido=pedido_actual
            ).order_by("producto_id")
        )

        ids_productos = sorted({
            detalle.producto_id for detalle in detalles
        })

        productos_bloqueados = {
            prod.id: prod
            for prod in producto.objects.select_for_update().filter(
                id__in=ids_productos
            ).order_by("id")
        }

        if len(productos_bloqueados) != len(ids_productos):
            raise ValueError(
                "No se pudieron localizar todos los productos del pedido."
            )

        # Cancelación: devuelve el inventario reservado.
        if (
            estado_anterior != PedidoEstado.CANCELADO
            and nuevo_estado == PedidoEstado.CANCELADO
        ):
            for detalle in detalles:
                prod = productos_bloqueados[detalle.producto_id]
                prod.stock += detalle.cantidad

        # Reactivación: valida y vuelve a reservar el inventario.
        elif (
            estado_anterior == PedidoEstado.CANCELADO
            and nuevo_estado != PedidoEstado.CANCELADO
        ):
            for detalle in detalles:
                prod = productos_bloqueados[detalle.producto_id]

                if not prod.activo:
                    raise ValueError(
                        f'El producto "{prod.nombre}" está inactivo.'
                    )

                if detalle.cantidad > prod.stock:
                    raise ValueError(
                        f'Stock insuficiente para "{prod.nombre}". '
                        f"Disponibles: {prod.stock}; "
                        f"requeridas: {detalle.cantidad}."
                    )

            for detalle in detalles:
                prod = productos_bloqueados[detalle.producto_id]
                prod.stock -= detalle.cantidad

        for prod in productos_bloqueados.values():
            prod.save(update_fields=["stock"])

        pedido_actual.estado = nuevo_estado
        pedido_actual.save(update_fields=["estado"])

        return pedido_actual


def _reemplazar_detalles_pedido(
    pedido_id,
    cantidades,
    estado_nuevo,
    precios_personalizados=None
):
    """
    Sustituye los productos de un pedido y calcula nuevamente su total.

    El inventario anterior se devuelve antes de reservar las nuevas
    cantidades. Los cambios se ejecutan dentro de una transacción.

    Los precios personalizados solamente se aceptan desde las vistas
    administrativas protegidas por el decorador de administrador.
    """
    if estado_nuevo not in PedidoEstado.values:
        raise ValueError("El estado seleccionado no es válido.")

    if not cantidades:
        raise ValueError("El pedido debe contener al menos un producto.")

    precios_personalizados = precios_personalizados or {}

    with transaction.atomic():

        pedido_actual = pedido.objects.select_for_update().get(
            id=pedido_id
        )

        estado_anterior = pedido_actual.estado

        detalles_anteriores = list(
            detallepedido.objects.filter(
                pedido=pedido_actual
            ).order_by("producto_id")
        )

        ids_anteriores = {
            detalle.producto_id for detalle in detalles_anteriores
        }

        ids_nuevos = set(cantidades.keys())
        ids_involucrados = sorted(ids_anteriores | ids_nuevos)

        productos_bloqueados = {
            prod.id: prod
            for prod in producto.objects.select_for_update().filter(
                id__in=ids_involucrados
            ).order_by("id")
        }

        if len(productos_bloqueados) != len(ids_involucrados):
            raise ValueError(
                "Uno de los productos seleccionados ya no existe."
            )

        precios_historicos = {
            detalle.producto_id: _validar_precio(detalle.precioUnit)
            for detalle in detalles_anteriores
        }

        # Devolver las unidades del pedido anterior.
        if estado_anterior != PedidoEstado.CANCELADO:
            for detalle in detalles_anteriores:
                prod = productos_bloqueados[detalle.producto_id]
                prod.stock += detalle.cantidad

        nuevos_detalles = []
        nuevo_total = Decimal("0")

        for producto_id, cantidad in cantidades.items():

            try:
                producto_id = int(producto_id)
            except (TypeError, ValueError):
                raise ValueError("La identificación de un producto no es válida.")

            cantidad = _validar_cantidad(cantidad)
            prod = productos_bloqueados.get(producto_id)

            if prod is None:
                raise ValueError("Uno de los productos no existe.")

            es_producto_nuevo = producto_id not in ids_anteriores

            if es_producto_nuevo and not prod.activo:
                raise ValueError(
                    f'El producto "{prod.nombre}" está inactivo.'
                )

            if (
                estado_anterior == PedidoEstado.CANCELADO
                and estado_nuevo != PedidoEstado.CANCELADO
                and not prod.activo
            ):
                raise ValueError(
                    f'El producto "{prod.nombre}" está inactivo '
                    "y no se puede reactivar el pedido."
                )

            if producto_id in precios_personalizados:
                precio_final = _validar_precio(
                    precios_personalizados[producto_id]
                )

            elif producto_id in precios_historicos:
                precio_final = precios_historicos[producto_id]

            else:
                precio_final = _precio_con_descuento(
                    prod.precio,
                    prod.descuento
                )

            nuevos_detalles.append({
                "producto": prod,
                "cantidad": cantidad,
                "precio": precio_final,
            })

            nuevo_total += precio_final * cantidad

        nuevo_total = _validar_precio(nuevo_total)

        # No permitir reservar más unidades de las disponibles.
        if estado_nuevo != PedidoEstado.CANCELADO:
            for detalle in nuevos_detalles:
                prod = detalle["producto"]
                cantidad = detalle["cantidad"]

                if cantidad > prod.stock:
                    raise ValueError(
                        f'Stock insuficiente para "{prod.nombre}". '
                        f"Disponibles: {prod.stock}; "
                        f"requeridas: {cantidad}."
                    )

        # Sustituir los detalles antiguos.
        detallepedido.objects.filter(
            pedido=pedido_actual
        ).delete()

        for detalle in nuevos_detalles:

            prod = detalle["producto"]
            cantidad = detalle["cantidad"]
            precio_final = detalle["precio"]

            detalle_nuevo = detallepedido(
                pedido=pedido_actual,
                producto=prod,
                cantidad=cantidad,
                precioUnit=precio_final,
            )
            detalle_nuevo.full_clean()
            detalle_nuevo.save()

            if estado_nuevo != PedidoEstado.CANCELADO:
                prod.stock -= cantidad

        for prod in productos_bloqueados.values():
            prod.save(update_fields=["stock"])

        pedido_actual.estado = estado_nuevo
        pedido_actual.total = nuevo_total
        pedido_actual.full_clean()
        pedido_actual.save(update_fields=["estado", "total"])

        return pedido_actual


# =========================================================
# PÁGINA DE INICIO Y REGISTRO DE PQR
# =========================================================

def home_page(request):
    """
    Muestra la página principal y procesa el formulario de PQR.
    Si el usuario inició sesión, asocia la solicitud con su cuenta.
    """
    if request.method == "POST":

        form = PQRForm(request.POST)

        if form.is_valid():

            solicitud = form.save(commit=False)

            if request.user.is_authenticated:
                solicitud.solicitante = request.user

            solicitud.full_clean()
            solicitud.save()

            messages.success(
                request,
                "¡Mensaje enviado con éxito! Nos pondremos en contacto pronto."
            )

            return redirect("inicio")

        messages.error(
            request,
            "No se pudo enviar el mensaje. Verifica los datos ingresados."
        )

    else:
        form = PQRForm()

    productos_destacados = producto.objects.filter(
        activo=True
    ).order_by("-id")[:4]

    return render(
        request,
        "deliapp/index.html",
        {
            "form": form,
            "productos": productos_destacados,
        }
    )


# =========================================================
# MENÚ DE PRODUCTOS
# =========================================================

def menu_page(request):
    """Muestra los productos activos y las categorías disponibles."""
    productos = producto.objects.filter(
        activo=True
    ).order_by("nombre")

    categorias_bd = (
        producto.objects
        .filter(activo=True)
        .values_list("categoria", flat=True)
        .distinct()
    )

    categorias = ["Todos"] + list(categorias_bd)

    return render(
        request,
        "deliapp/menu.html",
        {
            "productos": productos,
            "categorias": categorias,
        }
    )


# =========================================================
# DETALLE DE PRODUCTO
# =========================================================

def detalle_producto(request, id):
    """Muestra la información de un producto activo."""
    prod = get_object_or_404(
        producto,
        id=id,
        activo=True
    )

    return render(
        request,
        "deliapp/detalle_producto.html",
        {"producto": prod}
    )


# =========================================================
# CREACIÓN DE PEDIDOS
# =========================================================

@require_POST
def crear_pedido(request):
    """
    Registra un pedido enviado desde el carrito.

    Comprueba los datos del cliente, productos, cantidades, precios
    y stock. La creación del pedido y el descuento del inventario
    se ejecutan en una única transacción.
    """
    try:
        datos = _leer_json(request)

        nombre, telefono, direccion = _validar_datos_cliente(
            datos.get("clienteNombre"),
            datos.get("telefono"),
            datos.get("direccion"),
        )

    except ValueError as error:
        return _respuesta_error(str(error))

    items = datos.get("items", [])

    if not isinstance(items, list) or not items:
        return _respuesta_error(
            "Tu carrito no contiene productos."
        )

    if len(items) > 50:
        return _respuesta_error(
            "El pedido supera el máximo de 50 referencias."
        )

    cantidades = {}

    for item in items:

        if not isinstance(item, dict):
            return _respuesta_error(
                "Hay un producto con información incorrecta."
            )

        try:
            producto_id = int(item.get("productoId"))
            cantidad = int(item.get("cantidad"))
        except (TypeError, ValueError):
            return _respuesta_error(
                "La identificación o cantidad de un producto no es válida."
            )

        if producto_id <= 0:
            return _respuesta_error(
                "Se encontró un producto con identificación inválida."
            )

        if cantidad < 1:
            return _respuesta_error(
                "La cantidad debe ser mayor que cero."
            )

        cantidades[producto_id] = (
            cantidades.get(producto_id, 0) + cantidad
        )

        if cantidades[producto_id] > MAX_CANTIDAD_DETALLE:
            return _respuesta_error(
                f"La cantidad máxima por producto es "
                f"{MAX_CANTIDAD_DETALLE}."
            )

    try:
        with transaction.atomic():

            productos_bloqueados = {
                prod.id: prod
                for prod in producto.objects.select_for_update().filter(
                    id__in=sorted(cantidades.keys())
                ).order_by("id")
            }

            if len(productos_bloqueados) != len(cantidades):
                raise ValueError(
                    "Uno o más productos ya no están disponibles."
                )

            total = Decimal("0")
            detalles_nuevos = []

            for producto_id, cantidad in cantidades.items():

                prod = productos_bloqueados[producto_id]

                if not prod.activo:
                    raise ValueError(
                        f'El producto "{prod.nombre}" ya no está disponible.'
                    )

                if cantidad > prod.stock:
                    raise ValueError(
                        f'Stock insuficiente para "{prod.nombre}". '
                        f"Disponibles: {prod.stock}."
                    )

                precio_final = _precio_con_descuento(
                    prod.precio,
                    prod.descuento
                )

                total += precio_final * cantidad

                detalles_nuevos.append({
                    "producto": prod,
                    "cantidad": cantidad,
                    "precio": precio_final,
                })

            total = _validar_precio(total)

            nuevo_cliente = cliente(
                nombre=nombre,
                telefono=telefono,
                direccion=direccion,
            )
            nuevo_cliente.full_clean()
            nuevo_cliente.save()

            nuevo_pedido = pedido(
                cliente=nuevo_cliente,
                total=total,
                estado=PedidoEstado.PENDIENTE,
            )
            nuevo_pedido.full_clean()
            nuevo_pedido.save()

            for detalle in detalles_nuevos:

                prod = detalle["producto"]
                cantidad = detalle["cantidad"]

                nuevo_detalle = detallepedido(
                    pedido=nuevo_pedido,
                    producto=prod,
                    cantidad=cantidad,
                    precioUnit=detalle["precio"],
                )
                nuevo_detalle.full_clean()
                nuevo_detalle.save()

                prod.stock -= cantidad
                prod.save(update_fields=["stock"])

        return JsonResponse(
            {
                "mensaje": "Pedido registrado correctamente.",
                "id": nuevo_pedido.id,
                "total": int(total),
            },
            status=201,
        )

    except ValidationError as error:
        return _respuesta_error(
            "; ".join(error.messages)
        )

    except ValueError as error:
        return _respuesta_error(str(error))

    except Exception:
        return _respuesta_error(
            "Ocurrió un error al registrar el pedido. "
            "Verifica los datos e inténtalo nuevamente.",
            status=500,
        )


# =========================================================
# PAGOS EN LÍNEA - WOMPI
# =========================================================

@require_POST
def api_iniciar_pago(request):
    """
    Prepara los datos necesarios para abrir el widget de Wompi.

    El monto se expresa en centavos para cumplir con el formato
    requerido por la pasarela de pagos.
    """
    try:
        datos = _leer_json(request)
        pedido_id = int(datos.get("pedidoId", 0))
    except (ValueError, TypeError):
        return _respuesta_error("ID de pedido inválido.")

    pedido_obj = (
        pedido.objects
        .select_related("cliente")
        .filter(id=pedido_id)
        .first()
    )

    if pedido_obj is None:
        return _respuesta_error(
            "El pedido no existe.",
            status=404
        )

    if pedido_obj.estado == PedidoEstado.CANCELADO:
        return _respuesta_error(
            "No puedes pagar un pedido cancelado."
        )

    wompi_public_key = getattr(
        settings,
        "WOMPI_PUBLIC_KEY",
        ""
    ).strip()

    wompi_integrity_secret = getattr(
        settings,
        "WOMPI_INTEGRITY_SECRET",
        ""
    ).strip()

    if not wompi_public_key or not wompi_integrity_secret:
        return _respuesta_error(
            "Falta configurar WOMPI_PUBLIC_KEY y "
            "WOMPI_INTEGRITY_SECRET en settings.py.",
            status=500
        )

    monto_cop = int(_validar_precio(pedido_obj.total))
    monto_centavos = monto_cop * 100

    referencia = (
        f"DELI-{pedido_obj.id}-{uuid.uuid4().hex[:6].upper()}"
    )

    cadena_firma = (
        f"{referencia}{monto_centavos}COP"
        f"{wompi_integrity_secret}"
    )

    firma_integridad = hashlib.sha256(
        cadena_firma.encode("utf-8")
    ).hexdigest()

    return JsonResponse({
        "ok": True,
        "pedido_id": pedido_obj.id,
        "public_key": wompi_public_key,
        "currency": "COP",
        "amount_in_cents": monto_centavos,
        "reference": referencia,
        "signature_integrity": firma_integridad,
        "customer_name": pedido_obj.cliente.nombre,
        "customer_phone": pedido_obj.cliente.telefono,
    })


def retorno_pago(request):
    """
    Consulta a Wompi para conocer el resultado de una transacción.

    El retorno del navegador no debe considerarse por sí solo
    una prueba de pago. Se comprueba la referencia y el monto.
    """
    pedido_id = request.GET.get("pedido_id", "").strip()
    transaction_id = request.GET.get("id", "").strip()

    if pedido_id.isdigit() and transaction_id:

        api_base = getattr(
            settings,
            "WOMPI_API_URL",
            "https://sandbox.wompi.co/v1"
        ).rstrip("/")

        try:
            resp = requests.get(
                f"{api_base}/transactions/{transaction_id}",
                headers={"Accept": "application/json"},
                timeout=10,
            )

            if resp.status_code == 200:

                data_tx = resp.json().get("data", {})
                status_tx = str(
                    data_tx.get("status", "")
                ).upper()

                referencia = str(
                    data_tx.get("reference", "")
                )

                moneda = str(
                    data_tx.get("currency", "")
                ).upper()

                monto_recibido = _decimal(
                    data_tx.get("amount_in_cents")
                )

                pedido_obj = pedido.objects.filter(
                    id=int(pedido_id)
                ).first()

                if pedido_obj is None:
                    messages.error(request, "El pedido no existe.")
                    return redirect("consultar_pedido")

                monto_esperado = (
                    int(_validar_precio(pedido_obj.total)) * 100
                )

                referencia_valida = (
                    referencia.startswith(
                        f"DELI-{pedido_obj.id}-"
                    )
                )

                monto_valido = (
                    monto_recibido is not None
                    and monto_recibido == Decimal(monto_esperado)
                )

                if (
                    status_tx == "APPROVED"
                    and moneda == "COP"
                    and referencia_valida
                    and monto_valido
                ):
                    with transaction.atomic():

                        pedido_bloqueado = (
                            pedido.objects
                            .select_for_update()
                            .filter(id=pedido_obj.id)
                            .first()
                        )

                        if (
                            pedido_bloqueado
                            and pedido_bloqueado.estado
                            == PedidoEstado.PENDIENTE
                        ):
                            pedido_bloqueado.estado = (
                                PedidoEstado.EN_PREPARACION
                            )
                            pedido_bloqueado.save(
                                update_fields=["estado"]
                            )

                    messages.success(
                        request,
                        "¡Pago aprobado! Tu pedido fue actualizado."
                    )
                    return redirect("consultar_pedido")

                if status_tx in ("DECLINED", "ERROR", "VOIDED"):
                    messages.error(
                        request,
                        f"El pago fue rechazado por Wompi ({status_tx}). "
                        "Tu pedido continúa pendiente."
                    )
                    return redirect("consultar_pedido")

                if status_tx == "APPROVED":
                    messages.error(
                        request,
                        "No fue posible validar los datos del pago."
                    )
                    return redirect("consultar_pedido")

        except requests.RequestException:
            messages.warning(
                request,
                "No pudimos verificar la transacción de inmediato. "
                "Consulta el estado de tu pedido en unos segundos."
            )
            return redirect("consultar_pedido")

        except (ValueError, TypeError):
            messages.error(
                request,
                "No fue posible validar la información del pago."
            )
            return redirect("consultar_pedido")

    messages.info(
        request,
        "Puedes consultar el estado de tu pedido aquí."
    )

    return redirect("consultar_pedido")


@csrf_exempt
@require_POST
def api_webhook_pago(request):
    """
    Recibe notificaciones de Wompi y actualiza el pedido.

    IMPORTANTE: esta vista debe complementarse con la verificación
    de la firma del evento según la configuración de Wompi.
    No se debe confiar únicamente en el contenido recibido.
    """
    try:
        evento = json.loads(request.body or "{}")

        transaccion = (
            evento.get("data", {})
            .get("transaction", {})
        )

        referencia = str(
            transaccion.get("reference", "")
        )

        status_tx = str(
            transaccion.get("status", "")
        ).upper()

        moneda = str(
            transaccion.get("currency", "")
        ).upper()

        monto_recibido = _decimal(
            transaccion.get("amount_in_cents")
        )

        partes = referencia.split("-")

        if (
            len(partes) < 3
            or partes[0] != "DELI"
            or not partes[1].isdigit()
            or status_tx != "APPROVED"
            or moneda != "COP"
            or monto_recibido is None
        ):
            return JsonResponse({"received": True})

        pedido_id = int(partes[1])

        with transaction.atomic():

            pedido_obj = (
                pedido.objects
                .select_for_update()
                .filter(id=pedido_id)
                .first()
            )

            if pedido_obj:

                monto_esperado = (
                    int(_validar_precio(pedido_obj.total)) * 100
                )

                if (
                    monto_recibido == Decimal(monto_esperado)
                    and pedido_obj.estado == PedidoEstado.PENDIENTE
                ):
                    pedido_obj.estado = PedidoEstado.EN_PREPARACION
                    pedido_obj.save(update_fields=["estado"])

        return JsonResponse({"received": True})

    except (json.JSONDecodeError, TypeError, ValueError):
        return _respuesta_error("Evento inválido.", status=400)

    except Exception:
        return _respuesta_error(
            "No fue posible procesar el evento.",
            status=500
        )




# =========================================================
# GESTIÓN DE PQR
# =========================================================

@solo_empleado_o_admin
def gestion_pqr_page(request):
    """
    Muestra las solicitudes PQR registradas.
    Permite consultar las pendientes, respondidas y recientes.
    """

    lista_pqrs = pqr.objects.all().order_by("-createdAt")

    hace_siete_dias = timezone.now() - timedelta(days=7)

    total_count = lista_pqrs.count()

    respondidas_count = lista_pqrs.filter(
        fecha_respuesta__isnull=False
    ).exclude(
        respuesta__isnull=True
    ).exclude(
        respuesta=""
    ).count()

    pendientes_count = total_count - respondidas_count

    recientes_count = lista_pqrs.filter(
        createdAt__gte=hace_siete_dias
    ).count()

    contexto = {
        "pqrs": lista_pqrs,
        "total_count": total_count,
        "recientes_count": recientes_count,
        "respondidas_count": respondidas_count,
        "pendientes_count": pendientes_count,
    }

    return render(
        request,
        "deliapp/gestion_pqr.html",
        contexto
    )


# =========================================================
# RESPONDER SOLICITUD PQR
# =========================================================

@solo_empleado_o_admin
@require_POST
def responder_pqr(request, id):
    """
    Permite que un empleado o administrador responda una PQR.

    Guarda:
    - La respuesta del equipo.
    - El usuario responsable.
    - La fecha y hora de respuesta.

    Después intenta enviar la respuesta al correo
    registrado en la cuenta vinculada a la solicitud.
    """

    solicitud = get_object_or_404(
        pqr.objects.select_related("solicitante"),
        id=id
    )

    # -----------------------------------------------------
    # LEER LOS DATOS JSON
    # -----------------------------------------------------

    try:
        data = _leer_json(request)

    except ValueError as error:
        return _respuesta_error(str(error))

    respuesta = limpiar_texto(
        data.get("respuesta", "")
    )

    # -----------------------------------------------------
    # VALIDAR LA RESPUESTA
    # -----------------------------------------------------

    if not respuesta:
        return _respuesta_error(
            "Debes escribir una respuesta."
        )

    if len(respuesta) < 10:
        return _respuesta_error(
            "La respuesta debe tener mínimo 10 caracteres."
        )

    if len(respuesta) > 200:
        return _respuesta_error(
            "La respuesta no puede superar los 200 caracteres."
        )

    if contiene_caracteres_de_control(respuesta):
        return _respuesta_error(
            "La respuesta contiene caracteres no permitidos."
        )

    if not any(caracter.isalpha() for caracter in respuesta):
        return _respuesta_error(
            "La respuesta debe contener al menos una letra."
        )

    # -----------------------------------------------------
    # GUARDAR LA RESPUESTA
    # -----------------------------------------------------

    solicitud.respuesta = respuesta
    solicitud.respondido_por = request.user
    solicitud.fecha_respuesta = timezone.now()

    try:
        solicitud.full_clean()

        solicitud.save(
            update_fields=[
                "respuesta",
                "respondido_por",
                "fecha_respuesta",
            ]
        )

    except ValidationError as error:
        return _respuesta_error(
            "; ".join(error.messages)
        )

    except Exception:
        return _respuesta_error(
            "No fue posible guardar la respuesta.",
            status=500
        )

    # -----------------------------------------------------
    # DATOS DEL RESPONSABLE
    # -----------------------------------------------------

    nombre_responsable = (
        request.user.get_full_name().strip()
        or request.user.username
    )

    fecha_formateada = timezone.localtime(
        solicitud.fecha_respuesta
    ).strftime("%d/%m/%Y %H:%M")

    # -----------------------------------------------------
    # ENVIAR CORREO AL CLIENTE
    # -----------------------------------------------------

    correo_enviado = False
    motivo_correo = ""

    if (
        solicitud.solicitante
        and solicitud.solicitante.email
    ):

        try:
            enviar_correo_deli(
                destinatario=solicitud.solicitante.email,

                titulo=f"Respuesta a tu PQR #{solicitud.id}",

                mensaje=(
                    f"Hola {solicitud.nombre}, "
                    "el equipo de Deli Arepas JD ha respondido "
                    "tu solicitud."
                ),

                nombre=solicitud.nombre,

                detalle=(
                    f"Número de PQR: #{solicitud.id}\n\n"
                    f"Tu mensaje: {solicitud.mensaje}\n\n"
                    f"Respuesta del equipo: {solicitud.respuesta}\n\n"
                    f"Respondido por: {nombre_responsable}\n"
                    f"Fecha: {fecha_formateada}"
                ),

                nota=(
                    "Gracias por comunicarte con Deli Arepas JD."
                )
            )

            correo_enviado = True

        except Exception:
            motivo_correo = (
                "La respuesta quedó guardada, pero no fue posible "
                "enviar el correo al cliente."
            )

    else:
        motivo_correo = (
            "La solicitud no está vinculada a una cuenta con "
            "correo registrado. La respuesta quedó guardada, "
            "pero no se pudo enviar por correo."
        )

    # -----------------------------------------------------
    # RESULTADO PARA JAVASCRIPT
    # -----------------------------------------------------

    if correo_enviado:
        mensaje_resultado = (
            "La respuesta fue registrada y enviada "
            "al correo del cliente."
        )
    else:
        mensaje_resultado = (
            f"La respuesta fue registrada. {motivo_correo}"
        )

    return JsonResponse({
        "status": "success",
        "message": mensaje_resultado,
        "correo_enviado": correo_enviado,
        "respuesta": solicitud.respuesta,
        "respondido_por": nombre_responsable,
        "fecha_respuesta": fecha_formateada,
    })


# =========================================================
# EDICIÓN DE PQR BLOQUEADA
# =========================================================

@solo_empleado_o_admin
@require_POST
def editar_pqr(request, id):
    """
    Impide modificar el mensaje original enviado por el cliente.
    """

    get_object_or_404(pqr, id=id)

    return _respuesta_error(
        "No puedes modificar la solicitud original del cliente. "
        "Utiliza la sección de respuestas.",
        status=405
    )


# =========================================================
# ELIMINACIÓN DE PQR
# =========================================================

@solo_administrador
@require_http_methods(["POST", "DELETE"])
def eliminar_pqr(request, id):
    """
    Permite eliminar una solicitud PQR únicamente al administrador.
    """

    solicitud = get_object_or_404(
        pqr,
        id=id
    )

    solicitud.delete()

    return JsonResponse({
        "status": "success",
        "message": "La solicitud fue eliminada correctamente.",
    })


@solo_empleado_o_admin
@require_POST
def responder_pqr(request, id):
    """
    Registra la respuesta de un empleado o administrador.

    Guarda el usuario responsable y la fecha. Después intenta enviar
    la respuesta al correo de la cuenta vinculada a la PQR.
    """
    solicitud = get_object_or_404(pqr, id=id)

    try:
        data = _leer_json(request)
    except ValueError as error:
        return _respuesta_error(str(error))

    respuesta = limpiar_texto(data.get("respuesta"))

    if not respuesta:
        return _respuesta_error("La respuesta es obligatoria.")

    if len(respuesta) < 10:
        return _respuesta_error(
            "La respuesta debe tener mínimo 10 caracteres."
        )

    if len(respuesta) > 200:
        return _respuesta_error(
            "La respuesta no puede superar los 200 caracteres."
        )

    if contiene_caracteres_de_control(respuesta):
        return _respuesta_error(
            "La respuesta contiene caracteres no permitidos."
        )

    patron = r"""[\w\s.,;:!?¡¿'"()\-]+"""

    if not re.fullmatch(patron, respuesta, flags=re.UNICODE):
        return _respuesta_error(
            "Utiliza únicamente letras, números, espacios "
            "y signos de puntuación básicos."
        )

    if not any(caracter.isalpha() for caracter in respuesta):
        return _respuesta_error(
            "La respuesta debe contener palabras."
        )

    # Guardar la respuesta y los datos del responsable.
    solicitud.respuesta = respuesta
    solicitud.respondido_por = request.user
    solicitud.fecha_respuesta = timezone.now()
    solicitud.full_clean()
    solicitud.save(
        update_fields=[
            "respuesta",
            "respondido_por",
            "fecha_respuesta",
        ]
    )

    nombre_responsable = (
        request.user.get_full_name().strip()
        or request.user.username
    )

    correo_enviado = False
    motivo_correo = ""

    # Enviar la respuesta al correo de la cuenta vinculada.
    if solicitud.solicitante and solicitud.solicitante.email:

        try:
            fecha = timezone.localtime(
                solicitud.fecha_respuesta
            ).strftime("%d/%m/%Y %H:%M")

            enviar_correo_deli(
                destinatario=solicitud.solicitante.email,
                titulo=f"Respuesta a tu PQR #{solicitud.id}",
                mensaje=(
                    f"Hola {solicitud.nombre}, "
                    "el equipo de Deli Arepas JD ha respondido tu solicitud."
                ),
                nombre=solicitud.nombre,
                detalle=(
                    f"Número de PQR: #{solicitud.id}\n\n"
                    f"Tu mensaje: {solicitud.mensaje}\n\n"
                    f"Respuesta del equipo: {solicitud.respuesta}\n\n"
                    f"Respondido por: {nombre_responsable}\n"
                    f"Fecha: {fecha}"
                ),
                nota="Gracias por comunicarte con Deli Arepas JD."
            )

            correo_enviado = True

        except Exception:
            motivo_correo = (
                "No se pudo enviar el correo al cliente. "
                "La respuesta sí quedó guardada."
            )

    else:
        motivo_correo = (
            "La PQR no está vinculada a una cuenta con correo registrado. "
            "La respuesta quedó guardada, pero no se envió por correo."
        )

    mensaje_resultado = (
        "La respuesta fue registrada y enviada al correo del cliente."
        if correo_enviado
        else f"La respuesta fue registrada. {motivo_correo}"
    )

    return JsonResponse({
        "status": "success",
        "message": mensaje_resultado,
        "correo_enviado": correo_enviado,
        "respuesta": solicitud.respuesta,
        "respondido_por": nombre_responsable,
        "fecha_respuesta": timezone.localtime(
            solicitud.fecha_respuesta
        ).strftime("%d/%m/%Y %H:%M"),
    })


# =========================================================
# EDICIÓN DE PQR BLOQUEADA
# =========================================================

@solo_empleado_o_admin
@require_POST
def editar_pqr(request, id):
    """Impide modificar el mensaje original enviado por el cliente."""
    get_object_or_404(pqr, id=id)

    return _respuesta_error(
        "No puedes modificar la solicitud original del cliente. "
        "Utiliza la sección de respuestas.",
        status=405
    )


# =========================================================
# ELIMINACIÓN DE PQR
# =========================================================

@solo_administrador
@require_http_methods(["POST", "DELETE"])
def eliminar_pqr(request, id):
    """Permite que únicamente un administrador elimine una PQR."""
    solicitud = get_object_or_404(pqr, id=id)
    solicitud.delete()

    return JsonResponse({
        "status": "success",
        "message": "La solicitud fue eliminada correctamente.",
    })


# =========================================================
# ESTADÍSTICAS DEL NEGOCIO
# =========================================================

def _obtener_estadisticas():
    """Calcula los indicadores generales del panel administrativo."""
    total_usuarios = User.objects.count()

    total_productos = producto.objects.filter(
        activo=True
    ).count()

    total_pedidos = pedido.objects.count()

    ventas = pedido.objects.exclude(
        estado=PedidoEstado.CANCELADO
    ).aggregate(
        total=Sum("total")
    )["total"] or Decimal("0")

    return {
        "usuarios": total_usuarios,
        "productos": total_productos,
        "pedidos": total_pedidos,
        "ventas": int(_dinero(ventas)),
    }


@solo_administrador
def api_stats(request):
    """Entrega las estadísticas del negocio en formato JSON."""
    return JsonResponse(_obtener_estadisticas())


@solo_administrador
def admin_dashboard(request):
    """Muestra estadísticas, ventas semanales y pedidos recientes."""
    hoy = timezone.localdate()
    inicio_semana = hoy - timedelta(days=6)

    stats = _obtener_estadisticas()
    total_pedidos = stats["pedidos"]

    ventas_semana = []

    for desplazamiento in range(7):

        fecha = inicio_semana + timedelta(days=desplazamiento)

        total_dia = pedido.objects.filter(
            createdAt__date=fecha
        ).exclude(
            estado=PedidoEstado.CANCELADO
        ).aggregate(
            total=Sum("total")
        )["total"] or Decimal("0")

        ventas_semana.append({
            "fecha": fecha.strftime("%d/%m"),
            "dia": fecha.strftime("%a").capitalize(),
            "total": int(_dinero(total_dia)),
        })

    mayor_venta = max(
        (dia["total"] for dia in ventas_semana),
        default=0
    )

    for dia in ventas_semana:
        dia["porcentaje"] = (
            dia["total"] / mayor_venta * 100
            if mayor_venta else 0
        )

    estados_reporte = [
        {
            "nombre": "Pendientes",
            "codigo": PedidoEstado.PENDIENTE,
            "clase": "pending",
        },
        {
            "nombre": "En preparación",
            "codigo": PedidoEstado.EN_PREPARACION,
            "clase": "preparing",
        },
        {
            "nombre": "Entregados",
            "codigo": PedidoEstado.ENTREGADO,
            "clase": "delivered",
        },
        {
            "nombre": "Cancelados",
            "codigo": PedidoEstado.CANCELADO,
            "clase": "cancelled",
        },
    ]

    for estado in estados_reporte:

        estado["cantidad"] = pedido.objects.filter(
            estado=estado["codigo"]
        ).count()

        estado["porcentaje"] = (
            estado["cantidad"] / total_pedidos * 100
            if total_pedidos else 0
        )

    productos_destacados = (
        detallepedido.objects
        .filter(
            pedido__estado__in=[
                PedidoEstado.PENDIENTE,
                PedidoEstado.EN_PREPARACION,
                PedidoEstado.ENTREGADO,
            ]
        )
        .values("producto__nombre")
        .annotate(
            unidades=Sum("cantidad"),
            ingresos=Sum(F("cantidad") * F("precioUnit"))
        )
        .order_by("-unidades")[:5]
    )

    pedidos_recientes = (
        pedido.objects
        .select_related("cliente")
        .prefetch_related("detallepedido__producto")
        .order_by("-createdAt")[:5]
    )

    return render(
        request,
        "deliapp/admin_dashboard.html",
        {
            "stats": stats,
            "pedidos_recientes": pedidos_recientes,
            "ventas_semana": ventas_semana,
            "estados_reporte": estados_reporte,
            "productos_destacados": productos_destacados,
            "total_pedidos_reporte": total_pedidos,
            "fecha_actual": hoy,
            "mayor_venta": mayor_venta,
        }
    )


# =========================================================
# GESTIÓN DE USUARIOS
# =========================================================

@solo_administrador
def usuarios_page(request):
    """Muestra la página de administración de usuarios."""
    return render(request, "deliapp/usuarios.html")


@solo_administrador
@require_http_methods(["GET", "PUT", "DELETE"])
def api_usuarios(request):
    """
    API administrativa para listar, editar y eliminar usuarios.

    Protege la cuenta del administrador que está usando el sistema
    y evita eliminar o degradar al último administrador.
    """
    if request.method == "GET":

        lista = []

        usuarios = User.objects.all().order_by("id")

        for usuario_obj in usuarios:

            nombre_completo = (
                usuario_obj.get_full_name().strip()
                or usuario_obj.username
            )

            lista.append({
                "id": usuario_obj.id,
                "nombre": nombre_completo,
                "email": usuario_obj.email or "",
                "rol": _obtener_rol_usuario(usuario_obj),
                "createdAt": (
                    usuario_obj.date_joined.isoformat()
                    if hasattr(usuario_obj, "date_joined")
                    else ""
                ),
            })

        return JsonResponse(lista, safe=False)

    if request.method == "PUT":

        try:
            body = _leer_json(request)
        except ValueError as error:
            return _respuesta_error(str(error))

        user_id = body.get("id")
        nombre = limpiar_texto(body.get("nombre", ""))
        email = str(body.get("email", "")).strip().lower()
        rol = str(body.get("rol", "CLIENTE")).strip().upper()

        if not user_id or not nombre or not email:
            return _respuesta_error(
                "Nombre y correo electrónico son obligatorios."
            )

        if len(nombre) > 50:
            return _respuesta_error(
                "El nombre no puede superar los 50 caracteres."
            )

        if rol not in ("ADMIN", "EMPLEADO", "CLIENTE"):
            return _respuesta_error("El rol seleccionado no es válido.")

        try:
            validar_nombre_persona(
                nombre,
                minimo=2,
                maximo=50,
            )
            validate_email(email)
        except ValidationError as error:
            return _respuesta_error("; ".join(error.messages))

        usuario_obj = User.objects.filter(id=user_id).first()

        if usuario_obj is None:
            return _respuesta_error(
                "Usuario no encontrado.",
                status=404
            )

        if (
            usuario_obj.is_superuser
            and rol != "ADMIN"
            and User.objects.filter(is_superuser=True).count() <= 1
        ):
            return _respuesta_error(
                "No puedes quitar el rol al último administrador del sistema."
            )

        if User.objects.filter(
            email__iexact=email
        ).exclude(
            id=usuario_obj.id
        ).exists():
            return _respuesta_error(
                "Ya existe otra cuenta con ese correo electrónico."
            )

        usuario_obj.first_name = nombre
        usuario_obj.last_name = ""
        usuario_obj.email = email

        _asignar_rol_usuario(usuario_obj, rol)
        usuario_obj.full_clean()
        usuario_obj.save()

        return JsonResponse({
            "id": usuario_obj.id,
            "nombre": nombre,
            "email": usuario_obj.email,
            "rol": _obtener_rol_usuario(usuario_obj),
        })

    if request.method == "DELETE":

        user_id = request.GET.get("id")

        if not user_id:
            try:
                body = _leer_json(request)
                user_id = body.get("id")
            except ValueError:
                user_id = None

        if not user_id:
            return _respuesta_error("ID de usuario requerido.")

        if str(request.user.id) == str(user_id):
            return _respuesta_error(
                "No puedes eliminar tu propia cuenta mientras "
                "tienes la sesión iniciada."
            )

        usuario_obj = User.objects.filter(id=user_id).first()

        if usuario_obj is None:
            return _respuesta_error(
                "Usuario no encontrado.",
                status=404
            )

        if (
            usuario_obj.is_superuser
            and User.objects.filter(is_superuser=True).count() <= 1
        ):
            return _respuesta_error(
                "No puedes eliminar al último administrador del sistema."
            )

        try:
            from django.db import connection
            from .models import usuario as UsuarioLegacy

            correo_usuario = (usuario_obj.email or "").strip().lower()

            with transaction.atomic():
                # Si la tabla deliapp_pqr tiene columnas hacia auth_user, las desvincula primero;
                # si alguna columna aún no existe en PostgreSQL, continúa sin romper la eliminación.
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT column_name
                        FROM information_schema.columns
                        WHERE table_name = 'deliapp_pqr'
                          AND column_name IN ('solicitante_id', 'respondido_por_id')
                        """
                    )
                    columnas_pqr = {fila[0] for fila in cursor.fetchall()}

                    if "solicitante_id" in columnas_pqr:
                        cursor.execute(
                            "UPDATE deliapp_pqr SET solicitante_id = NULL WHERE solicitante_id = %s",
                            [usuario_obj.id],
                        )
                    if "respondido_por_id" in columnas_pqr:
                        cursor.execute(
                            "UPDATE deliapp_pqr SET respondido_por_id = NULL WHERE respondido_por_id = %s",
                            [usuario_obj.id],
                        )

                usuario_obj.delete()

                if correo_usuario:
                    UsuarioLegacy.objects.filter(email__iexact=correo_usuario).delete()

            return JsonResponse({
                "ok": True,
                "message": "Usuario eliminado correctamente."
            })

        except Exception as error:
            return _respuesta_error(
                f"No se pudo eliminar el usuario en la base de datos: {error}",
                status=400,
            )

# =========================================================
# CONSULTAR PEDIDO
# =========================================================

def consultar_pedido(request):
    """
    Permite consultar un pedido mediante su identificador
    y el teléfono registrado por el cliente.
    """
    pedido_encontrado = None
    error = None
    pedido_id = ""
    telefono = ""

    if request.method == "POST":

        pedido_id = request.POST.get("pedido_id", "").strip()
        telefono = request.POST.get("telefono", "").strip()

        if not pedido_id.isdigit() or not telefono:
            error = (
                "Ingresa un número de pedido y un teléfono válidos."
            )

        else:
            pedido_encontrado = (
                pedido.objects
                .select_related("cliente")
                .prefetch_related("detallepedido__producto")
                .filter(
                    id=int(pedido_id),
                    cliente__telefono=telefono
                )
                .first()
            )

            if pedido_encontrado is None:
                error = (
                    "No encontramos un pedido con esos datos. "
                    "Verifica el número y el teléfono registrado."
                )

    return render(
        request,
        "deliapp/consultar_pedido.html",
        {
            "pedido": pedido_encontrado,
            "error": error,
            "pedido_id": pedido_id,
            "telefono": telefono,
        }
    )


# =========================================================
# FACTURACIÓN - FUNCIONES AUXILIARES
# =========================================================

def obtener_estado_factura(estado):
    """Convierte el estado del pedido en un estado de facturación."""
    estados = {
        PedidoEstado.ENTREGADO: "Pagada",
        PedidoEstado.PENDIENTE: "Pendiente",
        PedidoEstado.CANCELADO: "Anulada",
        PedidoEstado.EN_PREPARACION: "Pendiente",
    }

    return estados.get(estado, "Pendiente")


def numero_factura(pedido_id):
    """Genera el número de factura a partir del ID del pedido."""
    return f"FAC-{str(pedido_id).zfill(3)}"


def _serializar_factura(pedido_obj):
    """Prepara los datos de una factura para mostrarlos en la plantilla."""
    productos_factura = []

    for detalle in pedido_obj.detallepedido.all():

        productos_factura.append({
            "nombre": detalle.producto.nombre,
            "cantidad": detalle.cantidad,
            "precio": detalle.precioUnit,
            "subtotal": detalle.cantidad * detalle.precioUnit,
        })

    return {
        "pedido": pedido_obj,
        "numero": numero_factura(pedido_obj.id),
        "cliente": pedido_obj.cliente.nombre,
        "fecha": pedido_obj.createdAt,
        "total": pedido_obj.total,
        "estado": obtener_estado_factura(pedido_obj.estado),
        "metodo": "Wompi / Por confirmar",
        "productos": productos_factura,
    }


# =========================================================
# LISTAR FACTURAS
# =========================================================

@solo_empleado_o_admin
def facturacion(request):
    """Lista las facturas y permite buscar por número, cliente o teléfono."""
    busqueda = request.GET.get("buscar", "").strip()
    filtro = request.GET.get("estado", "Todas")

    pedidos_qs = (
        pedido.objects
        .select_related("cliente")
        .prefetch_related("detallepedido__producto")
        .order_by("-createdAt")
    )

    if busqueda:

        if busqueda.upper().startswith("FAC-"):

            numero = busqueda.upper().replace("FAC-", "").strip()

            if numero.isdigit():
                pedidos_qs = pedidos_qs.filter(id=int(numero))
            else:
                pedidos_qs = pedidos_qs.none()

        elif busqueda.isdigit():
            pedidos_qs = pedidos_qs.filter(
                Q(id=int(busqueda))
                | Q(cliente__nombre__icontains=busqueda)
                | Q(cliente__telefono__icontains=busqueda)
            )

        else:
            pedidos_qs = pedidos_qs.filter(
                Q(cliente__nombre__icontains=busqueda)
                | Q(cliente__telefono__icontains=busqueda)
            )

    if filtro == "Pagadas":
        pedidos_qs = pedidos_qs.filter(
            estado=PedidoEstado.ENTREGADO
        )

    elif filtro == "Pendientes":
        pedidos_qs = pedidos_qs.filter(
            estado__in=[
                PedidoEstado.PENDIENTE,
                PedidoEstado.EN_PREPARACION,
            ]
        )

    elif filtro == "Anuladas":
        pedidos_qs = pedidos_qs.filter(
            estado=PedidoEstado.CANCELADO
        )

    total_facturas = pedido.objects.count()

    pagadas = pedido.objects.filter(
        estado=PedidoEstado.ENTREGADO
    ).count()

    pendientes = pedido.objects.filter(
        estado__in=[
            PedidoEstado.PENDIENTE,
            PedidoEstado.EN_PREPARACION,
        ]
    ).count()

    anuladas = pedido.objects.filter(
        estado=PedidoEstado.CANCELADO
    ).count()

    total_facturado = pedido.objects.filter(
        estado=PedidoEstado.ENTREGADO
    ).aggregate(
        total=Sum("total")
    )["total"] or Decimal("0")

    facturas = [
        _serializar_factura(p)
        for p in pedidos_qs
    ]

    factura_seleccionada = None
    factura_id = request.GET.get("ver")

    if factura_id and factura_id.isdigit():

        factura_obj = (
            pedido.objects
            .select_related("cliente")
            .prefetch_related("detallepedido__producto")
            .filter(id=int(factura_id))
            .first()
        )

        if factura_obj:
            factura_seleccionada = _serializar_factura(factura_obj)

    return render(
        request,
        "deliapp/facturacion.html",
        {
            "facturas": facturas,
            "total_facturas": total_facturas,
            "pagadas": pagadas,
            "pendientes": pendientes,
            "anuladas": anuladas,
            "total_facturado": total_facturado,
            "busqueda": busqueda,
            "filtro": filtro,
            "factura_seleccionada": factura_seleccionada,
        }
    )


# =========================================================
# EDITAR FACTURA
# =========================================================

@solo_administrador
def editar_factura(request, pedido_id):
    """
    Permite editar los datos del cliente, productos y estado
    de una factura. La modificación del pedido actualiza el stock.
    """
    factura_obj = get_object_or_404(
        pedido.objects.select_related(
            "cliente"
        ).prefetch_related(
            "detallepedido__producto"
        ),
        id=pedido_id
    )

    productos_disponibles = producto.objects.filter(
        activo=True
    ).order_by("nombre")

    if request.method == "POST":

        cliente_nombre = limpiar_texto(
            request.POST.get("cliente", "")
        )

        telefono = limpiar_texto(
            request.POST.get("telefono", "")
        )

        direccion = limpiar_texto(
            request.POST.get("direccion", "")
        )

        estado = request.POST.get("estado", "").strip()

        productos_ids = request.POST.getlist("producto_id[]")
        cantidades_raw = request.POST.getlist("cantidad[]")

        try:
            cliente_nombre, telefono, direccion = (
                _validar_datos_cliente(
                    cliente_nombre,
                    telefono,
                    direccion,
                )
            )

            if estado not in PedidoEstado.values:
                raise ValueError("El estado seleccionado no es válido.")

            if len(productos_ids) != len(cantidades_raw):
                raise ValueError(
                    "La información de los productos está incompleta."
                )

            nuevas_cantidades = {}

            for p_id_str, cant_str in zip(
                productos_ids,
                cantidades_raw
            ):
                if not p_id_str:
                    continue

                try:
                    p_id = int(p_id_str)
                    cantidad = int(cant_str)
                except (TypeError, ValueError):
                    raise ValueError(
                        "Las cantidades ingresadas no son válidas."
                    )

                if p_id <= 0 or cantidad < 0:
                    raise ValueError(
                        "Los productos y cantidades ingresados no son válidos."
                    )

                if cantidad == 0:
                    continue

                nuevas_cantidades[p_id] = (
                    nuevas_cantidades.get(p_id, 0) + cantidad
                )

                if nuevas_cantidades[p_id] > MAX_CANTIDAD_DETALLE:
                    raise ValueError(
                        f"La cantidad máxima por producto es "
                        f"{MAX_CANTIDAD_DETALLE}."
                    )

            if not nuevas_cantidades:
                raise ValueError(
                    "El pedido debe contener al menos un producto."
                )

            with transaction.atomic():

                cliente_obj = cliente.objects.select_for_update().get(
                    id=factura_obj.cliente_id
                )

                cliente_obj.nombre = cliente_nombre
                cliente_obj.telefono = telefono
                cliente_obj.direccion = direccion
                cliente_obj.full_clean()
                cliente_obj.save(
                    update_fields=[
                        "nombre",
                        "telefono",
                        "direccion",
                    ]
                )

                _reemplazar_detalles_pedido(
                    pedido_id=factura_obj.id,
                    cantidades=nuevas_cantidades,
                    estado_nuevo=estado,
                )

            messages.success(
                request,
                f"La factura {numero_factura(factura_obj.id)} "
                "se actualizó correctamente."
            )

            return redirect("facturacion")

        except (ValueError, ValidationError) as error:

            if isinstance(error, ValidationError):
                mensaje = "; ".join(error.messages)
            else:
                mensaje = str(error)

            messages.error(request, mensaje)

        except Exception:
            messages.error(
                request,
                "No fue posible actualizar la factura. "
                "Verifica los datos e inténtalo nuevamente."
            )

    factura_obj.refresh_from_db()

    return render(
        request,
        "deliapp/editar_factura.html",
        {
            "factura": factura_obj,
            "numero_factura": numero_factura(factura_obj.id),
            "estados": PedidoEstado.choices,
            "productos_disponibles": productos_disponibles,
        }
    )


# =========================================================
# ELIMINAR FACTURA
# =========================================================

@solo_administrador
@require_POST
def eliminar_factura(request, pedido_id):
    """
    Elimina una factura y su pedido.

    Si el pedido no estaba cancelado, devuelve primero las unidades
    que estaban reservadas en el inventario.
    """
    try:
        with transaction.atomic():

            factura_obj = pedido.objects.select_for_update().get(
                id=pedido_id
            )

            detalles = list(
                detallepedido.objects.filter(
                    pedido=factura_obj
                ).order_by("producto_id")
            )

            if factura_obj.estado != PedidoEstado.CANCELADO:

                ids_productos = sorted({
                    detalle.producto_id for detalle in detalles
                })

                productos_bloqueados = {
                    prod.id: prod
                    for prod in producto.objects.select_for_update().filter(
                        id__in=ids_productos
                    ).order_by("id")
                }

                for detalle in detalles:
                    prod = productos_bloqueados.get(
                        detalle.producto_id
                    )

                    if prod:
                        prod.stock += detalle.cantidad

                for prod in productos_bloqueados.values():
                    prod.save(update_fields=["stock"])

            factura_obj.delete()

        messages.success(
            request,
            "La factura y su pedido asociado fueron eliminados correctamente."
        )

    except pedido.DoesNotExist:
        messages.error(request, "La factura no existe.")

    except Exception:
        messages.error(
            request,
            "No fue posible eliminar la factura."
        )

    return redirect("facturacion")


# =========================================================
# ADMINISTRACIÓN DE PEDIDOS
# =========================================================

@solo_administrador
def pedidos_admin(request):
    """Muestra todos los pedidos y permite filtrarlos."""
    busqueda = request.GET.get("buscar", "").strip()
    estado_filtro = request.GET.get("estado", "").strip()

    pedidos_lista = (
        pedido.objects
        .select_related("cliente")
        .prefetch_related("detallepedido__producto")
        .order_by("-createdAt", "-id")
    )

    if busqueda:

        filtros = (
            Q(cliente__nombre__icontains=busqueda)
            | Q(cliente__telefono__icontains=busqueda)
        )

        if busqueda.isdigit():
            filtros |= Q(id=int(busqueda))

        pedidos_lista = pedidos_lista.filter(filtros)

    if estado_filtro in PedidoEstado.values:
        pedidos_lista = pedidos_lista.filter(estado=estado_filtro)

    return render(
        request,
        "deliapp/pedidos_admin.html",
        {
            "pedidos": pedidos_lista,
            "busqueda": busqueda,
            "estado_filtro": estado_filtro,
            "estados": PedidoEstado.choices,
            "total_pedidos": pedido.objects.count(),
            "pendientes": pedido.objects.filter(
                estado=PedidoEstado.PENDIENTE
            ).count(),
            "en_preparacion": pedido.objects.filter(
                estado=PedidoEstado.EN_PREPARACION
            ).count(),
            "entregados": pedido.objects.filter(
                estado=PedidoEstado.ENTREGADO
            ).count(),
            "cancelados": pedido.objects.filter(
                estado=PedidoEstado.CANCELADO
            ).count(),
        }
    )


@solo_administrador
@require_POST
def actualizar_estado_pedido(request, pedido_id):
    """Actualiza el estado de un pedido desde el panel de administración."""
    nuevo_estado = request.POST.get("estado", "").strip()

    if nuevo_estado not in PedidoEstado.values:
        messages.error(request, "El estado seleccionado no es válido.")
        return redirect("pedidos_admin")

    try:
        pedido_actual = _cambiar_estado_pedido_con_inventario(
            pedido_id,
            nuevo_estado
        )

        messages.success(
            request,
            f"El pedido #{pedido_actual.id} fue actualizado correctamente."
        )

    except pedido.DoesNotExist:
        messages.error(request, "El pedido seleccionado no existe.")

    except ValueError as error:
        messages.error(request, str(error))

    except Exception:
        messages.error(
            request,
            "No fue posible actualizar el estado del pedido."
        )

    return redirect("pedidos_admin")


# =========================================================
# PANEL DE EMPLEADOS
# =========================================================

@solo_empleado_o_admin
def empleado_pedidos(request):
    """Muestra los pedidos y sus indicadores para los empleados."""
    pedidos_lista = (
        pedido.objects
        .select_related("cliente")
        .prefetch_related("detallepedido__producto")
        .order_by("-createdAt")
    )

    return render(
        request,
        "deliapp/empleado_pedidos.html",
        {
            "pedidos": pedidos_lista,
            "total_pedidos": pedidos_lista.count(),
            "pendientes": pedidos_lista.filter(
                estado=PedidoEstado.PENDIENTE
            ).count(),
            "preparacion": pedidos_lista.filter(
                estado=PedidoEstado.EN_PREPARACION
            ).count(),
            "completados": pedidos_lista.filter(
                estado=PedidoEstado.ENTREGADO
            ).count(),
        }
    )


@solo_empleado_o_admin
@require_http_methods(["PATCH"])
def api_empleado_actualizar_estado(request, pedido_id):
    """API para que un empleado actualice el estado de un pedido."""
    try:
        data = _leer_json(request)
    except ValueError as error:
        return _respuesta_error(str(error))

    nuevo_estado = str(data.get("estado", "")).strip()

    if nuevo_estado not in PedidoEstado.values:
        return _respuesta_error("El estado seleccionado no es válido.")

    try:
        pedido_actual = _cambiar_estado_pedido_con_inventario(
            pedido_id,
            nuevo_estado
        )

        return JsonResponse({
            "ok": True,
            "id": pedido_actual.id,
            "estado": pedido_actual.estado,
            "estado_display": pedido_actual.get_estado_display(),
        })

    except pedido.DoesNotExist:
        return _respuesta_error("El pedido no existe.", status=404)

    except ValueError as error:
        return _respuesta_error(str(error))

    except Exception:
        return _respuesta_error(
            "No fue posible actualizar el estado del pedido.",
            status=500
        )


# =========================================================
# SERIALIZACIÓN DE PEDIDOS
# =========================================================

def _serializar_pedido_gestion(pedido_obj):
    """Convierte un pedido y sus detalles a datos compatibles con JSON."""
    detalles = []

    #for det in pedido_obj.detallepedido.all().select_related("producto"): 
    #sirve para optimizar la consulta a la base de datos al traer los detalles del pedido junto con los productos relacionados en una sola consulta, evitando consultas adicionales para cada producto.
    for det in pedido_obj.detallepedido.all():

        detalles.append({
            "producto_id": det.producto_id,
            "nombre": det.producto.nombre,
            "cantidad": det.cantidad,
            "precio": int(_dinero(det.precioUnit)),
            "subtotal": int(_dinero(det.cantidad * det.precioUnit)),
        })

    return {
        "id": pedido_obj.id,
        "cliente": pedido_obj.cliente.nombre,
        "telefono": pedido_obj.cliente.telefono,
        "direccion": pedido_obj.cliente.direccion or "Sin dirección",
        "total": int(_dinero(pedido_obj.total)),
        "estado": pedido_obj.estado,
        #estado_display se utiliza para obtener la 
        # representación legible del estado del pedido,
        "estado_display": pedido_obj.get_estado_display(),
        "fecha": (
            pedido_obj.createdAt.isoformat()
            if pedido_obj.createdAt else ""
        ),
        "observaciones": pedido_obj.observaciones,
        "items": detalles,
        "cantidad_productos": sum(
            item["cantidad"] for item in detalles
        ),
    }


# =========================================================
# PANEL DE GESTIÓN DE PEDIDOS
# =========================================================

@solo_empleado_o_admin
def gestion_pedidos_page(request):
    """Muestra los pedidos y sus cantidades por estado."""
    pedidos = (
        pedido.objects
        .select_related("cliente")
        .prefetch_related("detallepedido__producto")
        .order_by("-createdAt")
    )

    total_pedidos = pedidos.count()

    pendientes = pedidos.filter(
        estado=PedidoEstado.PENDIENTE
    ).count()

    preparacion = pedidos.filter(
        estado=PedidoEstado.EN_PREPARACION
    ).count()

    entregados = pedidos.filter(
        estado=PedidoEstado.ENTREGADO
    ).count()

    cancelados = pedidos.filter(
        estado=PedidoEstado.CANCELADO
    ).count()

    contexto = {
        "pedidos": pedidos,
        "total_pedidos": total_pedidos,
        "pendientes": pendientes,
        "preparacion": preparacion,
        "en_preparacion": preparacion,
        "entregados": entregados,
        "completados": entregados,
        "cancelados": cancelados,
        #"estados": PedidoEstado.choices,sirve para que el
        #  front pueda mostrar los estados de los pedidos en un
        #  menú desplegable o en una lista, permitiendo al usuario 
        # seleccionar un estado específico para filtrar o actualizar
        #  el estado de un pedido.
        "estados": PedidoEstado.choices,
    }

    return render(
        request,
        "deliapp/gestion.html",
        contexto
    )


@solo_empleado_o_admin
@require_http_methods(["GET"])
def api_gestion_pedidos(request):
    """Devuelve todos los pedidos para la interfaz de gestión."""
    pedidos_qs = (
        pedido.objects
        .select_related("cliente")
        .prefetch_related("detallepedido__producto")
        .order_by("-createdAt")
    )

    lista = [
        _serializar_pedido_gestion(p)
        for p in pedidos_qs
    ]
    
    #return JsonResponse(lista, safe=False)
    #  indica que se está devolviendo una respuesta JSON 
    # con la lista de pedidos serializados. El parámetro safe=False 
    # permite que se devuelva una lista en lugar de un diccionario, 
    # lo cual es útil cuando se quiere enviar una colección de objetos 
    # en formato JSON.
    return JsonResponse(lista, safe=False)


# =========================================================
# PANEL DE CLIENTE
# =========================================================

def cliente_dashboard(request):
    """
    Muestra los pedidos asociados al nombre del usuario autenticado.

    NOTA: el modelo cliente actual no tiene una relación directa
    con el usuario de Django. Por eso esta consulta utiliza nombres.
    """
    if request.user.is_authenticated:

        nombre_cliente = (
            request.user.get_full_name().strip()
            or request.user.first_name.strip()
            or request.user.username
        )

        pedidos_cliente = (
            pedido.objects
            .select_related("cliente")
            .prefetch_related("detallepedido__producto")
            .filter(
                Q(cliente__nombre__iexact=nombre_cliente)
                | Q(cliente__nombre__iexact=request.user.username)
            )
            .order_by("-createdAt")
        )

    else:
        nombre_cliente = "Cliente"
        pedidos_cliente = pedido.objects.none()

    return render(
        request,
        "deliapp/cliente_dashboard.html",
        {
            "nombre_cliente": nombre_cliente,
            "pedidos": pedidos_cliente,
        }
    )


# =========================================================
# EDICIÓN AJAX DE PEDIDOS DESDE EL PANEL ADMINISTRATIVO
# =========================================================

@solo_administrador
#@require_http_methods(["GET", "POST"])
#  indica que esta vista solo acepta solicitudes GET y POST.
@require_http_methods(["GET", "POST"])
def api_editar_pedido_admin(request, pedido_id):
    """
    Consulta o actualiza un pedido desde el modal administrativo.

    GET: entrega la información del pedido y productos disponibles.
    POST: valida los cambios y actualiza detalles, total e inventario.
    """

    #pedido_actual = get_object_or_404 sirve para
    # obtener un objeto de la base de datos o devolver un error 404 
    # si no se encuentra. En este caso, se está obteniendo un objeto 
    # de tipo "pedido" con el id proporcionado (pedido_id). Además,
    #  se están utilizando select_related y prefetch_related para optimizar
    #  las consultas a la base de datos y traer información relacionada del
    #  cliente y los detalles del pedido junto con los productos asociados.
    pedido_actual = get_object_or_404(
        pedido.objects.select_related(
            "cliente"
        ).prefetch_related(
            #prefetch_related se utiliza para traer
            #  los detalles del pedido y los productos asociados a esos
            #  detalles en una sola consulta, lo que mejora el rendimiento 
            # al evitar consultas adicionales a la base de datos.
            "detallepedido__producto"
        ),
        id=pedido_id
    )

    # -----------------------------------------------------
    # CONSULTAR PEDIDO PARA EL MODAL
    # -----------------------------------------------------

    if request.method == "GET":

        detalles = []

        for detalle in pedido_actual.detallepedido.all():

            detalles.append({
                "producto_id": detalle.producto_id,
                "nombre": detalle.producto.nombre,
                "cantidad": detalle.cantidad,
                "precio": int(_dinero(detalle.precioUnit)),
                "descuento": 0,
            })

        productos_disponibles = producto.objects.filter(
            activo=True
        ).order_by("nombre")

        productos_json = [
            {
                "id": prod.id,
                "nombre": prod.nombre,
                "precio": int(_dinero(prod.precio)),
                #esta estructura es para que 
                # el front pueda mostrar el descuento en la edición del 
                # pedido 
                #prod.descuento or 0 es para que 
                # si el producto no tiene descuento, se muestre 0
                "descuento": int(prod.descuento or 0),
                "stock": prod.stock,
            }
            for prod in productos_disponibles
        ]

        return JsonResponse({
            "id": pedido_actual.id,
            "cliente": {
                "nombre": pedido_actual.cliente.nombre,
                "telefono": pedido_actual.cliente.telefono,
                "direccion": pedido_actual.cliente.direccion,
            },
            "estado": pedido_actual.estado,
            "estado_display": pedido_actual.get_estado_display(),
            "total": int(_dinero(pedido_actual.total)),
            "observaciones": pedido_actual.observaciones,
            "detalles": detalles,
            "productos": productos_json,
        })

    # -----------------------------------------------------
    # VALIDAR LOS DATOS RECIBIDOS
    # -----------------------------------------------------

    try:
        datos = _leer_json(request)
    except ValueError as error:
        return _respuesta_error(str(error))

    productos_recibidos = datos.get("productos", [])

    nuevo_estado = str(
        datos.get("estado", pedido_actual.estado)
    ).strip()

    if nuevo_estado not in PedidoEstado.values:
        return _respuesta_error(
            "El estado seleccionado no es válido."
        )

    if (
        not isinstance(productos_recibidos, list)
        or not productos_recibidos
    ):
        return _respuesta_error(
            "El pedido debe contener al menos un producto."
        )

    cantidades = {}
    precios_personalizados = {}

    for item in productos_recibidos:

        if not isinstance(item, dict):
            return _respuesta_error(
                "Hay un producto con información incorrecta."
            )

        try:
            producto_id = int(item.get("producto_id"))
            cantidad = _validar_cantidad(item.get("cantidad"))
            precio_base = _validar_precio(item.get("precio"))
            descuento = _decimal(item.get("descuento", 0))

        except (TypeError, ValueError) as error:
            return _respuesta_error(str(error))

        if descuento is None or descuento < 0 or descuento > CIEN:
            return _respuesta_error(
                "El descuento debe estar entre 0 y 100."
            )

        if producto_id <= 0:
            return _respuesta_error(
                "La identificación del producto no es válida."
            )

        if producto_id in cantidades:
            return _respuesta_error(
                "No repitas el mismo producto en varias filas."
            )

        try:
            precio_final = _precio_con_descuento(
                precio_base,
                descuento
            )
        except ValueError as error:
            return _respuesta_error(str(error))

        cantidades[producto_id] = cantidad
        precios_personalizados[producto_id] = precio_final

    if not cantidades:
        return _respuesta_error(
            "Agrega al menos un producto válido."
        )

    # -----------------------------------------------------
    # GUARDAR CAMBIOS DEL PEDIDO
    # -----------------------------------------------------

    try:
        pedido_actualizado = _reemplazar_detalles_pedido(
            pedido_id=pedido_id,
            cantidades=cantidades,
            estado_nuevo=nuevo_estado,
            precios_personalizados=precios_personalizados,
        )

        return JsonResponse({
            "ok": True,
            "mensaje": "El pedido fue actualizado correctamente.",
            "id": pedido_actualizado.id,
            "total": int(_dinero(pedido_actualizado.total)),
            "estado": pedido_actualizado.estado,
            "estado_display": pedido_actualizado.get_estado_display(),
        })

    except pedido.DoesNotExist:
        return _respuesta_error(
            "El pedido no existe.",
            status=404
        )

    except (ValueError, ValidationError) as error:
        if isinstance(error, ValidationError):
            mensaje = "; ".join(error.messages)
        else:
            mensaje = str(error)

        return _respuesta_error(mensaje)

    except Exception:
        return _respuesta_error(
            "Ocurrió un error al actualizar el pedido.",
            status=500
        )