"""
===============================================================================
DELI AREPAS JD
VISTAS PRINCIPALES DE LA APLICACIÓN
===============================================================================

Este módulo conecta los modelos, formularios y plantillas del proyecto.

FUNCIONALIDADES:
- Página principal y registro de PQR.
- Catálogo y detalle de productos.
- Creación y consulta de pedidos.
- Control transaccional del inventario.
- Integración de pagos con Wompi.
- Gestión y respuesta de PQR.
- Panel administrativo y estadísticas.
- Administración de usuarios.
- Facturación.
- Gestión de pedidos por administradores y empleados.
- Panel y cancelación de pedidos de clientes.

IMPORTANTE:
- Los precios se manejan en pesos colombianos enteros.
- Las operaciones de inventario se realizan dentro de transacciones.
- No se confía en precios ni totales enviados desde JavaScript.
- Las respuestas de PQR se guardan aunque falle el envío del correo.
- El modelo cliente todavía no tiene una relación directa con User.
  Por eso la identificación de pedidos del cliente se realiza mediante
  nombre y apellido, con la limitación de que no garantiza identidad única.
===============================================================================
"""

# =============================================================================
# IMPORTACIONES
# =============================================================================

import hashlib
import hmac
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
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import F, Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST

from .correos import enviar_correo_deli

from .forms import (
    PQRForm,
    contiene_caracteres_de_control,
    limpiar_texto,
    validar_nombre_persona,
    validar_telefono,
)

from .models import (
    MetodoPago,
    PedidoEstado,
    cliente,
    detallepedido,
    pedido,
    pqr,
    producto,
)

User = get_user_model()


# =============================================================================
# CONFIGURACIÓN GENERAL
# =============================================================================

UNIDAD_COP = Decimal("1")
CIEN = Decimal("100")

MINIMO_COP = Decimal("1")
MAXIMO_COP = Decimal("99999999")

# El campo cliente.nombre del modelo tiene max_length=30.
MAX_NOMBRE_CLIENTE = 30

MAX_TELEFONO_CLIENTE = 16
MAX_DIRECCION_CLIENTE = 120
MAX_CANTIDAD_DETALLE = 50

ESTADOS_PEDIDO = tuple(PedidoEstado.values)


# =============================================================================
# FUNCIONES AUXILIARES DE VALIDACIÓN Y CONVERSIÓN
# =============================================================================

def _decimal(valor, defecto=None):
    """
    Convierte un valor a Decimal sin utilizar números flotantes.

    Devuelve el valor indicado en defecto cuando el dato no es válido.
    """
    try:
        if valor is None or isinstance(valor, bool):
            return defecto

        numero = Decimal(str(valor).strip())

        if not numero.is_finite():
            return defecto

        return numero

    except (
        InvalidOperation,
        TypeError,
        ValueError,
        AttributeError,
    ):
        return defecto


def _dinero(valor):
    """
    Redondea un valor monetario a pesos colombianos enteros.

    Los modelos utilizan DecimalField con decimal_places=0.
    """
    numero = _decimal(valor)

    if numero is None:
        raise ValueError("El valor monetario no es válido.")

    return numero.quantize(
        UNIDAD_COP,
        rounding=ROUND_HALF_UP,
    )


def _validar_precio(valor, permitir_cero=False):
    """
    Valida un precio según los límites del modelo.

    Por defecto, el precio debe estar entre $1 y $99.999.999.
    permitir_cero=True se reserva para cálculos que expresamente
    admitan un resultado de cero.
    """
    precio = _dinero(valor)

    minimo = Decimal("0") if permitir_cero else MINIMO_COP

    if precio < minimo or precio > MAXIMO_COP:
        if permitir_cero:
            raise ValueError(
                "El valor debe estar entre $0 y $99.999.999."
            )

        raise ValueError(
            "El precio debe estar entre $1 y $99.999.999."
        )

    return precio


def _precio_con_descuento(precio, descuento):
    """
    Calcula el precio final de un producto aplicando su descuento.

    El resultado se redondea a pesos enteros.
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

    # detallepedido.precioUnit no permite valores inferiores a $1.
    if precio_final < MINIMO_COP:
        raise ValueError(
            "El precio final no puede ser inferior a $1."
        )

    return _validar_precio(precio_final)


def _respuesta_error(mensaje, status=400):
    """Devuelve un error con estructura JSON."""
    return JsonResponse(
        {"error": str(mensaje)},
        status=status,
    )


def _leer_json(request):
    """
    Lee y valida el cuerpo JSON de una solicitud.

    Todas las API que reciben JSON deben utilizar esta función.
    """
    try:
        datos = json.loads(request.body or "{}")

    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError(
            "Los datos enviados no tienen un formato válido."
        )

    if not isinstance(datos, dict):
        raise ValueError(
            "Los datos enviados no tienen una estructura válida."
        )

    return datos


def _validar_cantidad(cantidad):
    """Comprueba que la cantidad esté entre 1 y 50 unidades."""
    try:
        cantidad = int(cantidad)

    except (TypeError, ValueError):
        raise ValueError(
            "La cantidad ingresada no es válida."
        )

    if cantidad < 1 or cantidad > MAX_CANTIDAD_DETALLE:
        raise ValueError(
            f"Cada producto debe tener entre 1 y "
            f"{MAX_CANTIDAD_DETALLE} unidades."
        )

    return cantidad


def _validar_direccion(direccion):
    """
    Valida la dirección según el campo cliente.direccion.

    Se comprueba longitud, contenido y caracteres de control.
    """
    direccion = limpiar_texto(direccion)

    if not direccion:
        raise ValueError(
            "La dirección de entrega es obligatoria."
        )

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
        raise ValueError(
            "Ingresa una dirección válida."
        )

    return direccion


def _validar_datos_cliente(nombre, telefono, direccion):
    """
    Valida los datos del cliente enviados desde el carrito.

    El modelo actual almacena el nombre completo en cliente.nombre.
    No se inventa un campo adicional ni se modifica el modelo.
    """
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


def _validar_metodo_pago(valor):
    """Valida el método de pago permitido por el modelo pedido."""
    metodo = str(valor or MetodoPago.EFECTIVO).strip().upper()

    if metodo not in MetodoPago.values:
        raise ValueError(
            "El método de pago seleccionado no es válido."
        )

    return metodo


def _normalizar_id(valor, nombre="ID"):
    """Convierte un identificador en entero positivo."""
    try:
        identificador = int(valor)

    except (TypeError, ValueError):
        raise ValueError(f"{nombre} inválido.")

    if identificador <= 0:
        raise ValueError(f"{nombre} inválido.")

    return identificador


# =============================================================================
# PERMISOS Y ROLES
# =============================================================================

def es_administrador(user):
    """Solo permite el acceso a superusuarios."""
    return user.is_authenticated and user.is_superuser


def es_empleado(user):
    """Permite el acceso a empleados que no sean administradores."""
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


solo_administrador = user_passes_test(
    es_administrador,
    login_url="login",
)

solo_empleado = user_passes_test(
    es_empleado,
    login_url="login",
)

solo_empleado_o_admin = user_passes_test(
    es_empleado_o_admin,
    login_url="login",
)


def _obtener_rol_usuario(user):
    """Traduce los permisos de Django a los roles del proyecto."""
    if user.is_superuser:
        return "ADMIN"

    if user.is_staff:
        return "EMPLEADO"

    return "CLIENTE"


def _asignar_rol_usuario(user, rol):
    """Asigna los permisos correspondientes al rol seleccionado."""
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
        raise ValueError(
            "El rol seleccionado no es válido."
        )


# =============================================================================
# RELACIÓN TEMPORAL ENTRE CUENTA Y CLIENTE
# =============================================================================

def _pedidos_del_usuario(user):
    """
    Busca los pedidos que coinciden con el nombre de la cuenta.

    LIMITACIÓN DEL MODELO ACTUAL:
    cliente no tiene una ForeignKey hacia el usuario de Django.
    Por tanto, esta coincidencia por nombre y apellido no constituye
    una identificación inequívoca de propiedad.

    La solución definitiva requiere una relación cliente.usuario
    y una migración aprobada. Este archivo no modifica los modelos.
    """
    nombre = limpiar_texto(user.first_name or "")
    apellido = limpiar_texto(user.last_name or "")

    if not nombre:
        return pedido.objects.none()

    nombre_completo = limpiar_texto(
        f"{nombre} {apellido}"
    )

    coincidencias = Q(
        cliente__nombre__iexact=nombre_completo
    )

    coincidencias |= Q(
        cliente__nombre__iexact=nombre,
        cliente__apellido__iexact=apellido,
    )

    return pedido.objects.filter(coincidencias).distinct()


# =============================================================================
# INVENTARIO Y ESTADOS DE PEDIDOS
# =============================================================================

def _cambiar_estado_pedido_con_inventario(pedido_id, nuevo_estado):
    """
    Cambia el estado de un pedido y sincroniza las existencias.

    Reglas:
