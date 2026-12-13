
"""
MODELOS DE DATOS - DELI AREPAS JD
Aplicación: deliapp

Este archivo define los modelos y validaciones principales:
- Perfiles de usuarios.
- Clientes.
- Productos.
- Pedidos.
- Detalles de pedidos.
- Usuarios históricos.
- Peticiones, quejas y reclamos (PQR).

IMPORTANTE:
- full_clean() ejecuta las validaciones de los modelos.
- save() ejecuta full_clean() antes de guardar.
- Las contraseñas originales se validan antes de generar su hash.
- Nunca se debe guardar una contraseña en texto plano.
- Nombre y apellido son campos independientes.
- El hash de contraseña necesita espacio suficiente para almacenarse.
"""

# ============================================================
# 1. IMPORTACIONES
# ============================================================

from django.conf import settings
from django.core.exceptions import ValidationError

from django.core.validators import (
    FileExtensionValidator,
    MinLengthValidator,
    MaxLengthValidator,
    MinValueValidator,
    MaxValueValidator,
    RegexValidator,
    validate_email,
)

from django.db import models


# ============================================================
# 2. VALIDADORES GENERALES
# ============================================================

# Permite letras, tildes, ñ, espacios, apóstrofes y guiones.
# No permite números ni símbolos especiales.

