
"""
MODELOS DE DATOS - DELI AREPAS JD
Aplicación: deliapp

Este archivo define las tablas, relaciones, campos y validaciones
que utiliza el sistema para administrar clientes, productos,
pedidos, usuarios y peticiones, quejas y reclamos (PQR).

IMPORTANTE:
- Los validadores se ejecutan mediante full_clean() y ModelForm.
- El método save() no ejecuta automáticamente todos los validadores.
- Las vistas que crean registros directamente deben validar los datos.
- Los límites de caracteres también se definen en los campos del modelo.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
#from django.core.exceptions import ValidationError permite 
# importar la clase ValidationError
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
# 1. VALIDADORES GENERALES
# ============================================================

# Valida nombres personales.
# Permite letras, tildes, ñ, espacios, apóstrofes y guiones.
# No permite números ni símbolos especiales.
VALIDAR_NOMBRE = RegexValidator(
    regex=r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+(?:[ '\-][A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)*$",
    message=(
        "Escribe un nombre válido. Solo se permiten letras, "
        "tildes, espacios, apóstrofes y guiones."
    )
)


# Valida teléfonos colombianos e internacionales.
# Colombia:
# - Móviles: 10 dígitos que comienzan por 3.
# - Fijos: 10 dígitos con indicativo 60.
# Internacional:
# - Formato E.164, comenzando por + y con máximo 15 dígitos.
VALIDAR_TELEFONO = RegexValidator(
    regex=r"^(?:3[0-9]{9}|60[0-9]{8}|\+[1-9][0-9]{7,14})$",
    #regex=r"^(?:3[0-9]{9}|60[0-9]{8}|\+[1-9][0-9]{7,14})$" esto 
    # permite validar teléfonos colombianos e internacionales.
    message=(
        "Ingresa un teléfono colombiano de 10 dígitos "
        "o un número internacional con prefijo +."
    )
)


# Valida nombres de productos.
# Permite letras, números y signos comerciales básicos.
VALIDAR_NOMBRE_PRODUCTO = RegexValidator(
    #regex permite definir una expresión regular para
    #  validar el formato del nombre del producto.
    regex=r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9][A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9 '\-.,()]*$",
    message="El nombre del producto contiene caracteres no permitidos."
)


# Valida categorías del catálogo.
# Permite letras, tildes, espacios y guiones.
#regexValidator permite definir una expresión regular para
#  validar el formato de la categoría.
VALIDAR_CATEGORIA = RegexValidator(
    regex=r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+(?:[ '\-][A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)*$",
    message="La categoría solo permite letras, tildes y espacios."
)


# Valida los valores monetarios del sistema.
# Mínimo: $1.
# Máximo: $99.999.999 (8 dígitos).
# Los valores se manejan en pesos colombianos sin decimales.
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


def validar_correo(valor):
    """
    Valida que un correo electrónico:
    - Sea obligatorio.
    - Tenga mínimo 8 caracteres.
    - No supere los 30 caracteres.
    - Tenga una estructura válida de correo electrónico.
    """

    #correo = str(valor or "").strip() 
    # convierte el valor a cadena y elimina espacios.
    #or sirve para manejar el caso en que valor sea None.
    correo = str(valor or "").strip()

    if not correo:
        raise ValidationError("El correo electrónico es obligatorio.")

    if len(correo) < 8:
        raise ValidationError(
            "El correo electrónico debe contener mínimo 8 caracteres."
        )

    if len(correo) > 30:
        raise ValidationError(
            "El correo electrónico no puede superar los 30 caracteres."
        )

    try:
        validate_email(correo)
    except ValidationError:
        raise ValidationError(
            "Ingresa un correo electrónico con un formato válido."
        )


def validar_contacto_pqr(valor):
    """
    Permite utilizar un correo electrónico o un teléfono
    como medio de contacto para registrar una PQR.
    """

    contacto = str(valor or "").strip()

    if not contacto:
        #raise lanza una excepción de validación si el contacto está vacío.
        raise ValidationError("El contacto es obligatorio.")

    #if "@" in contacto verifica si el contacto contiene un símbolo @.
    if "@" in contacto:
        validar_correo(contacto)
    else:
        VALIDAR_TELEFONO(contacto)


def validar_texto_sin_controles(valor):
    """
    Evita caracteres de control invisibles que pueden
    ocasionar problemas al procesar o mostrar textos.
    """

    if valor is None:
        return

    if any(
        #if any verifica si algún caracter cumple la condición.
        #ord(caracter) < 32 and caracter not in "\n\r\t"
        #ord(caracter) < 32 verifica si el caracter
        #  es un carácter de control.
        ord(caracter) < 32 and caracter not in "\n\r\t"
        #for caracter in valor itera sobre cada caracter en el texto.
        for caracter in valor
    ):
        raise ValidationError(
            "El texto contiene caracteres de control no permitidos."
        )


def validar_tamano_imagen(archivo):
    """
    Comprueba que una imagen no supere los 5 MB.

    Esta validación controla el tamaño del archivo.
    La extensión permitida se comprueba por separado.
    """

    limite_bytes = 5 * 1024 * 1024

    #if archivo es None, no se realiza la validación de tamaño.
    # Esto permite que el campo de imagen sea opcional.
    #and archivo.size > limite_bytes verifica si el tamaño
    #  del archivo supera el límite.
    if archivo and archivo.size > limite_bytes:
        raise ValidationError(
            "La imagen no puede superar el tamaño máximo de 5 MB."
        )


# ============================================================
# 2. ENUMERACIONES
# ============================================================

class PedidoEstado(models.TextChoices):
    #textChoices permite definir un conjunto de 
    # opciones de texto para un campo de modelo.
    """
    Define los estados que puede tener un pedido.
    """

    PENDIENTE = "PENDIENTE", "Pendiente"
    EN_PREPARACION = "EN_PREPARACION", "En preparación"
    ENTREGADO = "ENTREGADO", "Entregado"
    CANCELADO = "CANCELADO", "Cancelado"


class UsuarioRol(models.TextChoices):
    """
    Define los roles del modelo histórico de usuarios.
    """

    ADMIN = "ADMIN", "Administrador"
    EMPLEADO = "EMPLEADO", "Empleado"
    USUARIO = "USUARIO", "Usuario"


class PerfilRol(models.TextChoices):
    """
    Define los roles de las cuentas asociadas a Django.
    """

    ADMIN = "ADMIN", "Administrador"
    EMPLEADO = "EMPLEADO", "Empleado"
    CLIENTE = "CLIENTE", "Cliente"


# ============================================================
# 3. PERFIL DE USUARIO
# ============================================================

class PerfilUsuario(models.Model):
    """
    Amplía la cuenta de Django con información del negocio.

    Permite identificar si una cuenta corresponde a un
    administrador, empleado o cliente.

    La autenticación continúa siendo administrada por Django.
    """

    
    usuario = models.OneToOneField(
        #settings.AUTH_USER_MODEL se utiliza para 
        # referirse al modelo de usuario configurado en Django.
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
# 4. CLIENTES
# ============================================================

class cliente(models.Model):
    """
    Almacena la información personal y de contacto
    de los clientes que realizan pedidos.
    """

    nombre = models.CharField(
        max_length=50,
        validators=[
            MinLengthValidator(2),
            VALIDAR_NOMBRE
        ],
        #verbose_name y help_text proporcionan información adicional
        # para la interfaz de administración y formularios.
        verbose_name="Nombre completo",
        help_text="Nombre del cliente. Entre 2 y 50 caracteres."
    )

    telefono = models.CharField(
        max_length=16,
        validators=[VALIDAR_TELEFONO],
        verbose_name="Número de teléfono",
        help_text="Teléfono colombiano o internacional válido."
    )

    direccion = models.CharField(
        max_length=120,
        validators=[MinLengthValidator(5)],
        verbose_name="Dirección de entrega",
        help_text="Dirección completa. Entre 5 y 120 caracteres."
    )

    createdAt = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha de registro"
    )

    #class meta sirve para definir metadatos adicionales para el modelo.
    class Meta:
        db_table = "cliente"
        verbose_name = "Cliente"
        verbose_name_plural = "Clientes"
        ordering = ["-createdAt"]

    def clean(self):
        """
        Limpia los espacios innecesarios y verifica
        que los datos principales no estén vacíos.
        """

        #super().clean() ejecuta las validaciones de la clase base.
        super().clean()

        self.nombre = (self.nombre or "").strip()
        self.telefono = (self.telefono or "").strip()
        self.direccion = (self.direccion or "").strip()

        errores = {}

        if not self.nombre:
            errores["nombre"] = "El nombre es obligatorio."

        if not self.telefono:
            errores["telefono"] = "El teléfono es obligatorio."

        if not self.direccion:
            errores["direccion"] = "La dirección es obligatoria."

        if errores:
            raise ValidationError(errores)

    def __str__(self):
        return self.nombre


# ============================================================
# 5. PRODUCTOS
# ============================================================

class producto(models.Model):
    """
    Administra los productos disponibles en el catálogo.

    Contiene información del producto, precio, inventario,
    categoría, descuento e imágenes.
    """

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
        help_text="Descripción opcional del producto. Máximo 200 caracteres."
    )

    precio = models.DecimalField(
        max_digits=8,
        decimal_places=0,
        validators=VALIDAR_PRECIO,
        verbose_name="Precio",
        help_text="Precio entre $1 y $99.999.999 COP, sin decimales."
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
        help_text="Ruta relativa de la imagen utilizada como alternativa."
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
        help_text="Determina si el producto aparece en el catálogo."
    )

    createdAt = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha de creación"
    )

    # class Meta sirve para definir metadatos adicionales para el modelo.
    class Meta:
        db_table = "producto"
        verbose_name = "Producto"
        verbose_name_plural = "Productos"
        # ordering establece el orden predeterminado de los registros.
        ordering = ["nombre"]

    def clean(self):
        """
        Normaliza los textos del producto antes de validarlos.
        """

        #super().clean() ejecuta las validaciones de la clase base.
        super().clean()

        self.nombre = (self.nombre or "").strip()
        self.descripcion = (self.descripcion or "").strip()
        self.categoria = (self.categoria or "").strip()
        self.imagen = (self.imagen or "").strip()

    def __str__(self):
        return self.nombre


# ============================================================
# 6. PEDIDOS
# ============================================================

class pedido(models.Model):
    """
    Registra las compras realizadas por los clientes.

    Cada pedido pertenece a un cliente y contiene su estado,
    valor total, observaciones y fecha de creación.
    """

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

    total = models.DecimalField(
        max_digits=8,
        decimal_places=0,
        validators=VALIDAR_PRECIO,
        verbose_name="Total del pedido",
        help_text="Total entre $1 y $99.999.999 COP, sin decimales."
    )

    observaciones = models.CharField(
        max_length=200,
        blank=True,
        default="",
        validators=[
            MaxLengthValidator(200),
            #validar_texto_sin_controles 
            # evita caracteres de control invisibles
            validar_texto_sin_controles
        ],
        verbose_name="Observaciones",
        help_text="Indicaciones adicionales. Máximo 200 caracteres."
    )

    createdAt = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha de creación"
    )

    #class Meta sirve para definir metadatos adicionales para el modelo.
    class Meta:
        db_table = "pedido"
        verbose_name = "Pedido"
        verbose_name_plural = "Pedidos"
        ordering = ["-createdAt"]

    def clean(self):
        """
        Elimina espacios sobrantes de las observaciones.
        """

        super().clean()
        self.observaciones = (self.observaciones or "").strip()

        # strip elimina los espacios en blanco al inicio y al final.
        # or permite manejar el caso en que observaciones sea None.

    def __str__(self):
        return f"Pedido #{self.id} - {self.cliente.nombre}"


# ============================================================
# 7. DETALLES DE PEDIDOS
# ============================================================

class detallepedido(models.Model):
    """
    Almacena los productos que forman parte de cada pedido.

    Permite conocer el producto comprado, su cantidad
    y el precio unitario aplicado en el momento de la compra.
    """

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
        help_text="Precio unitario entre $1 y $99.999.999 COP."
    )

    class Meta:
        db_table = "detallepedido"
        verbose_name = "Detalle de pedido"
        verbose_name_plural = "Detalles de pedidos"

    #property permite acceder a un método como si fuera un atributo.
    @property
    def subtotal(self):
        """
        Calcula el subtotal multiplicando el precio
        unitario por la cantidad solicitada.
        """

        return self.precioUnit * self.cantidad

    def __str__(self):
        return f"{self.producto.nombre} x {self.cantidad}"


# ============================================================
# 8. USUARIO HISTÓRICO
# ============================================================

class usuario(models.Model):
    """
    Conserva la tabla histórica de usuarios del proyecto.

    La autenticación principal debe utilizar el sistema
    de usuarios de Django.

    El campo password debe almacenar un hash seguro,
    nunca la contraseña original en texto plano.
    """

    nombre = models.CharField(
        max_length=50,
        validators=[
            MinLengthValidator(2),
            VALIDAR_NOMBRE
        ],
        verbose_name="Nombre completo",
        help_text="Nombre de la persona. Entre 2 y 50 caracteres."
    )

    email = models.EmailField(
        max_length=30,
        unique=True,
        validators=[validar_correo],
        verbose_name="Correo electrónico",
        help_text="Correo válido y único. Entre 8 y 30 caracteres.",
        error_messages={
            "blank": "El correo electrónico es obligatorio.",
            "unique": "Este correo electrónico ya está registrado."
        }
    )

    password = models.CharField(
        max_length=255,
        blank=False,
        verbose_name="Contraseña almacenada",
        help_text=(
            "Debe contener un hash seguro de la contraseña. "
            "Nunca almacenar la contraseña original."
        )
    )

    rol = models.CharField(
        max_length=20,
        choices=UsuarioRol.choices,
        default=UsuarioRol.USUARIO,
        verbose_name="Rol",
        help_text="Tipo de usuario registrado en el modelo histórico."
    )

    intentosFallidos = models.IntegerField(
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(1000)
        ],
        verbose_name="Intentos fallidos",
        help_text="Número de intentos de acceso incorrectos."
    )

    bloqueadoHasta = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Bloqueado hasta",
        help_text="Fecha y hora en que finaliza el bloqueo."
    )

    # El campo resetCode se utiliza para almacenar un código temporal
    # que permite a un usuario recuperar el acceso a su cuenta.
    resetCode = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        verbose_name="Código de recuperación",
        help_text="Código utilizado para recuperar el acceso."
    )

    #resetCodeExpires almacena la fecha y hora de expiración 
    # del código de recuperación.
    resetCodeExpires = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Vencimiento del código",
        help_text="Fecha y hora de expiración del código."
    )

    #createdAt registra automáticamente la fecha 
    # y hora de creación del registro.
    createdAt = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Fecha de creación"
    )

    class Meta:
        db_table = "usuario"
        verbose_name = "Usuario histórico"
        verbose_name_plural = "Usuarios históricos"

    def clean(self):
        """
        Normaliza el nombre y el correo y comprueba
        que los datos obligatorios estén diligenciados.
        """

        super().clean()

        self.nombre = (self.nombre or "").strip()
        self.email = (self.email or "").strip().lower()

        errores = {}

        if not self.nombre:
            errores["nombre"] = "El nombre es obligatorio."

        if not self.email:
            errores["email"] = "El correo electrónico es obligatorio."

        if not self.password or not self.password.strip():
            errores["password"] = (
                "La contraseña almacenada es obligatoria."
            )

        if errores:
            raise ValidationError(errores)

    def __str__(self):
        return self.email


# ============================================================
# 9. PETICIONES, QUEJAS Y RECLAMOS (PQR)
# ============================================================

class pqr(models.Model):
    """
    Registra las peticiones, quejas y reclamos de los clientes.

    Permite:
    - Registrar la información de quien presenta la solicitud.
    - Guardar el mensaje de la PQR.
    - Asociar la solicitud con una cuenta de Django.
    - Registrar la respuesta del administrador o empleado.
    - Identificar quién respondió y cuándo lo hizo.
    """

    nombre = models.CharField(
        max_length=50,
        validators=[
            MinLengthValidator(2),
            VALIDAR_NOMBRE
        ],
        verbose_name="Nombre del cliente",
        help_text="Nombre de quien presenta la PQR. Entre 2 y 50 caracteres."
    )

    contacto = models.CharField(
        max_length=30,
        validators=[validar_contacto_pqr],
        verbose_name="Correo o teléfono de contacto",
        help_text=(
            "Ingresa un correo de 8 a 30 caracteres "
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
        #verbose sirve para mostrar
        #  un nombre más amigable en la interfaz de administración.
        verbose_name="Mensaje de la PQR",
        help_text="Explica tu solicitud. Entre 10 y 200 caracteres."
    )

    respuesta = models.CharField(
        max_length=200,
        blank=True,
        default="",
        validators=[
            MaxLengthValidator(200),
            #validar_texto sin controles sirve para evitar 
            # caracteres de control invisibles          vaalilidar_texto_sin_controles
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
        """
        Normaliza los textos y verifica las reglas de la PQR.

        La respuesta puede estar vacía porque una solicitud
        recién creada todavía no ha sido atendida.
        Si se escribe una respuesta, debe tener entre
        10 y 200 caracteres.
        """

        # super().clean() ejecuta las validaciones de la clase base.
        super().clean()

        self.nombre = (self.nombre or "").strip()
        self.contacto = (self.contacto or "").strip()
        self.mensaje = (self.mensaje or "").strip()
        self.respuesta = (self.respuesta or "").strip()

        errores = {}

        # Validación del nombre.
        if not self.nombre:
            errores["nombre"] = "El nombre es obligatorio."
        elif len(self.nombre) < 2:
            errores["nombre"] = (
                "El nombre debe contener mínimo 2 caracteres."
            )
        elif len(self.nombre) > 50:
            errores["nombre"] = (
                "El nombre no puede superar los 50 caracteres."
            )

        # Validación del contacto.
        if not self.contacto:
            errores["contacto"] = "El contacto es obligatorio."

        # Validación del mensaje de la PQR.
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

        # Validación condicional de la respuesta.
        # Si está vacía, la PQR continúa pendiente.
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
            # raise lanza una excepción con los errores encontrados.
            raise ValidationError(errores)

    def __str__(self):
        return f"PQR de {self.nombre}"

    # @property permite acceder a un método como si fuera un atributo.
    @property
    def esta_respondida(self):
        """
        Indica si la PQR ya cuenta con una respuesta.
        """

        return bool(self.respuesta and self.respuesta.strip())

    @property
    def estado_respuesta(self):
        """
        Devuelve el estado de atención de la PQR.
        """

        return "Respondida" if self.esta_respondida else "Pendiente"