- Al cancelar un pedido activo, devuelve las unidades al inventario.
- Al reactivar un pedido cancelado, vuelve a reservar las unidades.
- Cambiar entre estados activos no modifica el inventario.
- Todas las operaciones se realizan en una transacción.
    """
    if nuevo_estado not in ESTADOS_PEDIDO:
        raise ValueError(
            "El estado seleccionado no es válido."
        )

    with transaction.atomic():

        pedido_actual = (
            pedido.objects
            .select_for_update()
            .get(id=pedido_id)
        )

        estado_anterior = pedido_actual.estado

        if estado_anterior == nuevo_estado:
            return pedido_actual

        detalles = list(
            detallepedido.objects
            .filter(pedido=pedido_actual)
            .order_by("producto_id")
        )

        ids_productos = sorted({
            detalle.producto_id
            for detalle in detalles
        })

        productos_bloqueados = {
            prod.id: prod
            for prod in (
                producto.objects
                .select_for_update()
                .filter(id__in=ids_productos)
                .order_by("id")
            )
        }

        if len(productos_bloqueados) != len(ids_productos):
            raise ValueError(
                "No se pudieron localizar todos los productos del pedido."
            )

        # Si se cancela un pedido activo, se devuelve el stock.
        if (
            estado_anterior != PedidoEstado.CANCELADO
            and nuevo_estado == PedidoEstado.CANCELADO
        ):
            for detalle in detalles:
                prod = productos_bloqueados[detalle.producto_id]
                prod.stock += detalle.cantidad

        # Si se reactiva un pedido cancelado, se reserva el stock.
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
    precios_personalizados=None,
):
    """
    Reemplaza los detalles de un pedido y calcula su nuevo total.

    El inventario anterior se devuelve antes de reservar las cantidades
    nuevas, siempre dentro de una transacción.

    Los precios personalizados se utilizan exclusivamente desde la
    vista administrativa protegida por solo_administrador.
    """
    if estado_nuevo not in ESTADOS_PEDIDO:
        raise ValueError(
            "El estado seleccionado no es válido."
        )

    if not cantidades:
        raise ValueError(
            "El pedido debe contener al menos un producto."
        )

    precios_personalizados = precios_personalizados or {}

    with transaction.atomic():

        pedido_actual = (
            pedido.objects
            .select_for_update()
            .get(id=pedido_id)
        )

        estado_anterior = pedido_actual.estado

        detalles_anteriores = list(
            detallepedido.objects
            .filter(pedido=pedido_actual)
            .order_by("producto_id")
        )

        ids_anteriores = {
            detalle.producto_id
            for detalle in detalles_anteriores
        }

        ids_nuevos = {
            _normalizar_id(producto_id, "Producto")
            for producto_id in cantidades.keys()
        }

        ids_involucrados = sorted(
            ids_anteriores | ids_nuevos
        )

        productos_bloqueados = {
            prod.id: prod
            for prod in (
                producto.objects
                .select_for_update()
                .filter(id__in=ids_involucrados)
                .order_by("id")
            )
        }

        if len(productos_bloqueados) != len(ids_involucrados):
            raise ValueError(
                "Uno de los productos seleccionados ya no existe."
            )

        # Se conservan los precios históricos de productos que ya estaban
        # incluidos en el pedido.
        precios_historicos = {
            detalle.producto_id: _validar_precio(
                detalle.precioUnit
            )
            for detalle in detalles_anteriores
        }

        # Se devuelve el inventario anterior si el pedido estaba activo.
        if estado_anterior != PedidoEstado.CANCELADO:
            for detalle in detalles_anteriores:
                prod = productos_bloqueados[detalle.producto_id]
                prod.stock += detalle.cantidad

        nuevos_detalles = []
        nuevo_total = Decimal("0")

        for producto_id_original, cantidad_original in cantidades.items():

            producto_id = _normalizar_id(
                producto_id_original,
                "Producto",
            )

            cantidad = _validar_cantidad(cantidad_original)

            prod = productos_bloqueados.get(producto_id)

            if prod is None:
                raise ValueError(
                    "Uno de los productos no existe."
                )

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
                    prod.descuento,
                )

            nuevos_detalles.append({
                "producto": prod,
                "cantidad": cantidad,
                "precio": precio_final,
            })

            nuevo_total += precio_final * cantidad

        nuevo_total = _validar_precio(nuevo_total)

        # Se verifica el stock antes de crear los nuevos detalles.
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

        # Se eliminan los detalles anteriores.
        detallepedido.objects.filter(
            pedido=pedido_actual
        ).delete()

        # Se crean los nuevos detalles y se reserva el inventario.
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
        pedido_actual.save(
            update_fields=["estado", "total"]
        )

        return pedido_actual


# =============================================================================
# PÁGINA DE INICIO Y REGISTRO DE PQR
# =============================================================================

def home_page(request):
    """
    Muestra la página de inicio y procesa el formulario de PQR.

    Si el usuario inició sesión, la solicitud queda vinculada a su cuenta.
    """
    if request.method == "POST":

        form = PQRForm(request.POST)

        if form.is_valid():

            try:
                solicitud = form.save(commit=False)

                if request.user.is_authenticated:
                    solicitud.solicitante = request.user

                solicitud.full_clean()
                solicitud.save()

                messages.success(
                    request,
                    "¡Mensaje enviado con éxito! "
                    "Nos pondremos en contacto pronto.",
                )

                return redirect("inicio")

            except ValidationError as error:
                for mensaje in error.messages:
                    form.add_error(None, mensaje)

            except Exception:
                form.add_error(
                    None,
                    "No fue posible registrar tu solicitud. "
                    "Inténtalo nuevamente.",
                )

        messages.error(
            request,
            "No se pudo enviar el mensaje. "
            "Verifica los datos ingresados.",
        )

    else:
        form = PQRForm()

    productos_destacados = (
        producto.objects
        .filter(activo=True)
        .order_by("-id")[:4]
    )

    return render(
        request,
        "deliapp/index.html",
        {
            "form": form,
            "productos": productos_destacados,
        },
    )


# =============================================================================
# MENÚ DE PRODUCTOS
# =============================================================================

def menu_page(request):
    """Muestra los productos activos y sus categorías."""
    productos = (
        producto.objects
        .filter(activo=True)
        .order_by("nombre")
    )

    categorias_unicas = {}
    for prod in productos:
        cat = limpiar_texto(prod.categoria or "")
        if cat:
            clave = cat.lower()
            if clave not in categorias_unicas:
                categorias_unicas[clave] = cat.capitalize()

    categorias = ["Todos"] + list(categorias_unicas.values())

    return render(
        request,
        "deliapp/menu.html",
        {
            "productos": productos,
            "categorias": categorias,
        },
    )

# =============================================================================
# DETALLE DE PRODUCTO
# =============================================================================

def detalle_producto(request, id):
    """Muestra el detalle de un producto que esté activo."""
    prod = get_object_or_404(
        producto,
        id=id,
        activo=True,
    )

    return render(
        request,
        "deliapp/detalle_producto.html",
        {"producto": prod},
    )


# =============================================================================
# CREACIÓN DE PEDIDOS
# =============================================================================

@require_POST
def crear_pedido(request):
    """
    Registra un pedido desde el carrito.

    El servidor vuelve a consultar los productos y calcula sus precios.
    Nunca utiliza como precio definitivo el valor enviado por JavaScript.
    """
    try:
        datos = _leer_json(request)

        nombre, telefono, direccion = _validar_datos_cliente(
            datos.get("clienteNombre"),
            datos.get("telefono"),
            datos.get("direccion"),
        )

        metodo_pago = _validar_metodo_pago(
            datos.get("metodoPago", MetodoPago.EFECTIVO)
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
            producto_id = _normalizar_id(
                item.get("productoId"),
                "Producto",
            )

            cantidad = _validar_cantidad(
                item.get("cantidad")
            )

        except ValueError as error:
            return _respuesta_error(str(error))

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
                for prod in (
                    producto.objects
                    .select_for_update()
                    .filter(id__in=sorted(cantidades.keys()))
                    .order_by("id")
                )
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
                        f'El producto "{prod.nombre}" '
                        "ya no está disponible."
                    )

                if cantidad > prod.stock:
                    raise ValueError(
                        f'Stock insuficiente para "{prod.nombre}". '
                        f"Disponibles: {prod.stock}."
                    )

                precio_final = _precio_con_descuento(
                    prod.precio,
                    prod.descuento,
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
                metodo_pago=metodo_pago,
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
                "ok": True,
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


# =============================================================================
# PAGOS EN LÍNEA - WOMPI
# =============================================================================

@require_POST
def api_iniciar_pago(request):
    """
    Genera los datos de integridad para abrir el widget de Wompi.

    Wompi recibe el monto en centavos, aunque el sistema almacena
    los valores en pesos colombianos enteros.
    """
    try:
        datos = _leer_json(request)
        pedido_id = _normalizar_id(
            datos.get("pedidoId"),
            "Pedido",
        )

    except ValueError as error:
        return _respuesta_error(str(error))

    pedido_obj = (
        pedido.objects
        .select_related("cliente")
        .filter(id=pedido_id)
        .first()
    )

    if pedido_obj is None:
        return _respuesta_error(
            "El pedido no existe.",
            status=404,
        )

    if pedido_obj.estado == PedidoEstado.CANCELADO:
        return _respuesta_error(
            "No puedes pagar un pedido cancelado."
        )

    wompi_public_key = str(
        getattr(settings, "WOMPI_PUBLIC_KEY", "")
    ).strip()

    wompi_integrity_secret = str(
        getattr(settings, "WOMPI_INTEGRITY_SECRET", "")
    ).strip()

    if not wompi_public_key or not wompi_integrity_secret:
        return _respuesta_error(
            "Falta configurar WOMPI_PUBLIC_KEY y "
            "WOMPI_INTEGRITY_SECRET en settings.py.",
            status=500,
        )

    try:
        monto_cop = int(
            _validar_precio(pedido_obj.total)
        )

    except ValueError as error:
        return _respuesta_error(str(error))

    monto_centavos = monto_cop * 100

    referencia = (
        f"DELI-{pedido_obj.id}-"
        f"{uuid.uuid4().hex[:8].upper()}"
    )

    cadena_firma = (
        f"{referencia}"
        f"{monto_centavos}"
        f"COP"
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


def _consultar_transaccion_wompi(transaction_id):
    """Consulta una transacción directamente en la API de Wompi."""
    api_base = str(
        getattr(
            settings,
            "WOMPI_API_URL",
            "https://sandbox.wompi.co/v1",
        )
    ).rstrip("/")

    respuesta = requests.get(
        f"{api_base}/transactions/{transaction_id}",
        headers={"Accept": "application/json"},
        timeout=10,
    )

    respuesta.raise_for_status()

    contenido = respuesta.json()

    if not isinstance(contenido, dict):
        raise ValueError(
            "La respuesta recibida de Wompi no es válida."
        )

    return contenido.get("data", {})


def retorno_pago(request):
    """
    Verifica el resultado de una transacción al regresar desde Wompi.

    No se confía únicamente en los parámetros del navegador:
    se consulta la transacción directamente a Wompi y se comparan
    referencia, moneda y monto.
    """
    pedido_id = request.GET.get("pedido_id", "").strip()
    transaction_id = request.GET.get("id", "").strip()

    if not pedido_id.isdigit() or not transaction_id:
        messages.info(
            request,
            "Puedes consultar el estado de tu pedido aquí.",
        )
        return redirect("consultar_pedido")

    try:
        pedido_obj = (
            pedido.objects
            .filter(id=int(pedido_id))
            .first()
        )

        if pedido_obj is None:
            messages.error(
                request,
                "El pedido no existe.",
            )
            return redirect("consultar_pedido")

        data_tx = _consultar_transaccion_wompi(
            transaction_id
        )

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

        monto_esperado = (
            int(_validar_precio(pedido_obj.total)) * 100
        )

        referencia_valida = bool(
            re.fullmatch(
                rf"DELI-{pedido_obj.id}-[A-F0-9]{{8}}",
                referencia,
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
                "¡Pago aprobado! Tu pedido fue actualizado.",
            )

            return redirect("consultar_pedido")

        if status_tx in ("DECLINED", "ERROR", "VOIDED"):
            messages.error(
                request,
                f"El pago fue rechazado por Wompi ({status_tx}). "
                "Tu pedido continúa pendiente.",
            )
            return redirect("consultar_pedido")

        if status_tx == "APPROVED":
            messages.error(
                request,
                "No fue posible validar los datos del pago.",
            )
            return redirect("consultar_pedido")

        messages.info(
            request,
            "El pago todavía se encuentra en proceso. "
            "Consulta nuevamente el estado de tu pedido.",
        )

        return redirect("consultar_pedido")

    except requests.RequestException:
        messages.warning(
            request,
            "No pudimos verificar la transacción de inmediato. "
            "Consulta el estado de tu pedido en unos segundos.",
        )

    except (ValueError, TypeError, InvalidOperation):
        messages.error(
            request,
            "No fue posible validar la información del pago.",
        )

    except Exception:
        messages.error(
            request,
            "Ocurrió un error al consultar el pago.",
        )

    return redirect("consultar_pedido")


def _obtener_valor_propiedad(datos, ruta):
    """
    Obtiene un valor anidado usando una ruta separada por puntos.

    Ejemplo:
    data.transaction.status
    """
    actual = datos

    for parte in str(ruta).split("."):
        if not isinstance(actual, dict):
            return None

        actual = actual.get(parte)

    return actual


def _validar_firma_evento_wompi(evento):
    """
    Verifica la firma de integridad de un evento de Wompi.

    La configuración WOMPI_EVENTS_SECRET debe contener el secreto
    de eventos entregado por Wompi.

    Se utiliza el checksum, la lista de propiedades y el timestamp
    que llegan en el evento.
    """
    secreto = str(
        getattr(settings, "WOMPI_EVENTS_SECRET", "")
    ).strip()

    if not secreto:
        return False

    firma = evento.get("signature", {})

    if not isinstance(firma, dict):
        return False

    checksum = str(
        firma.get("checksum", "")
    ).strip().lower()

    propiedades = firma.get("properties", [])
    timestamp = evento.get("timestamp")

    if (
        not checksum
        or not isinstance(propiedades, list)
        or not propiedades
        or timestamp is None
    ):
        return False

    partes = []

    for propiedad in propiedades:
        valor = _obtener_valor_propiedad(
            evento,
            propiedad,
        )

        if valor is None:
            return False

        partes.append(str(valor))

    partes.append(str(timestamp))
    partes.append(secreto)

    cadena = "".join(partes)

    checksum_calculado = hashlib.sha256(
        cadena.encode("utf-8")
    ).hexdigest()

    return hmac.compare_digest(
        checksum,
        checksum_calculado,
    )


@csrf_exempt
@require_POST
def api_webhook_pago(request):
    """
    Recibe notificaciones de Wompi y actualiza el estado del pedido.

    La firma del evento es obligatoria. Si no está configurado
    WOMPI_EVENTS_SECRET, el evento no puede modificar pedidos.
    """
    try:
        evento = json.loads(request.body or "{}")

        if not isinstance(evento, dict):
            return _respuesta_error(
                "Evento inválido.",
                status=400,
            )

        if not _validar_firma_evento_wompi(evento):
            return _respuesta_error(
                "La firma del evento no es válida.",
                status=400,
            )

        transaccion = (
            evento.get("data", {})
            .get("transaction", {})
        )

        if not isinstance(transaccion, dict):
            return _respuesta_error(
                "La información de la transacción no es válida.",
                status=400,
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

        coincidencia = re.fullmatch(
            r"DELI-(\d+)-[A-F0-9]{8}",
            referencia,
        )

        if (
            not coincidencia
            or status_tx != "APPROVED"
            or moneda != "COP"
            or monto_recibido is None
        ):
            return JsonResponse(
                {"received": True}
            )

        pedido_id = int(coincidencia.group(1))

        with transaction.atomic():

            pedido_obj = (
                pedido.objects
                .select_for_update()
                .filter(id=pedido_id)
                .first()
            )

            if pedido_obj is None:
                return JsonResponse(
                    {"received": True}
                )

            monto_esperado = (
                int(_validar_precio(pedido_obj.total)) * 100
            )

            if (
                monto_recibido == Decimal(monto_esperado)
                and pedido_obj.estado == PedidoEstado.PENDIENTE
            ):
                pedido_obj.estado = (
                    PedidoEstado.EN_PREPARACION
                )

                pedido_obj.save(
                    update_fields=["estado"]
                )

        return JsonResponse(
            {"received": True}
        )

    except (json.JSONDecodeError, TypeError, ValueError):
        return _respuesta_error(
            "Evento inválido.",
            status=400,
        )

    except Exception:
        return _respuesta_error(
            "No fue posible procesar el evento.",
            status=500,
        )


# =============================================================================
# GESTIÓN DE PQR
# =============================================================================

@solo_empleado_o_admin
def gestion_pqr_page(request):
    """Muestra las PQR y sus indicadores de gestión."""
    lista_pqrs = pqr.objects.all().order_by("-createdAt")

    hace_siete_dias = (
        timezone.now() - timedelta(days=7)
    )

    total_count = lista_pqrs.count()

    respondidas_count = (
        lista_pqrs
        .filter(fecha_respuesta__isnull=False)
        .exclude(respuesta__isnull=True)
        .exclude(respuesta="")
        .count()
    )

    pendientes_count = (
        total_count - respondidas_count
    )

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
        contexto,
    )


# =============================================================================
# RESPONDER SOLICITUD PQR
# =============================================================================

@solo_empleado_o_admin
@require_POST
def responder_pqr(request, id):
    """
    Guarda la respuesta de una PQR y después intenta notificar al cliente.

    Si el correo falla, la respuesta permanece guardada en la base de datos.
    """
    solicitud = get_object_or_404(
        pqr.objects.select_related("solicitante"),
        id=id,
    )

    try:
        data = _leer_json(request)

    except ValueError as error:
        return _respuesta_error(str(error))

    respuesta = limpiar_texto(
        data.get("respuesta", "")
    )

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

    patron = r"""[\w\s.,;:!?¡¿'"()\-]+"""

    if not re.fullmatch(
        patron,
        respuesta,
        flags=re.UNICODE,
    ):
        return _respuesta_error(
            "Utiliza únicamente letras, números, espacios "
            "y signos de puntuación básicos."
        )

    if not any(caracter.isalpha() for caracter in respuesta):
        return _respuesta_error(
            "La respuesta debe contener al menos una letra."
        )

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
            status=500,
        )

    nombre_responsable = (
        request.user.get_full_name().strip()
        or request.user.username
    )

    fecha_formateada = timezone.localtime(
        solicitud.fecha_respuesta
    ).strftime("%d/%m/%Y %H:%M")

    correo_enviado = False
    motivo_correo = ""

    correo_destino = ""

    if solicitud.solicitante:
        correo_destino = (
            solicitud.solicitante.email or ""
        ).strip()

    if correo_destino:
        try:
            resultado_envio = enviar_correo_deli(
                destinatario=correo_destino,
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
                ),
            )

            # EmailMultiAlternatives.send() devuelve 1 si envió
            # el correo y 0 si no se envió.
            correo_enviado = resultado_envio == 1

            if not correo_enviado:
                motivo_correo = (
                    "La respuesta quedó guardada, pero el servidor "
                    "de correo no confirmó el envío."
                )

        except Exception:
            motivo_correo = (
                "La respuesta quedó guardada, pero ocurrió un error "
                "al enviar el correo."
            )

    else:
        motivo_correo = (
            "La solicitud no está vinculada a una cuenta con correo "
            "registrado. La respuesta quedó guardada, pero no se "
            "pudo enviar por correo."
        )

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