VALIDAR_NOMBRE = RegexValidator(
    regex=r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+(?:[ '\-][A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)*$",
    message=(
        "Escribe un nombre o apellido válido. "
        "Solo se permiten letras, tildes, espacios, "
        "apóstrofes y guiones."
    )
)


# Validador para nombres comerciales de productos.
VALIDAR_NOMBRE_PRODUCTO = RegexValidator(
    regex=r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ][A-Za-zÁÉÍÓÚÜÑáéíóúüñ '\-.,()]*$",
    message=(
        "El nombre del producto no puede contener números "
        "ni caracteres no permitidos."
    )
)


def validar_sin_numeros(
    valor,
    mensaje="Este campo no permite números."
):
    """Comprueba que un texto no contenga números."""

    texto = str(valor or "")

    if any(caracter.isdigit() for caracter in texto):
        raise ValidationError(mensaje)


# Teléfonos colombianos e internacionales.
VALIDAR_TELEFONO = RegexValidator(
    regex=r"^(?:3[0-9]{9}|60[0-9]{8}|\+[1-9][0-9]{7,14})$",
    message=(
        "Ingresa un teléfono colombiano de 10 dígitos "
        "o un número internacional con prefijo +."
    )
)


# Categorías de productos.
VALIDAR_CATEGORIA = RegexValidator(
    regex=r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+(?:[ '\-][A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)*$",
    message=(
        "La categoría solo permite letras, tildes y espacios "
        "(sin números)."
    )
)


# Validación de precios en pesos colombianos.
VALIDAR_PRECIO = [
    MinValueValidator(
        1,
        message="El precio mínimo permitido es $1."
    ),
    MaxValueValidator(
        99999999,
        message="El precio máximo permitido es $99.999.999 (8 dígitos)."
    )
]


# ============================================================
# 3. VALIDACIÓN DE CORREO
# ============================================================

def validar_correo(valor):
    """
    Comprueba que el correo:
    - Sea obligatorio.
    - Tenga mínimo 8 caracteres.
    - No supere 50 caracteres.
    - Tenga un formato válido.
    """

    correo = str(valor or "").strip()

    if not correo:
        raise ValidationError(
            "El correo electrónico es obligatorio."
        )

    if len(correo) < 8:
        raise ValidationError(
            "El correo electrónico debe contener mínimo 8 caracteres."
        )

    if len(correo) > 50:
        raise ValidationError(
            "El correo electrónico no puede superar los 50 caracteres."
        )

    try:
        validate_email(correo)
    except ValidationError:
        raise ValidationError(
            "Ingresa un correo electrónico con un formato válido."
        )


# ============================================================
# 4. VALIDACIÓN DE CONTRASEÑA ORIGINAL
# ============================================================

def validar_contrasena(valor):
    """
    Valida la contraseña original que escribe la persona.

    Límites:
    - Mínimo 3 caracteres.
    - Máximo 30 caracteres.

    IMPORTANTE:
    Esta función valida la contraseña original.
    No debe aplicarse al hash almacenado en la base de datos.
    """

    contrasena = str(valor or "")

    if not contrasena:
        raise ValidationError(
            "La contraseña es obligatoria."
        )

    if len(contrasena) < 3:
        raise ValidationError(
            "La contraseña debe contener mínimo 3 caracteres."
        )

    if len(contrasena) > 30:
        raise ValidationError(
            "La contraseña no puede superar los 30 caracteres."
        )


# ============================================================
# 5. VALIDACIÓN DE CONTACTO PQR
# ============================================================

def validar_contacto_pqr(valor):
    """
    Permite:
    - Correo electrónico de 8 a 30 caracteres.
    - Teléfono colombiano o internacional válido.
    """

    contacto = str(valor or "").strip()

    if not contacto:
        raise ValidationError(
            "El contacto es obligatorio."
        )

    if "@" in contacto:
        if len(contacto) > 30:
            raise ValidationError(
                "El correo de contacto no puede superar los 30 caracteres."
            )

        validar_correo(contacto)

    else:
        VALIDAR_TELEFONO(contacto)


# ============================================================
# 6. VALIDACIÓN DE TEXTOS
# ============================================================

def validar_texto_sin_controles(valor):
    """
    Impide caracteres de control invisibles.

    Permite saltos de línea, retornos de carro y tabulaciones.
    """

    if valor is None:
        return

    if any(
        ord(caracter) < 32 and caracter not in "\n\r\t"
        for caracter in valor
    ):
        raise ValidationError(
            "El texto contiene caracteres de control no permitidos."
        )


# ============================================================
# 7. VALIDACIÓN DE IMÁGENES
# ============================================================

def validar_tamano_imagen(archivo):
    """Impide subir imágenes superiores a 5 MB."""

    limite_bytes = 5 * 1024 * 1024

    if archivo and archivo.size > limite_bytes:
        raise ValidationError(
            "La imagen no puede superar el tamaño máximo de 5 MB."
        )


# ============================================================
# 8. ENUMERACIONES Y ESTADOS
# ============================================================

class PedidoEstado(models.TextChoices):
    """Estados permitidos para un pedido."""

    PENDIENTE = "PENDIENTE", "Pendiente"
    EN_PREPARACION = "EN_PREPARACION", "En preparación"
    ENTREGADO = "ENTREGADO", "Entregado"
    CANCELADO = "CANCELADO", "Cancelado"


class MetodoPago(models.TextChoices):
    """Métodos de pago disponibles."""

    EFECTIVO = "EFECTIVO", "Efectivo"
    ONLINE = "ONLINE", "Wompi (En línea)"


class UsuarioRol(models.TextChoices):
    """Roles del modelo histórico de usuarios."""

    ADMIN = "ADMIN", "Administrador"
    EMPLEADO = "EMPLEADO", "Empleado"
    USUARIO = "USUARIO", "Usuario"


class PerfilRol(models.TextChoices):
    """Roles de las cuentas principales de Django."""

    ADMIN = "ADMIN", "Administrador"
    EMPLEADO = "EMPLEADO", "Empleado"
    CLIENTE = "CLIENTE", "Cliente"


# ============================================================
# 9. PERFIL DE USUARIO
# ============================================================

class PerfilUsuario(models.Model):
    """
    Amplía la cuenta principal de Django.

    Cada cuenta puede tener un perfil con un rol:
    administrador, empleado o cliente.
    """

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="perfil",
        help_text="Cuenta de Django a la que pertenece este perfil."
    )

    rol = models.CharField(
        max_length=20,
        choices=PerfilRol.choices,
        default=PerfilRol.CLIENTE,
        verbose_name="Rol del usuario",
        help_text="Permite identificar los permisos del usuario."
    )

    createdAt = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha de creación",
        help_text="Fecha y hora en que se creó el perfil."
    )

    class Meta:
        db_table = "perfil_usuario"
        verbose_name = "Perfil de usuario"
        verbose_name_plural = "Perfiles de usuarios"

    def __str__(self):
        return f"{self.usuario.username} - {self.rol}"


# ============================================================
# 10. CLIENTES
# ============================================================

class cliente(models.Model):
    """
    Almacena los datos de las personas que realizan pedidos.

    Nombre y apellido se guardan por separado.
    Ambos admiten entre 3 y 30 caracteres.
    """

    nombre = models.CharField(
        max_length=30,
        validators=[
            MinLengthValidator(3),
            VALIDAR_NOMBRE
        ],
        verbose_name="Nombre",
        help_text="Nombre del cliente. Entre 3 y 30 caracteres."
    )

    apellido = models.CharField(
        max_length=30,
        blank=True,
        default="",
        validators=[
            MinLengthValidator(3),
            VALIDAR_NOMBRE
        ],
        verbose_name="Apellido",
        help_text="Apellido del cliente. Entre 3 y 30 caracteres."
    )

    telefono = models.CharField(
        max_length=16,
        validators=[VALIDAR_TELEFONO],
        verbose_name="Número de teléfono",
        help_text="Teléfono colombiano o internacional válido."
    )

    direccion = models.CharField(
        max_length=120,
        validators=[
            MinLengthValidator(5)
        ],
        verbose_name="Dirección de entrega",
        help_text="Dirección completa. Entre 5 y 120 caracteres."
    )

    createdAt = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha de registro"
    )

    class Meta:
        db_table = "cliente"
        verbose_name = "Cliente"
        verbose_name_plural = "Clientes"
        ordering = ["-createdAt"]

    def clean(self):
        """Normaliza y valida los datos del cliente."""

        super().clean()

        self.nombre = (self.nombre or "").strip()
        self.apellido = (self.apellido or "").strip()
        self.telefono = (self.telefono or "").strip()
        self.direccion = (self.direccion or "").strip()

        errores = {}

        # El nombre siempre es obligatorio.
        if not self.nombre:
            errores["nombre"] = "El nombre del cliente es obligatorio."

        elif len(self.nombre) < 3:
            errores["nombre"] = "El nombre debe contener mínimo 3 caracteres."

        elif len(self.nombre) > 30:
            errores["nombre"] = "El nombre no puede superar los 30 caracteres."

        else:
            try:
                VALIDAR_NOMBRE(self.nombre)
            except ValidationError as exc:
                errores["nombre"] = exc.messages

        # El apellido puede quedar vacío únicamente para
        # conservar registros antiguos durante la transición.
        if self.apellido:
            if len(self.apellido) < 3:
                errores["apellido"] = (
                    "El apellido debe contener mínimo 3 caracteres."
                )
            elif len(self.apellido) > 30:
                errores["apellido"] = (
                    "El apellido no puede superar los 30 caracteres."
                )
            else:
                try:
                    VALIDAR_NOMBRE(self.apellido)
                except ValidationError as exc:
                    errores["apellido"] = exc.messages

        if not self.telefono:
            errores["telefono"] = "El teléfono es obligatorio."

        if not self.direccion:
            errores["direccion"] = "La dirección es obligatoria."

        if errores:
            raise ValidationError(errores)

    def save(self, *args, **kwargs):
        """Valida los datos antes de guardar."""

        self.full_clean()
        return super().save(*args, **kwargs)

    @property
    def nombre_completo(self):
        """Devuelve el nombre y apellido juntos."""

        return f"{self.nombre} {self.apellido}".strip()

    def __str__(self):
        return self.nombre_completo


# ============================================================
# 11. PRODUCTOS
# ============================================================

class producto(models.Model):
    """Administra los productos disponibles en el catálogo."""

    nombre = models.CharField(
        max_length=50,
        validators=[
            MinLengthValidator(3),
            VALIDAR_NOMBRE_PRODUCTO
        ],
        verbose_name="Nombre del producto",
        help_text="Nombre comercial. Entre 3 y 50 caracteres."
    )

    descripcion = models.CharField(
        max_length=200,
        default="",
        blank=True,
        validators=[
            MaxLengthValidator(200),
            validar_texto_sin_controles
        ],
        verbose_name="Descripción",
        help_text="Descripción opcional. Máximo 200 caracteres."
    )

    precio = models.DecimalField(
        max_digits=8,
        decimal_places=0,
        validators=VALIDAR_PRECIO,
        verbose_name="Precio",
        help_text="Precio entre $1 y $99.999.999 COP."
    )

    stock = models.IntegerField(
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(9999)
        ],
        verbose_name="Existencias",
        help_text="Cantidad disponible. Entre 0 y 9.999 unidades."
    )

    categoria = models.CharField(
        max_length=50,
        default="Arepas",
        validators=[
            MinLengthValidator(3),
            VALIDAR_CATEGORIA
        ],
        verbose_name="Categoría",
        help_text="Categoría del producto. Entre 3 y 50 caracteres."
    )

    imagen = models.CharField(
        max_length=200,
        default="/arepa3.jpg",
        blank=True,
        verbose_name="Ruta de imagen",
        help_text="Ruta relativa de la imagen alternativa."
    )

    imagen_archivo = models.ImageField(
        upload_to="arepas/",
        null=True,
        blank=True,
        validators=[
            FileExtensionValidator(
                allowed_extensions=["jpg", "jpeg", "png", "webp"]
            ),
            validar_tamano_imagen
        ],
        verbose_name="Fotografía del producto",
        help_text="Imagen JPG, JPEG, PNG o WEBP. Máximo 5 MB."
    )

    descuento = models.IntegerField(
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100)
        ],
        verbose_name="Descuento",
        help_text="Porcentaje de descuento. Entre 0 y 100."
    )

    activo = models.BooleanField(
        default=True,
        verbose_name="Producto activo",
        help_text="Determina si aparece en el catálogo."
    )

    createdAt = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha de creación"
    )

    class Meta:
        db_table = "producto"
        verbose_name = "Producto"
        verbose_name_plural = "Productos"
        ordering = ["nombre"]

    def clean(self):
        """Limpia los textos y valida nombre y categoría."""

        super().clean()

        self.nombre = (self.nombre or "").strip()
        self.descripcion = (self.descripcion or "").strip()
        self.categoria = (self.categoria or "").strip()
        self.imagen = (self.imagen or "").strip()

        errores = {}

        if self.nombre:
            try:
                VALIDAR_NOMBRE_PRODUCTO(self.nombre)
                validar_sin_numeros(
                    self.nombre,
                    "El nombre del producto no puede contener números."
                )
            except ValidationError as exc:
                errores["nombre"] = exc.messages

        if self.categoria:
            try:
                VALIDAR_CATEGORIA(self.categoria)
                validar_sin_numeros(
                    self.categoria,
                    "La categoría no puede contener números."
                )
            except ValidationError as exc:
                errores["categoria"] = exc.messages

        if errores:
            raise ValidationError(errores)

    def save(self, *args, **kwargs):
        """Valida el producto antes de guardarlo."""

        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.nombre


# ============================================================
# 12. PEDIDOS
# ============================================================

class pedido(models.Model):
    """Registra las compras realizadas por los clientes."""

    cliente = models.ForeignKey(
        cliente,
        on_delete=models.CASCADE,
        db_column="clienteId",
        related_name="pedido",
        verbose_name="Cliente",
        help_text="Cliente que realizó la compra."
    )

    estado = models.CharField(
        max_length=20,
        choices=PedidoEstado.choices,
        default=PedidoEstado.PENDIENTE,
        verbose_name="Estado del pedido",
        help_text="Situación actual del pedido."
    )

    metodo_pago = models.CharField(
        max_length=20,
        choices=MetodoPago.choices,
        default=MetodoPago.EFECTIVO,
        verbose_name="Método de pago",
        help_text="Modalidad de pago seleccionada."
    )

    total = models.DecimalField(
        max_digits=8,
        decimal_places=0,
        validators=VALIDAR_PRECIO,
        verbose_name="Total del pedido",
        help_text="Total entre $1 y $99.999.999 COP."
    )

    observaciones = models.CharField(
        max_length=200,
        blank=True,
        default="",
        validators=[
            MaxLengthValidator(200),
            validar_texto_sin_controles
        ],
        verbose_name="Observaciones",
        help_text="Indicaciones adicionales. Máximo 200 caracteres."
    )

    createdAt = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha de creación"
    )

    class Meta:
        db_table = "pedido"
        verbose_name = "Pedido"
        verbose_name_plural = "Pedidos"
        ordering = ["-createdAt"]

    def clean(self):
        """Elimina espacios sobrantes de las observaciones."""

        super().clean()
        self.observaciones = (self.observaciones or "").strip()

    def save(self, *args, **kwargs):
        """Valida el pedido antes de guardarlo."""

        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"Pedido #{self.id} - "
            f"{self.cliente.nombre_completo}"
        )