# =============================================================================
# EDICIÓN DE PQR BLOQUEADA
# =============================================================================

@solo_empleado_o_admin
@require_POST
def editar_pqr(request, id):
    """Impide modificar el mensaje original enviado por el cliente."""
    get_object_or_404(pqr, id=id)

    return _respuesta_error(
        "No puedes modificar la solicitud original del cliente. "
        "Utiliza la sección de respuestas.",
        status=405,
    )


# =============================================================================
# ELIMINACIÓN DE PQR
# =============================================================================

@solo_administrador
@require_http_methods(["POST", "DELETE"])
def eliminar_pqr(request, id):
    """Permite eliminar una solicitud PQR únicamente al administrador."""
    solicitud = get_object_or_404(
        pqr,
        id=id,
    )

    solicitud.delete()

    return JsonResponse({
        "status": "success",
        "message": "La solicitud fue eliminada correctamente.",
    })


# =============================================================================
# ESTADÍSTICAS DEL NEGOCIO
# =============================================================================

def _obtener_estadisticas():
    """Calcula los indicadores generales del negocio."""
    total_usuarios = User.objects.count()

    total_productos = producto.objects.filter(
        activo=True
    ).count()

    total_pedidos = pedido.objects.count()

    ventas = (
        pedido.objects
        .exclude(estado=PedidoEstado.CANCELADO)
        .aggregate(total=Sum("total"))["total"]
        or Decimal("0")
    )

    return {
        "usuarios": total_usuarios,
        "productos": total_productos,
        "pedidos": total_pedidos,
        "ventas": int(_dinero(ventas)),
    }