# ============================================================
# 13. DETALLES DE PEDIDOS
# ============================================================

class detallepedido(models.Model):
    """Almacena los productos que componen cada pedido."""

    pedido = models.ForeignKey(
        pedido,
        on_delete=models.CASCADE,
        db_column="pedidoId",
        related_name="detallepedido",
        verbose_name="Pedido",
        help_text="Pedido al que pertenece este detalle."
    )

    producto = models.ForeignKey(
        producto,
        on_delete=models.CASCADE,
        db_column="productoId",
        related_name="detalles",
        verbose_name="Producto",
        help_text="Producto incluido en el pedido."
    )

    cantidad = models.IntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(50)
        ],
        verbose_name="Cantidad",
        help_text="Unidades solicitadas. Entre 1 y 50."
    )

    precioUnit = models.DecimalField(
        max_digits=8,
        decimal_places=0,
        validators=VALIDAR_PRECIO,
        verbose_name="Precio unitario",
        help_text="Precio unitario en pesos colombianos."
    )

    class Meta:
        db_table = "detallepedido"
        verbose_name = "Detalle de pedido"
        verbose_name_plural = "Detalles de pedidos"

    @property
    def subtotal(self):
        """Calcula el subtotal del detalle."""

        return self.precioUnit * self.cantidad

    def __str__(self):
        return f"{self.producto.nombre} x {self.cantidad}"


# ============================================================
# 14. USUARIO HISTÓRICO
# ============================================================

class usuario(models.Model):
    """
    Conserva la tabla histórica de usuarios.

    La autenticación principal continúa utilizando Django.

    IMPORTANTE:
    password almacena un hash, no la contraseña original.
    Por eso necesita una longitud de 128 caracteres.
    """

    nombre = models.CharField(
        max_length=30,
        validators=[
            MinLengthValidator(3),
            VALIDAR_NOMBRE
        ],
        verbose_name="Nombre",
        help_text="Nombre del usuario. Entre 3 y 30 caracteres."
    )

    apellido = models.CharField(
        max_length=30,
        blank=True,
        default="",
        validators=[
            MinLengthValidator(3),
            VALIDAR_NOMBRE
        ],
        verbose_name="Apellido",
        help_text="Apellido del usuario. Entre 3 y 30 caracteres."
    )

    email = models.EmailField(
        max_length=50,
        unique=True,
        validators=[validar_correo],
        verbose_name="Correo electrónico",
        help_text="Correo válido y único. Entre 8 y 50 caracteres.",
        error_messages={
            "blank": "El correo electrónico es obligatorio.",
            "unique": "Este correo electrónico ya está registrado."
        }
    )

    # No reducir a 30: este campo almacena el hash completo.
    password = models.CharField(
        max_length=128,
        blank=False,
        verbose_name="Contraseña almacenada",
        help_text=(
            "Almacena el hash seguro de la contraseña. "
            "Nunca debe guardar la contraseña original."
        )
    )

    rol = models.CharField(
        max_length=20,
        choices=UsuarioRol.choices,
        default=UsuarioRol.USUARIO,
        verbose_name="Rol",
        help_text="Tipo de usuario del modelo histórico."
    )

    intentosFallidos = models.IntegerField(
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(
                5,
                message="No se permiten más de 5 intentos fallidos."
            )
        ],
        verbose_name="Intentos fallidos",
        help_text="Intentos de acceso incorrectos. Entre 0 y 5."
    )

    bloqueadoHasta = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Bloqueado hasta",
        help_text="Fecha y hora en que finaliza el bloqueo."
    )

    resetCode = models.CharField(
        max_length=6,
        null=True,
        blank=True,
        validators=[
            RegexValidator(
                regex=r"^[0-9]{6}$",
                message="El código de recuperación debe contener 6 dígitos."
            )
        ],
        verbose_name="Código de recuperación",
        help_text="Código numérico de seis dígitos."
    )

    resetCodeExpires = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Vencimiento del código",
        help_text="Fecha y hora de expiración del código."
    )

    createdAt = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha de creación"
    )

    class Meta:
        db_table = "usuario"
        verbose_name = "Usuario histórico"
        verbose_name_plural = "Usuarios históricos"

    def clean(self):
        """Normaliza y valida los datos del usuario histórico."""

        super().clean()

        self.nombre = (self.nombre or "").strip()
        self.apellido = (self.apellido or "").strip()
        self.email = (self.email or "").strip().lower()

        errores = {}

        if not self.nombre:
            errores["nombre"] = "El nombre del usuario es obligatorio."

        elif len(self.nombre) < 3:
            errores["nombre"] = "El nombre debe contener mínimo 3 caracteres."

        elif len(self.nombre) > 30:
            errores["nombre"] = "El nombre no puede superar los 30 caracteres."

        else:
            try:
                VALIDAR_NOMBRE(self.nombre)
            except ValidationError as exc:
                errores["nombre"] = exc.messages

        # El apellido puede estar vacío en registros antiguos.
        if self.apellido:
            if len(self.apellido) < 3:
                errores["apellido"] = (
                    "El apellido debe contener mínimo 3 caracteres."
                )
            elif len(self.apellido) > 30:
                errores["apellido"] = (
                    "El apellido no puede superar los 30 caracteres."
                )
            else:
                try:
                    VALIDAR_NOMBRE(self.apellido)
                except ValidationError as exc:
                    errores["apellido"] = exc.messages

        if not self.email:
            errores["email"] = "El correo electrónico es obligatorio."

        if not self.password or not self.password.strip():
            errores["password"] = (
                "La contraseña almacenada es obligatoria."
            )

        if errores:
            raise ValidationError(errores)

    def save(self, *args, **kwargs):
        """Valida los datos antes de guardar."""

        self.full_clean()
        return super().save(*args, **kwargs)

    @property
    def nombre_completo(self):
        """Devuelve nombre y apellido juntos."""

        return f"{self.nombre} {self.apellido}".strip()

    def __str__(self):
        return self.email