@solo_administrador
def api_stats(request):
    """Entrega las estadísticas administrativas en JSON."""
    return JsonResponse(
        _obtener_estadisticas()
    )


@solo_administrador
def admin_dashboard(request):
    """Muestra estadísticas, ventas semanales y pedidos recientes."""
    hoy = timezone.localdate()
    inicio_semana = hoy - timedelta(days=6)

    stats = _obtener_estadisticas()
    total_pedidos = stats["pedidos"]

    ventas_semana = []

    for desplazamiento in range(7):

        fecha = inicio_semana + timedelta(
            days=desplazamiento
        )

        total_dia = (
            pedido.objects
            .filter(createdAt__date=fecha)
            .exclude(estado=PedidoEstado.CANCELADO)
            .aggregate(total=Sum("total"))["total"]
            or Decimal("0")
        )

        ventas_semana.append({
            "fecha": fecha.strftime("%d/%m"),
            "dia": fecha.strftime("%a").capitalize(),
            "total": int(_dinero(total_dia)),
        })

    mayor_venta = max(
        (dia["total"] for dia in ventas_semana),
        default=0,
    )

    for dia in ventas_semana:
        dia["porcentaje"] = (
            dia["total"] / mayor_venta * 100
            if mayor_venta
            else 0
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
            if total_pedidos
            else 0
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
            ingresos=Sum(
                F("cantidad") * F("precioUnit")
            ),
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
        },
    )


# =============================================================================
# GESTIÓN DE USUARIOS
# =============================================================================

@solo_administrador
def usuarios_page(request):
    """Muestra la página de administración de usuarios."""
    return render(
        request,
        "deliapp/usuarios.html",
    )


@solo_administrador
@require_http_methods(["GET", "PUT", "DELETE"])
def api_usuarios(request):
    """
    API para listar, editar y eliminar usuarios.

    Protege la cuenta que tiene la sesión iniciada y evita eliminar
    o degradar al último administrador.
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
                "apellido": usuario_obj.last_name or "",
                "email": usuario_obj.email or "",
                "rol": _obtener_rol_usuario(usuario_obj),
                "createdAt": (
                    usuario_obj.date_joined.isoformat()
                    if hasattr(usuario_obj, "date_joined")
                    else ""
                ),
            })

        return JsonResponse(
            lista,
            safe=False,
        )

    if request.method == "PUT":

        try:
            body = _leer_json(request)

        except ValueError as error:
            return _respuesta_error(str(error))

        user_id = body.get("id")
        nombre = limpiar_texto(
            body.get("nombre", "")
        )
        apellido = limpiar_texto(
            body.get("apellido", "")
        )
        email = str(
            body.get("email", "")
        ).strip().lower()
        rol = str(
            body.get("rol", "CLIENTE")
        ).strip().upper()

        if not user_id or not nombre or not email:
            return _respuesta_error(
                "Nombre y correo electrónico son obligatorios."
            )

        if len(nombre) > 50 or len(apellido) > 50:
            return _respuesta_error(
                "El nombre y el apellido no pueden superar "
                "los 50 caracteres."
            )

        if rol not in ("ADMIN", "EMPLEADO", "CLIENTE"):
            return _respuesta_error(
                "El rol seleccionado no es válido."
            )

        try:
            validar_nombre_persona(
                nombre,
                minimo=2,
                maximo=50,
            )

            if apellido:
                validar_nombre_persona(
                    apellido,
                    minimo=2,
                    maximo=50,
                )

            validate_email(email)

        except ValidationError as error:
            return _respuesta_error(
                "; ".join(error.messages)
            )

        usuario_obj = User.objects.filter(
            id=user_id
        ).first()

        if usuario_obj is None:
            return _respuesta_error(
                "Usuario no encontrado.",
                status=404,
            )

        if (
            usuario_obj.is_superuser
            and rol != "ADMIN"
            and User.objects.filter(is_superuser=True).count() <= 1
        ):
            return _respuesta_error(
                "No puedes quitar el rol al último administrador "
                "del sistema."
            )

        if (
            User.objects
            .filter(email__iexact=email)
            .exclude(id=usuario_obj.id)
            .exists()
        ):
            return _respuesta_error(
                "Ya existe otra cuenta con ese correo electrónico."
            )

        # Si el formulario no envía apellido, se conserva el apellido
        # existente para evitar borrarlo accidentalmente.
        if "apellido" not in body:
            apellido = usuario_obj.last_name or ""

        usuario_obj.first_name = nombre
        usuario_obj.last_name = apellido
        usuario_obj.email = email

        try:
            _asignar_rol_usuario(
                usuario_obj,
                rol,
            )

            usuario_obj.full_clean()
            usuario_obj.save()

        except (ValidationError, ValueError) as error:
            if isinstance(error, ValidationError):
                mensaje = "; ".join(error.messages)
            else:
                mensaje = str(error)

            return _respuesta_error(mensaje)

        return JsonResponse({
            "id": usuario_obj.id,
            "nombre": usuario_obj.get_full_name().strip(),
            "apellido": usuario_obj.last_name,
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
            return _respuesta_error(
                "ID de usuario requerido."
            )

        if str(request.user.id) == str(user_id):
            return _respuesta_error(
                "No puedes eliminar tu propia cuenta mientras "
                "tienes la sesión iniciada."
            )

        usuario_obj = User.objects.filter(
            id=user_id
        ).first()

        if usuario_obj is None:
            return _respuesta_error(
                "Usuario no encontrado.",
                status=404,
            )

        if (
            usuario_obj.is_superuser
            and User.objects.filter(is_superuser=True).count() <= 1
        ):
            return _respuesta_error(
                "No puedes eliminar al último administrador "
                "del sistema."
            )

        try:
            from .models import usuario as UsuarioLegacy

            correo_usuario = (
                usuario_obj.email or ""
            ).strip().lower()

            with transaction.atomic():

                # Django administra automáticamente las relaciones
                # SET_NULL declaradas en los modelos.
                usuario_obj.delete()

                # Se conserva el comportamiento anterior de limpiar
                # el registro histórico que use el mismo correo.
                if correo_usuario:
                    UsuarioLegacy.objects.filter(
                        email__iexact=correo_usuario
                    ).delete()

            return JsonResponse({
                "ok": True,
                "message": "Usuario eliminado correctamente.",
            })

        except Exception:
            return _respuesta_error(
                "No se pudo eliminar el usuario. "
                "Verifica las relaciones existentes e inténtalo nuevamente.",
                status=400,
            )


# =============================================================================
# CONSULTAR PEDIDO
# =============================================================================

def consultar_pedido(request):
    """
    Permite consultar un pedido mediante su identificador y teléfono.

    El teléfono se compara con el registrado en el pedido.
    """
    pedido_encontrado = None
    error = None
    pedido_id = ""
    telefono = ""

    if request.method == "POST":

        pedido_id = request.POST.get(
            "pedido_id",
            "",
        ).strip()

        telefono = request.POST.get(
            "telefono",
            "",
        ).strip()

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
                    cliente__telefono=telefono,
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
        },
    )


# =============================================================================
# FACTURACIÓN - FUNCIONES AUXILIARES
# =============================================================================

def obtener_estado_factura(estado):
    """Convierte el estado de un pedido en un estado de factura."""
    estados = {
        PedidoEstado.ENTREGADO: "Pagada",
        PedidoEstado.PENDIENTE: "Pendiente",
        PedidoEstado.CANCELADO: "Anulada",
        PedidoEstado.EN_PREPARACION: "Pendiente",
    }

    return estados.get(
        estado,
        "Pendiente",
    )


def numero_factura(pedido_id):
    """Genera el número de factura utilizando el ID del pedido."""
    return f"FAC-{str(pedido_id).zfill(3)}"


def _serializar_factura(pedido_obj):
    """Prepara los productos y datos de una factura."""
    productos_factura = []

    for detalle in pedido_obj.detallepedido.all():

        productos_factura.append({
            "nombre": detalle.producto.nombre,
            "cantidad": detalle.cantidad,
            "precio": detalle.precioUnit,
            "subtotal": (
                detalle.cantidad * detalle.precioUnit
            ),
        })

    return {
        "pedido": pedido_obj,
        "numero": numero_factura(pedido_obj.id),
        "cliente": pedido_obj.cliente.nombre,
        "apellido": pedido_obj.cliente.apellido,
        "nombre_completo": pedido_obj.cliente.nombre_completo,
        "telefono": pedido_obj.cliente.telefono,
        "direccion": pedido_obj.cliente.direccion,
        "fecha": pedido_obj.createdAt,
        "total": pedido_obj.total,
        "estado": obtener_estado_factura(
            pedido_obj.estado
        ),
        "metodo": pedido_obj.get_metodo_pago_display(),
        "productos": productos_factura,
    }


# =============================================================================
# LISTAR FACTURAS
# =============================================================================

@solo_empleado_o_admin
def facturacion(request):
    """Lista las facturas y permite buscar por número, cliente o teléfono."""
    busqueda = request.GET.get(
        "buscar",
        "",
    ).strip()

    filtro = request.GET.get(
        "estado",
        "Todas",
    )

    pedidos_qs = (
        pedido.objects
        .select_related("cliente")
        .prefetch_related("detallepedido__producto")
        .order_by("-createdAt")
    )

    if busqueda:

        if busqueda.upper().startswith("FAC-"):

            numero = (
                busqueda.upper()
                .replace("FAC-", "")
                .strip()
            )

            if numero.isdigit():
                pedidos_qs = pedidos_qs.filter(
                    id=int(numero)
                )
            else:
                pedidos_qs = pedidos_qs.none()

        else:
            condiciones = (
                Q(cliente__nombre__icontains=busqueda)
                | Q(cliente__apellido__icontains=busqueda)
                | Q(cliente__telefono__icontains=busqueda)
            )

            if busqueda.isdigit():
                condiciones |= Q(id=int(busqueda))

            pedidos_qs = pedidos_qs.filter(
                condiciones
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

    total_facturado = (
        pedido.objects
        .filter(estado=PedidoEstado.ENTREGADO)
        .aggregate(total=Sum("total"))["total"]
        or Decimal("0")
    )

    facturas = [
        _serializar_factura(p)
        for p in pedidos_qs
    ]

    factura_seleccionada = None

    factura_id = request.GET.get(
        "ver",
        "",
    )

    if factura_id.isdigit():

        factura_obj = (
            pedido.objects
            .select_related("cliente")
            .prefetch_related("detallepedido__producto")
            .filter(id=int(factura_id))
            .first()
        )

        if factura_obj:
            factura_seleccionada = _serializar_factura(
                factura_obj
            )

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
        },
    )


# =============================================================================
# ADMINISTRACIÓN DE PEDIDOS
# =============================================================================

@solo_administrador
def pedidos_admin(request):
    """Lista todos los pedidos y permite filtrarlos por cliente o estado."""
    busqueda = request.GET.get(
        "buscar",
        "",
    ).strip()

    estado_filtro = request.GET.get(
        "estado",
        "",
    ).strip()

    pedidos_qs = (
        pedido.objects
        .select_related("cliente")
        .prefetch_related("detallepedido__producto")
        .order_by("-createdAt", "-id")
    )

    if busqueda:

        condiciones = (
            Q(cliente__nombre__icontains=busqueda)
            | Q(cliente__apellido__icontains=busqueda)
            | Q(cliente__telefono__icontains=busqueda)
        )

        if busqueda.isdigit():
            condiciones |= Q(id=int(busqueda))

        pedidos_qs = pedidos_qs.filter(
            condiciones
        )

    if estado_filtro in ESTADOS_PEDIDO:
        pedidos_qs = pedidos_qs.filter(
            estado=estado_filtro
        )

    total_pedidos = pedido.objects.count()

    contexto = {
        "pedidos": pedidos_qs,
        "buscar": busqueda,
        "estado_filtro": estado_filtro,
        "estados": PedidoEstado.choices,
        "total_pedidos": total_pedidos,
        "pendientes_count": pedido.objects.filter(
            estado=PedidoEstado.PENDIENTE
        ).count(),
        "preparacion_count": pedido.objects.filter(
            estado=PedidoEstado.EN_PREPARACION
        ).count(),
        "entregados_count": pedido.objects.filter(
            estado=PedidoEstado.ENTREGADO
        ).count(),
        "cancelados_count": pedido.objects.filter(
            estado=PedidoEstado.CANCELADO
        ).count(),
    }

    return render(
        request,
        "deliapp/pedidos_admin.html",
        contexto,
    )


@solo_administrador
@require_POST
def actualizar_estado_pedido(request, pedido_id):
    """Actualiza el estado de un pedido desde el panel administrativo."""
    nuevo_estado = request.POST.get(
        "estado",
        "",
    ).strip()

    if nuevo_estado not in ESTADOS_PEDIDO:
        messages.error(
            request,
            "El estado seleccionado no es válido.",
        )
        return redirect("pedidos_admin")

    try:
        _cambiar_estado_pedido_con_inventario(
            pedido_id,
            nuevo_estado,
        )

        messages.success(
            request,
            "El estado del pedido fue actualizado correctamente.",
        )

    except pedido.DoesNotExist:
        messages.error(
            request,
            "El pedido solicitado no existe.",
        )

    except ValueError as error:
        messages.error(
            request,
            str(error),
        )

    except Exception:
        messages.error(
            request,
            "No fue posible actualizar el pedido.",
        )

    return redirect("pedidos_admin")


# =============================================================================
# GESTIÓN DE PEDIDOS POR EMPLEADOS
# =============================================================================

@solo_empleado_o_admin
def empleado_pedidos(request):
    """Muestra los pedidos y métricas disponibles para empleados."""
    pedidos_qs = (
        pedido.objects
        .select_related("cliente")
        .prefetch_related("detallepedido__producto")
        .order_by("-createdAt", "-id")
    )

    pendientes = pedidos_qs.filter(
        estado=PedidoEstado.PENDIENTE
    ).count()

    preparacion = pedidos_qs.filter(
        estado=PedidoEstado.EN_PREPARACION
    ).count()

    entregados = pedidos_qs.filter(
        estado=PedidoEstado.ENTREGADO
    ).count()

    cancelados = pedidos_qs.filter(
        estado=PedidoEstado.CANCELADO
    ).count()

    contexto = {
        "pedidos": pedidos_qs,
        "total_pedidos": pedidos_qs.count(),
        "pendientes": pendientes,
        "pendientes_count": pendientes,
        "preparacion": preparacion,
        "en_preparacion": preparacion,
        "preparacion_count": preparacion,
        "entregados": entregados,
        "completados": entregados,
        "entregados_count": entregados,
        "cancelados": cancelados,
        "cancelados_count": cancelados,
    }

    return render(
        request,
        "deliapp/empleado_pedidos.html",
        contexto,
    )


@solo_empleado_o_admin
@require_http_methods(["PATCH"])
def api_empleado_actualizar_estado(request, pedido_id):
    """Actualiza el estado de un pedido desde la interfaz del empleado."""
    try:
        datos = _leer_json(request)

        nuevo_estado = str(
            datos.get("estado", "")
        ).strip()

        if nuevo_estado not in ESTADOS_PEDIDO:
            return _respuesta_error(
                "El estado seleccionado no es válido."
            )

        pedido_actualizado = (
            _cambiar_estado_pedido_con_inventario(
                pedido_id,
                nuevo_estado,
            )
        )

        return JsonResponse({
            "status": "success",
            "message": "Estado actualizado correctamente.",
            "pedido_id": pedido_actualizado.id,
            "estado": pedido_actualizado.estado,
            "estado_display": pedido_actualizado.get_estado_display(),
        })

    except pedido.DoesNotExist:
        return _respuesta_error(
            "El pedido no existe.",
            status=404,
        )

    except ValueError as error:
        return _respuesta_error(str(error))

    except Exception:
        return _respuesta_error(
            "No fue posible actualizar el estado del pedido.",
            status=500,
        )


# =============================================================================
# SERIALIZACIÓN DE PEDIDOS PARA JAVASCRIPT
# =============================================================================

def _serializar_pedido_gestion(pedido_obj):
    """
    Convierte un pedido y sus detalles a una estructura JSON.

    Se mantienen los campos habituales para no romper el JavaScript
    que consume la API de gestión.
    """
    items = []

    for detalle in pedido_obj.detallepedido.all():

        items.append({
            "producto_id": detalle.producto_id,
            "nombre": detalle.producto.nombre,
            "cantidad": detalle.cantidad,
            "precio": int(detalle.precioUnit),
            "subtotal": int(
                detalle.cantidad * detalle.precioUnit
            ),
        })

    return {
        "id": pedido_obj.id,
        "cliente": pedido_obj.cliente.nombre,
        "apellido": pedido_obj.cliente.apellido,
        "nombre_completo": pedido_obj.cliente.nombre_completo,
        "telefono": pedido_obj.cliente.telefono,
        "direccion": pedido_obj.cliente.direccion,
        "total": int(pedido_obj.total),
        "estado": pedido_obj.estado,
        "estado_display": pedido_obj.get_estado_display(),
        "fecha": (
            pedido_obj.createdAt.isoformat()
            if pedido_obj.createdAt
            else ""
        ),
        "observaciones": pedido_obj.observaciones,
        "metodo_pago": pedido_obj.get_metodo_pago_display(),
        "items": items,
        "cantidad_productos": sum(
            item["cantidad"] for item in items
        ),
    }


# =============================================================================
# PÁGINA DE GESTIÓN DE PEDIDOS
# =============================================================================

@solo_empleado_o_admin
def gestion_pedidos_page(request):
    """Muestra la interfaz de gestión de pedidos."""
    pedidos_qs = (
        pedido.objects
        .select_related("cliente")
        .prefetch_related("detallepedido__producto")
        .order_by("-createdAt", "-id")
    )

    total = pedidos_qs.count()

    pendientes = pedidos_qs.filter(
        estado=PedidoEstado.PENDIENTE
    ).count()

    preparacion = pedidos_qs.filter(
        estado=PedidoEstado.EN_PREPARACION
    ).count()

    entregados = pedidos_qs.filter(
        estado=PedidoEstado.ENTREGADO
    ).count()

    cancelados = pedidos_qs.filter(
        estado=PedidoEstado.CANCELADO
    ).count()

    contexto = {
        "total": total,
        "total_pedidos": total,
        "pendientes": pendientes,
        "pendientes_count": pendientes,
        "preparacion": preparacion,
        "en_preparacion": preparacion,
        "preparacion_count": preparacion,
        "completados": entregados,
        "entregados": entregados,
        "entregados_count": entregados,
        "cancelados": cancelados,
        "cancelados_count": cancelados,
    }

    return render(
        request,
        "deliapp/gestion.html",
        contexto,
    )


# =============================================================================
# API DE GESTIÓN DE PEDIDOS
# =============================================================================

@solo_empleado_o_admin
@require_http_methods(["GET"])
def api_gestion_pedidos(request):
    """Entrega los pedidos para que JavaScript los muestre en la interfaz."""
    pedidos_qs = (
        pedido.objects
        .select_related("cliente")
        .prefetch_related("detallepedido__producto")
        .order_by("-createdAt", "-id")
    )

    resultado = [
        _serializar_pedido_gestion(pedido_obj)
        for pedido_obj in pedidos_qs
    ]

    return JsonResponse(
        resultado,
        safe=False,
    )


# =============================================================================
# PANEL DEL CLIENTE
# =============================================================================

def cliente_dashboard(request):
    """
    Muestra los pedidos que coinciden con el nombre de la cuenta.

    La búsqueda es temporal porque cliente no tiene una ForeignKey
    hacia el usuario autenticado.
    """
    if not request.user.is_authenticated:
        return redirect("login")

    pedidos_usuario = (
        _pedidos_del_usuario(request.user)
        .select_related("cliente")
        .prefetch_related("detallepedido__producto")
        .order_by("-createdAt", "-id")
    )

    return render(
        request,
        "deliapp/cliente_dashboard.html",
        {
            "pedidos": pedidos_usuario,
            "total_pedidos": pedidos_usuario.count(),
            "pendientes_count": pedidos_usuario.filter(
                estado=PedidoEstado.PENDIENTE
            ).count(),
            "preparacion_count": pedidos_usuario.filter(
                estado=PedidoEstado.EN_PREPARACION
            ).count(),
            "entregados_count": pedidos_usuario.filter(
                estado=PedidoEstado.ENTREGADO
            ).count(),
            "cancelados_count": pedidos_usuario.filter(
                estado=PedidoEstado.CANCELADO
            ).count(),
        },
    )


# =============================================================================
# CANCELACIÓN DE PEDIDOS POR EL CLIENTE
# =============================================================================

@require_POST
def api_cliente_cancelar_pedido(request, pedido_id):
    """
    Permite cancelar un pedido pendiente desde la cuenta del cliente.

    IMPORTANTE:
    La propiedad se comprueba mediante nombre y apellido porque el
    modelo cliente todavía no tiene relación directa con User.
    """
    if not request.user.is_authenticated:
        return _respuesta_error(
            "Debes iniciar sesión para cancelar un pedido.",
            status=401,
        )

    pedido_usuario = (
        _pedidos_del_usuario(request.user)
        .filter(id=pedido_id)
        .first()
    )

    if pedido_usuario is None:
        return _respuesta_error(
            "No se encontró el pedido asociado a tu cuenta.",
            status=404,
        )

    if pedido_usuario.estado != PedidoEstado.PENDIENTE:
        return _respuesta_error(
            "Solo puedes cancelar pedidos que estén pendientes."
        )

    try:
        pedido_actualizado = (
            _cambiar_estado_pedido_con_inventario(
                pedido_usuario.id,
                PedidoEstado.CANCELADO,
            )
        )

        return JsonResponse({
            "status": "success",
            "message": "El pedido fue cancelado correctamente.",
            "pedido_id": pedido_actualizado.id,
            "estado": pedido_actualizado.estado,
            "estado_display": pedido_actualizado.get_estado_display(),
        })

    except ValueError as error:
        return _respuesta_error(str(error))

    except Exception:
        return _respuesta_error(
            "No fue posible cancelar el pedido.",
            status=500,
        )


# =============================================================================
# EDICIÓN DE PEDIDOS POR EL ADMINISTRADOR
# =============================================================================

@solo_administrador
@require_http_methods(["GET", "POST"])
def api_editar_pedido_admin(request, pedido_id):
    """
    Permite consultar y modificar un pedido desde administración.

    GET:
- Devuelve los productos del pedido.
- Devuelve el catálogo de productos activos.

    POST:
- Valida las cantidades y los precios.
- Comprueba los estados.
- Recalcula el total.
- Sincroniza el inventario en una transacción.
    """
    pedido_obj = get_object_or_404(
        pedido.objects
        .select_related("cliente")
        .prefetch_related("detallepedido__producto"),
        id=pedido_id,
    )

    if request.method == "GET":

        detalles = []

        for detalle in pedido_obj.detallepedido.all():

            detalles.append({
                "producto_id": detalle.producto_id,
                "nombre": detalle.producto.nombre,
                "cantidad": detalle.cantidad,
                "precio": int(detalle.precioUnit),
                "subtotal": int(
                    detalle.cantidad * detalle.precioUnit
                ),
            })

        productos_activos = producto.objects.filter(
            activo=True
        ).order_by("nombre")

        catalogo = [
            {
                "id": prod.id,
                "nombre": prod.nombre,
                "precio": int(prod.precio),
                "descuento": int(prod.descuento),
                "precio_final": int(
                    _precio_con_descuento(
                        prod.precio,
                        prod.descuento,
                    )
                ),
                "stock": prod.stock,
            }
            for prod in productos_activos
        ]

        return JsonResponse({
            "id": pedido_obj.id,
            "cliente": pedido_obj.cliente.nombre,
            "apellido": pedido_obj.cliente.apellido,
            "nombre_completo": pedido_obj.cliente.nombre_completo,
            "estado": pedido_obj.estado,
            "total": int(pedido_obj.total),
            "items": detalles,
            "productos": catalogo,
        })

    try:
        datos = _leer_json(request)

    except ValueError as error:
        return _respuesta_error(str(error))

    items = datos.get("productos")

    if items is None:
        items = datos.get("items")

    estado_nuevo = str(
        datos.get("estado", pedido_obj.estado)
    ).strip()

    if estado_nuevo not in ESTADOS_PEDIDO:
        return _respuesta_error(
            "El estado seleccionado no es válido."
        )

    if not isinstance(items, list) or not items:
        return _respuesta_error(
            "El pedido debe contener al menos un producto."
        )

    if len(items) > 50:
        return _respuesta_error(
            "El pedido supera el máximo de 50 referencias."
        )

    cantidades = {}
    precios_personalizados = {}

    for item in items:

        if not isinstance(item, dict):
            return _respuesta_error(
                "Uno de los productos tiene información incorrecta."
            )

        try:
            producto_id = _normalizar_id(
                item.get("producto_id", item.get("productoId")),
                "Producto",
            )

            cantidad = _validar_cantidad(
                item.get("cantidad")
            )

        except ValueError as error:
            return _respuesta_error(str(error))

        cantidades[producto_id] = (
            cantidades.get(producto_id, 0) + cantidad
        )

        if cantidades[producto_id] > MAX_CANTIDAD_DETALLE:
            return _respuesta_error(
                f"La cantidad máxima por producto es "
                f"{MAX_CANTIDAD_DETALLE}."
            )

        # El precio personalizado es opcional.
        # Si no llega, se conserva el precio histórico o se calcula
        # el precio vigente para un producto nuevo.
        if item.get("precio") not in (None, ""):
            try:
                precios_personalizados[producto_id] = (
                    _validar_precio(item.get("precio"))
                )

            except ValueError as error:
                return _respuesta_error(str(error))

    try:
        pedido_actualizado = _reemplazar_detalles_pedido(
            pedido_id=pedido_id,
            cantidades=cantidades,
            estado_nuevo=estado_nuevo,
            precios_personalizados=precios_personalizados,
        )

        pedido_actualizado.refresh_from_db()

        return JsonResponse({
            "status": "success",
            "message": "El pedido fue actualizado correctamente.",
            "pedido": _serializar_pedido_gestion(
                pedido_actualizado
            ),
        })

    except pedido.DoesNotExist:
        return _respuesta_error(
            "El pedido no existe.",
            status=404,
        )

    except ValidationError as error:
        return _respuesta_error(
            "; ".join(error.messages)
        )

    except ValueError as error:
        return _respuesta_error(str(error))

    except Exception:
        return _respuesta_error(
            "No fue posible actualizar el pedido. "
            "Verifica los datos e inténtalo nuevamente.",
            status=500,
        )


# ============================================================
# EDICIÓN DE FACTURAS
# ============================================================

@solo_administrador
@require_http_methods(["GET", "POST"])
def editar_factura(request, pedido_id):
    """
    Permite editar los productos, cantidades, precios y estado
    del pedido asociado a una factura.

    Reutiliza la API administrativa de edición de pedidos para
    mantener una sola lógica de validación e inventario.

    La edición conserva las reglas de:
- Validación de cantidades y precios.
- Control de stock.
- Actualización del total.
- Transacciones de base de datos.
    """
    return api_editar_pedido_admin(request, pedido_id)


# ============================================================
# ELIMINACIÓN DE FACTURAS
# ============================================================

@solo_administrador
@require_POST
def eliminar_factura(request, pedido_id):
    """
    Anula una factura mediante la cancelación de su pedido.

    No elimina físicamente el pedido de la base de datos,
    porque es importante conservar el historial de ventas.

    Al cancelar:
- Se devuelve el inventario reservado.
- Se actualiza el estado del pedido.
- Se conserva la información para auditoría.

    No permite anular pedidos que ya fueron entregados.
    """

    pedido_obj = get_object_or_404(
        pedido,
        id=pedido_id
    )

    # Evitar cancelar una factura de un pedido ya entregado.
    if pedido_obj.estado == PedidoEstado.ENTREGADO:
        messages.error(
            request,
            "No puedes anular una factura de un pedido entregado."
        )
        return redirect("facturacion")

    # Evitar repetir la cancelación.
    if pedido_obj.estado == PedidoEstado.CANCELADO:
        messages.warning(
            request,
            "Esta factura ya se encuentra anulada."
        )
        return redirect("facturacion")

    try:
        # La función también devuelve al inventario las unidades
        # que estaban reservadas para este pedido.
        _cambiar_estado_pedido_con_inventario(
            pedido_id=pedido_obj.id,
            nuevo_estado=PedidoEstado.CANCELADO
        )

        messages.success(
            request,
            f"La factura {numero_factura(pedido_obj.id)} "
            "fue anulada correctamente."
        )

    except (ValueError, ValidationError) as error:
        messages.error(
            request,
            f"No fue posible anular la factura: {error}"
        )

    except Exception:
        messages.error(
            request,
            "Ocurrió un error al anular la factura. "
            "Inténtalo nuevamente."
        )

    return redirect("facturacion")