# ============================================================
# 15. PETICIONES, QUEJAS Y RECLAMOS (PQR)
# ============================================================

class pqr(models.Model):
    """
    Registra las peticiones, quejas y reclamos.

    Almacena por separado:
    - Nombre.
    - Apellido.
    - Contacto.
    - Mensaje.
    - Respuesta.
    - Cuenta que presentó la solicitud.
    - Responsable de responder.
    """

    nombre = models.CharField(
        max_length=30,
        validators=[
            MinLengthValidator(3),
            VALIDAR_NOMBRE
        ],
        verbose_name="Nombre",
        help_text="Nombre de quien presenta la PQR. Entre 3 y 30 caracteres."
    )

    apellido = models.CharField(
        max_length=30,
        blank=True,
        default="",
        validators=[
            MinLengthValidator(3),
            VALIDAR_NOMBRE
        ],
        verbose_name="Apellido",
        help_text="Apellido de quien presenta la PQR. Entre 3 y 30 caracteres."
    )

    contacto = models.CharField(
        max_length=30,
        validators=[validar_contacto_pqr],
        verbose_name="Correo o teléfono de contacto",
        help_text=(
            "Ingresa un correo de hasta 30 caracteres "
            "o un teléfono válido."
        )
    )

    mensaje = models.CharField(
        max_length=200,
        validators=[
            MinLengthValidator(10),
            MaxLengthValidator(200),
            validar_texto_sin_controles
        ],
        verbose_name="Mensaje de la PQR",
        help_text="Explica tu solicitud. Entre 10 y 200 caracteres."
    )

    respuesta = models.CharField(
        max_length=200,
        blank=True,
        default="",
        validators=[
            MaxLengthValidator(200),
            validar_texto_sin_controles
        ],
        verbose_name="Respuesta del equipo",
        help_text=(
            "Respuesta del administrador o empleado. "
            "Puede quedar vacía mientras la PQR esté pendiente. "
            "Cuando se responda debe tener entre 10 y 200 caracteres."
        )
    )

    solicitante = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pqrs_enviadas",
        verbose_name="Cuenta del cliente",
        help_text="Cuenta autenticada que presentó la PQR, si existe."
    )

    respondido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pqrs_respondidas",
        verbose_name="Responsable de la respuesta",
        help_text="Administrador o empleado que respondió la solicitud."
    )

    fecha_respuesta = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Fecha de respuesta",
        help_text="Fecha y hora en que se respondió la PQR."
    )

    createdAt = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha de registro",
        help_text="Fecha y hora en que se presentó la PQR."
    )

    class Meta:
        db_table = "pqr"
        verbose_name = "PQR"
        verbose_name_plural = "PQRs"
        ordering = ["-createdAt"]

    def clean(self):
        """Normaliza y valida los datos de la PQR."""

        super().clean()

        self.nombre = (self.nombre or "").strip()
        self.apellido = (self.apellido or "").strip()
        self.contacto = (self.contacto or "").strip()
        self.mensaje = (self.mensaje or "").strip()
        self.respuesta = (self.respuesta or "").strip()

        errores = {}

        if not self.nombre:
            errores["nombre"] = "El nombre es obligatorio."

        elif len(self.nombre) < 3:
            errores["nombre"] = "El nombre debe contener mínimo 3 caracteres."

        elif len(self.nombre) > 30:
            errores["nombre"] = "El nombre no puede superar los 30 caracteres."

        else:
            try:
                VALIDAR_NOMBRE(self.nombre)
            except ValidationError as exc:
                errores["nombre"] = exc.messages

        # El apellido puede estar vacío en registros anteriores.
        if self.apellido:
            if len(self.apellido) < 3:
                errores["apellido"] = (
                    "El apellido debe contener mínimo 3 caracteres."
                )
            elif len(self.apellido) > 30:
                errores["apellido"] = (
                    "El apellido no puede superar los 30 caracteres."
                )
            else:
                try:
                    VALIDAR_NOMBRE(self.apellido)
                except ValidationError as exc:
                    errores["apellido"] = exc.messages

        if not self.contacto:
            errores["contacto"] = "El contacto es obligatorio."
        else:
            try:
                validar_contacto_pqr(self.contacto)
            except ValidationError as exc:
                errores["contacto"] = exc.messages

        if not self.mensaje:
            errores["mensaje"] = "El mensaje es obligatorio."

        elif len(self.mensaje) < 10:
            errores["mensaje"] = (
                "El mensaje debe contener mínimo 10 caracteres."
            )

        elif len(self.mensaje) > 200:
            errores["mensaje"] = (
                "El mensaje no puede superar los 200 caracteres."
            )

        if self.respuesta:
            if len(self.respuesta) < 10:
                errores["respuesta"] = (
                    "La respuesta debe contener mínimo 10 caracteres."
                )
            elif len(self.respuesta) > 200:
                errores["respuesta"] = (
                    "La respuesta no puede superar los 200 caracteres."
                )

        if errores:
            raise ValidationError(errores)

    def save(self, *args, **kwargs):
        """Ejecuta las validaciones antes de guardar la PQR."""

        self.full_clean()
        return super().save(*args, **kwargs)

    @property
    def nombre_completo(self):
        """Devuelve nombre y apellido para su presentación."""

        return f"{self.nombre} {self.apellido}".strip()

    @property
    def esta_respondida(self):
        """Indica si la PQR tiene una respuesta escrita."""

        return bool(self.respuesta and self.respuesta.strip())

    @property
    def estado_respuesta(self):
        """Devuelve el estado de respuesta de la PQR."""

        return (
            "Respondida"
            if self.esta_respondida
            else "Pendiente"
        )

    def __str__(self):
        return f"PQR de {self.nombre_completo}"
