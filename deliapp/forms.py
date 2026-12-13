
"""
============================================================================
FORMULARIOS - DELI AREPAS JD
Aplicación: deliapp

Este archivo contiene los formularios utilizados para:
- Registro general de usuarios.
- Inicio de sesión auxiliar.
- Peticiones, quejas y reclamos (PQR).
- Creación y modificación de productos.
- Registro y actualización de clientes.

IMPORTANTE:
- Nombre y apellido son campos independientes.
- Los formularios nuevos exigen nombre y apellido.
- Nombre y apellido: mínimo 3 y máximo 30 caracteres.
- Correo de registro: mínimo 8 y máximo 30 caracteres.
- Contraseña original: mínimo 3 y máximo 30 caracteres.
- Los hashes de contraseña no se validan desde estos formularios.
- Las validaciones se mantienen sincronizadas con models.py.
============================================================================
"""


# ============================================================================
# 1. IMPORTACIONES
# ============================================================================

from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError

from .models import (
    VALIDAR_CATEGORIA,
    VALIDAR_NOMBRE,
    VALIDAR_NOMBRE_PRODUCTO,
    VALIDAR_TELEFONO,
    cliente,
    pqr,
    producto,
    validar_contacto_pqr,
    validar_correo,
    validar_contrasena,
    validar_sin_numeros,
)


# Modelo de usuario configurado en Django.
# Se utiliza get_user_model() para respetar AUTH_USER_MODEL.
User = get_user_model()


# ============================================================================
# 2. CONSTANTES DE VALIDACIÓN
# ============================================================================

MINIMO_NOMBRE = 3
MAXIMO_NOMBRE = 30

MINIMO_CORREO = 8
MAXIMO_CORREO = 30

MINIMO_CONTRASENA = 3
MAXIMO_CONTRASENA = 30

MINIMO_TELEFONO = 9
MAXIMO_TELEFONO = 16

MAXIMO_MENSAJE_PQR = 200


# ============================================================================
# 3. FUNCIONES GENERALES DE VALIDACIÓN
# ============================================================================

def limpiar_texto(valor):
    """
    Elimina los espacios sobrantes al principio y al final.

    También convierte los valores nulos en una cadena vacía.
    """

    return str(valor or "").strip()


def contiene_caracteres_de_control(valor):
    """
    Detecta caracteres de control no permitidos.

    Se permiten saltos de línea, retornos de carro y tabulaciones
    para que los textos multilínea puedan validarse por separado.
    """

    return any(
        ord(caracter) < 32 and caracter not in "\n\r\t"
        for caracter in str(valor or "")
    )


def validar_nombre_persona(
    valor,
    campo="nombre",
    minimo=MINIMO_NOMBRE,
    maximo=MAXIMO_NOMBRE
):
    """
    Valida nombres y apellidos de personas.

    Reglas:
    - El campo es obligatorio.
    - Mínimo 3 caracteres.
    - Máximo 30 caracteres.
    - No permite números.
    - Permite tildes y letra ñ.
    - Permite espacios, apóstrofes y guiones.
    - No permite caracteres de control.
    """

    valor = limpiar_texto(valor)

    if not valor:
        raise forms.ValidationError(
            f"El {campo} es obligatorio."
        )

    if len(valor) < minimo:
        raise forms.ValidationError(
            f"El {campo} debe contener mínimo {minimo} caracteres."
        )

    if len(valor) > maximo:
        raise forms.ValidationError(
            f"El {campo} no puede superar los {maximo} caracteres."
        )

    if contiene_caracteres_de_control(valor):
        raise forms.ValidationError(
            f"El {campo} contiene caracteres no permitidos."
        )

    try:
        # Evita números en nombres y apellidos.
        validar_sin_numeros(
            valor,
            f"El {campo} no puede contener números."
        )

        # Aplica las reglas generales del modelo.
        VALIDAR_NOMBRE(valor)

    except DjangoValidationError as exc:
        raise forms.ValidationError(exc.messages)

    return valor


def validar_telefono(telefono, minimo=MINIMO_TELEFONO, maximo=MAXIMO_TELEFONO):
    """
    Valida teléfonos colombianos e internacionales.

    La validación definitiva del formato se realiza mediante
    VALIDAR_TELEFONO, definido en models.py.
    """

    telefono = limpiar_texto(telefono)

    if not telefono:
        raise forms.ValidationError(
            "El teléfono es obligatorio."
        )

    if len(telefono) < minimo:
        raise forms.ValidationError(
            f"El teléfono debe contener mínimo {minimo} caracteres."
        )

    if len(telefono) > maximo:
        raise forms.ValidationError(
            f"El teléfono no puede superar los {maximo} caracteres."
        )

    try:
        VALIDAR_TELEFONO(telefono)

    except DjangoValidationError as exc:
        raise forms.ValidationError(exc.messages)

    return telefono


def validar_texto_corto(valor, campo, minimo=1, maximo=200):
    """
    Valida textos generales con límites de longitud.

    Se utiliza para campos como descripciones y direcciones.
    """

    valor = limpiar_texto(valor)

    if len(valor) < minimo:
        raise forms.ValidationError(
            f"{campo} debe contener mínimo {minimo} caracteres."
        )

    if len(valor) > maximo:
        raise forms.ValidationError(
            f"{campo} no puede superar los {maximo} caracteres."
        )

    if contiene_caracteres_de_control(valor):
        raise forms.ValidationError(
            f"{campo} contiene caracteres no permitidos."
        )

    return valor


# ============================================================================
# 4. FORMULARIO GENERAL DE REGISTRO
# ============================================================================

class RegistroForm(forms.Form):
    """
    Formulario independiente para validar los datos de registro.

    Campos:
    - Nombre.
    - Apellido.
    - Correo electrónico.
    - Contraseña.
    - Confirmación de contraseña.

    IMPORTANTE:
    La vista registro_usuario que revisamos utiliza el RegistroForm
    definido en auth_views.py, basado en UserCreationForm.

    Este formulario no genera ni guarda por sí mismo una cuenta.
    """

    nombre = forms.CharField(
        label="Nombre",
        min_length=MINIMO_NOMBRE,
        max_length=MAXIMO_NOMBRE,
        required=True,
        strip=True,
        widget=forms.TextInput(attrs={
            "class": "formInput",
            "placeholder": "Escribe tu nombre",
            "autocomplete": "given-name",
            "minlength": str(MINIMO_NOMBRE),
            "maxlength": str(MAXIMO_NOMBRE),
            "required": True,
        }),
        error_messages={
            "required": "El nombre es obligatorio.",
            "min_length": "El nombre debe tener mínimo 3 caracteres.",
            "max_length": "El nombre no puede superar los 30 caracteres.",
        }
    )

    apellido = forms.CharField(
        label="Apellido",
        min_length=MINIMO_NOMBRE,
        max_length=MAXIMO_NOMBRE,
        required=True,
        strip=True,
        widget=forms.TextInput(attrs={
            "class": "formInput",
            "placeholder": "Escribe tu apellido",
            "autocomplete": "family-name",
            "minlength": str(MINIMO_NOMBRE),
            "maxlength": str(MAXIMO_NOMBRE),
            "required": True,
        }),
        error_messages={
            "required": "El apellido es obligatorio.",
            "min_length": "El apellido debe tener mínimo 3 caracteres.",
            "max_length": "El apellido no puede superar los 30 caracteres.",
        }
    )

    email = forms.EmailField(
        label="Correo electrónico",
        min_length=MINIMO_CORREO,
        max_length=MAXIMO_CORREO,
        required=True,
        widget=forms.EmailInput(attrs={
            "class": "formInput",
            "placeholder": "correo@ejemplo.com",
            "autocomplete": "email",
            "minlength": str(MINIMO_CORREO),
            "maxlength": str(MAXIMO_CORREO),
            "required": True,
        }),
        error_messages={
            "required": "El correo electrónico es obligatorio.",
            "invalid": "Introduce un correo electrónico válido.",
            "min_length": "El correo debe tener mínimo 8 caracteres.",
            "max_length": "El correo no puede superar los 30 caracteres.",
        }
    )

    password1 = forms.CharField(
        label="Contraseña",
        min_length=MINIMO_CONTRASENA,
        max_length=MAXIMO_CONTRASENA,
        required=True,
        strip=False,
        widget=forms.PasswordInput(attrs={
            "class": "formInput",
            "placeholder": "Escribe tu contraseña",
            "autocomplete": "new-password",
            "minlength": str(MINIMO_CONTRASENA),
            "maxlength": str(MAXIMO_CONTRASENA),
            "required": True,
        }),
        error_messages={
            "required": "La contraseña es obligatoria.",
            "min_length": "La contraseña debe tener mínimo 3 caracteres.",
            "max_length": "La contraseña no puede superar los 30 caracteres.",
        }
    )

    password2 = forms.CharField(
        label="Confirmar contraseña",
        min_length=MINIMO_CONTRASENA,
        max_length=MAXIMO_CONTRASENA,
        required=True,
        strip=False,
        widget=forms.PasswordInput(attrs={
            "class": "formInput",
            "placeholder": "Confirma tu contraseña",
            "autocomplete": "new-password",
            "minlength": str(MINIMO_CONTRASENA),
            "maxlength": str(MAXIMO_CONTRASENA),
            "required": True,
        }),
        error_messages={
            "required": "Debes confirmar tu contraseña.",
            "min_length": "La contraseña debe tener mínimo 3 caracteres.",
            "max_length": "La contraseña no puede superar los 30 caracteres.",
        }
    )

    def clean_nombre(self):
        """Valida el nombre."""

        return validar_nombre_persona(
            self.cleaned_data.get("nombre"),
            campo="nombre"
        )

    def clean_apellido(self):
        """Valida el apellido."""

        return validar_nombre_persona(
            self.cleaned_data.get("apellido"),
            campo="apellido"
        )

    def clean_email(self):
        """
        Valida el correo electrónico.

        Comprueba:
        - Formato válido.
        - Longitud permitida.
        - Que no esté registrado en User.email.
        - Que no esté ocupado como username.
        """

        correo = limpiar_texto(
            self.cleaned_data.get("email")
        ).lower()

        try:
            validar_correo(correo)

        except DjangoValidationError as exc:
            raise forms.ValidationError(exc.messages)

        if len(correo) > MAXIMO_CORREO:
            raise forms.ValidationError(
                "El correo electrónico no puede superar los 30 caracteres."
            )

        if (
            User.objects.filter(email__iexact=correo).exists()
            or User.objects.filter(username__iexact=correo).exists()
        ):
            raise forms.ValidationError(
                "Este correo electrónico ya está registrado."
            )

        return correo

    def clean_password1(self):
        """Valida la contraseña original mediante el modelo."""

        contrasena = self.cleaned_data.get("password1")

        try:
            validar_contrasena(contrasena)

        except DjangoValidationError as exc:
            raise forms.ValidationError(exc.messages)

        return contrasena

    def clean(self):
        """Comprueba que las dos contraseñas sean iguales."""

        cleaned_data = super().clean()

        contrasena = cleaned_data.get("password1")
        confirmacion = cleaned_data.get("password2")

        if contrasena and confirmacion and contrasena != confirmacion:
            self.add_error(
                "password2",
                "Las contraseñas no coinciden."
            )

        return cleaned_data


# ============================================================================
# 5. FORMULARIO DE PQR
# ============================================================================

class PQRForm(forms.ModelForm):
    """
    Formulario público para registrar peticiones, quejas y reclamos.

    Datos solicitados:
    - Nombre.
    - Apellido.
    - Correo o teléfono de contacto.
    - Mensaje.

    No incluye los campos internos de respuesta, responsable
    ni fecha de respuesta.
    """

    nombre = forms.CharField(
        label="Nombre",
        min_length=MINIMO_NOMBRE,
        max_length=MAXIMO_NOMBRE,
        required=True,
        strip=True,
        widget=forms.TextInput(attrs={
            "class": "formInput",
            "placeholder": "Escribe tu nombre",
            "autocomplete": "given-name",
            "minlength": str(MINIMO_NOMBRE),
            "maxlength": str(MAXIMO_NOMBRE),
            "required": True,
        })
    )

    apellido = forms.CharField(
        label="Apellido",
        min_length=MINIMO_NOMBRE,
        max_length=MAXIMO_NOMBRE,
        required=True,
        strip=True,
        widget=forms.TextInput(attrs={
            "class": "formInput",
            "placeholder": "Escribe tu apellido",
            "autocomplete": "family-name",
            "minlength": str(MINIMO_NOMBRE),
            "maxlength": str(MAXIMO_NOMBRE),
            "required": True,
        })
    )

    class Meta:
        model = pqr

        fields = [
            "nombre",
            "apellido",
            "contacto",
            "mensaje",
        ]

        labels = {
            "nombre": "Nombre",
            "apellido": "Apellido",
            "contacto": "Correo o teléfono de contacto",
            "mensaje": "Mensaje de la PQR",
        }

        widgets = {
            "contacto": forms.TextInput(attrs={
                "class": "formInput",
                "placeholder": "Correo electrónico o celular",
                "autocomplete": "email",
                "maxlength": "30",
                "required": True,
            }),

            "mensaje": forms.Textarea(attrs={
                "class": "formTextarea",
                "placeholder": "Cuéntanos en qué podemos ayudarte...",
                "rows": 5,
                "minlength": "10",
                "maxlength": str(MAXIMO_MENSAJE_PQR),
                "required": True,
            }),
        }

    def clean_nombre(self):
        """Valida el nombre de quien presenta la PQR."""

        return validar_nombre_persona(
            self.cleaned_data.get("nombre"),
            campo="nombre"
        )

    def clean_apellido(self):
        """Valida el apellido de quien presenta la PQR."""

        return validar_nombre_persona(
            self.cleaned_data.get("apellido"),
            campo="apellido"
        )

    def clean_contacto(self):
        """
        Valida el correo electrónico o teléfono de contacto.

        El modelo establece el formato permitido.
        """

        contacto = limpiar_texto(
            self.cleaned_data.get("contacto")
        )

        if not contacto:
            raise forms.ValidationError(
                "El contacto es obligatorio."
            )

        if len(contacto) > 30:
            raise forms.ValidationError(
                "El contacto no puede superar los 30 caracteres."
            )

        if "@" in contacto:
            contacto = contacto.lower()

        try:
            validar_contacto_pqr(contacto)

        except DjangoValidationError as exc:
            raise forms.ValidationError(exc.messages)

        return contacto

    def clean_mensaje(self):
        """Valida el contenido del mensaje de la PQR."""

        mensaje = limpiar_texto(
            self.cleaned_data.get("mensaje")
        )

        if not mensaje:
            raise forms.ValidationError(
                "El mensaje es obligatorio."
            )

        if len(mensaje) < 10:
            raise forms.ValidationError(
                "El mensaje debe contener mínimo 10 caracteres."
            )

        if len(mensaje) > MAXIMO_MENSAJE_PQR:
            raise forms.ValidationError(
                "El mensaje no puede superar los 200 caracteres."
            )

        if contiene_caracteres_de_control(mensaje):
            raise forms.ValidationError(
                "El mensaje contiene caracteres no permitidos."
            )

        if not any(caracter.isalpha() for caracter in mensaje):
            raise forms.ValidationError(
                "El mensaje debe contener palabras."
            )

        return mensaje


# ============================================================================
# 6. FORMULARIO DE PRODUCTOS
# ============================================================================

class ProductoForm(forms.ModelForm):
    """
    Formulario para crear y modificar productos.

    Conserva:
    - Nombre del producto.
    - Descripción.
    - Precio.
    - Stock.
    - Categoría.
    - Imagen.
    - Descuento.
    - Estado activo.
    """

    categoria = forms.CharField(
        required=False,
        initial="Arepas",
        min_length=3,
        max_length=50,
        label="Categoría",
        widget=forms.TextInput(attrs={
            "class": "product-input",
            "placeholder": "Ej. Arepas",
            "minlength": "3",
            "maxlength": "50",
        })
    )

    descuento = forms.IntegerField(
        required=False,
        initial=0,
        min_value=0,
        max_value=100,
        label="Descuento",
        widget=forms.NumberInput(attrs={
            "class": "product-input",
            "min": "0",
            "max": "100",
            "step": "1",
            "placeholder": "0",
        })
    )

    class Meta:
        model = producto

        fields = [
            "nombre",
            "descripcion",
            "precio",
            "stock",
            "categoria",
            "imagen_archivo",
            "descuento",
            "activo",
        ]

        labels = {
            "nombre": "Nombre del producto",
            "descripcion": "Descripción",
            "precio": "Precio",
            "stock": "Existencias",
            "categoria": "Categoría",
            "imagen_archivo": "Fotografía del producto",
            "descuento": "Descuento",
            "activo": "Producto activo",
        }

        widgets = {
            "nombre": forms.TextInput(attrs={
                "class": "product-input",
                "placeholder": "Ej. Arepa de queso",
                "minlength": "3",
                "maxlength": "50",
            }),

            "descripcion": forms.Textarea(attrs={
                "class": "product-input",
                "rows": 4,
                "placeholder": "Describe los ingredientes y características...",
                "maxlength": "200",
            }),

            "precio": forms.NumberInput(attrs={
                "class": "product-input",
                "min": "1",
                "max": "99999999",
                "step": "1",
                "placeholder": "Ej. 8000",
            }),

            "stock": forms.NumberInput(attrs={
                "class": "product-input",
                "min": "0",
                "max": "9999",
                "step": "1",
                "placeholder": "Cantidad disponible",
            }),

            "imagen_archivo": forms.ClearableFileInput(attrs={
                "class": "product-file-input",
                "accept": ".jpg,.jpeg,.png,.webp",
            }),

            "activo": forms.CheckboxInput(attrs={
                "class": "product-checkbox",
            }),
        }

    def clean_nombre(self):
        """Valida el nombre comercial del producto."""

        nombre = limpiar_texto(
            self.cleaned_data.get("nombre")
        )

        if len(nombre) < 3:
            raise forms.ValidationError(
                "El nombre debe tener al menos 3 caracteres."
            )

        if len(nombre) > 50:
            raise forms.ValidationError(
                "El nombre no puede superar los 50 caracteres."
            )

        try:
            validar_sin_numeros(
                nombre,
                "El nombre del producto no puede contener números."
            )

            VALIDAR_NOMBRE_PRODUCTO(nombre)

        except DjangoValidationError as exc:
            raise forms.ValidationError(exc.messages)

        return nombre

    def clean_categoria(self):
        """Valida la categoría del producto."""

        categoria = limpiar_texto(
            self.cleaned_data.get("categoria")
        ) or "Arepas"

        if len(categoria) < 3:
            raise forms.ValidationError(
                "La categoría debe tener al menos 3 caracteres."
            )

        if len(categoria) > 50:
            raise forms.ValidationError(
                "La categoría no puede superar los 50 caracteres."
            )

        try:
            validar_sin_numeros(
                categoria,
                "La categoría no puede contener números."
            )

            VALIDAR_CATEGORIA(categoria)

        except DjangoValidationError as exc:
            raise forms.ValidationError(exc.messages)

        return categoria

    def clean_descripcion(self):
        """Valida la descripción del producto."""

        descripcion = limpiar_texto(
            self.cleaned_data.get("descripcion")
        )

        if len(descripcion) > 200:
            raise forms.ValidationError(
                "La descripción no puede superar los 200 caracteres."
            )

        if contiene_caracteres_de_control(descripcion):
            raise forms.ValidationError(
                "La descripción contiene caracteres no permitidos."
            )

        return descripcion

    def clean_precio(self):
        """Valida el precio en pesos colombianos."""

        precio = self.cleaned_data.get("precio")

        if precio is None or precio < 1:
            raise forms.ValidationError(
                "El precio mínimo permitido es $1."
            )

        if precio > 99999999:
            raise forms.ValidationError(
                "El precio máximo permitido es $99.999.999."
            )

        return precio

    def clean_stock(self):
        """Valida las existencias del producto."""

        stock = self.cleaned_data.get("stock")

        if stock is None or stock < 0:
            raise forms.ValidationError(
                "El inventario no puede ser negativo."
            )

        if stock > 9999:
            raise forms.ValidationError(
                "El inventario máximo permitido es 9.999 unidades."
            )

        return stock

    def clean_descuento(self):
        """Valida el porcentaje de descuento."""

        descuento = self.cleaned_data.get("descuento")

        if descuento is None:
            return 0

        if not 0 <= descuento <= 100:
            raise forms.ValidationError(
                "El descuento debe estar entre 0 y 100."
            )

        return descuento

    def clean_imagen_archivo(self):
        """
        Comprueba que la imagen sea válida.

        Formatos permitidos:
        - JPG.
        - JPEG.
        - PNG.
        - WEBP.

        Tamaño máximo: 5 MB.

        También comprueba que el contenido del archivo
        corresponda realmente a una imagen.
        """

        imagen = self.cleaned_data.get("imagen_archivo")

        # Si no se seleccionó una imagen nueva, conserva la anterior.
        if not imagen:
            return imagen

        if imagen.size > 5 * 1024 * 1024:
            raise forms.ValidationError(
                "La imagen no puede superar los 5 MB."
            )

        extensiones = (
            ".jpg",
            ".jpeg",
            ".png",
            ".webp",
        )

        if not imagen.name.lower().endswith(extensiones):
            raise forms.ValidationError(
                "Selecciona una imagen JPG, JPEG, PNG o WEBP."
            )

        try:
            from PIL import Image

            imagen.seek(0)

            with Image.open(imagen) as imagen_validar:
                imagen_validar.verify()

            imagen.seek(0)

        except Exception:
            raise forms.ValidationError(
                "El archivo seleccionado no es una imagen válida."
            )

        return imagen


# ============================================================================
# 7. FORMULARIO DE CLIENTES
# ============================================================================

class ClienteForm(forms.ModelForm):
    """
    Formulario para registrar y actualizar clientes.

    Datos:
    - Nombre.
    - Apellido.
    - Teléfono.
    - Dirección.

    Nombre y apellido se almacenan de manera independiente.
    """

    nombre = forms.CharField(
        label="Nombre",
        min_length=MINIMO_NOMBRE,
        max_length=MAXIMO_NOMBRE,
        required=True,
        strip=True,
        widget=forms.TextInput(attrs={
            "class": "formInput",
            "placeholder": "Escribe tu nombre",
            "autocomplete": "given-name",
            "minlength": str(MINIMO_NOMBRE),
            "maxlength": str(MAXIMO_NOMBRE),
            "required": True,
        })
    )

    apellido = forms.CharField(
        label="Apellido",
        min_length=MINIMO_NOMBRE,
        max_length=MAXIMO_NOMBRE,
        required=True,
        strip=True,
        widget=forms.TextInput(attrs={
            "class": "formInput",
            "placeholder": "Escribe tu apellido",
            "autocomplete": "family-name",
            "minlength": str(MINIMO_NOMBRE),
            "maxlength": str(MAXIMO_NOMBRE),
            "required": True,
        })
    )

    class Meta:
        model = cliente

        fields = [
            "nombre",
            "apellido",
            "telefono",
            "direccion",
        ]

        labels = {
            "nombre": "Nombre",
            "apellido": "Apellido",
            "telefono": "Número de teléfono",
            "direccion": "Dirección de entrega",
        }

        widgets = {
            "telefono": forms.TextInput(attrs={
                "class": "formInput",
                "placeholder": "Teléfono de contacto",
                "autocomplete": "tel",
                "minlength": str(MINIMO_TELEFONO),
                "maxlength": str(MAXIMO_TELEFONO),
                "required": True,
            }),

            "direccion": forms.TextInput(attrs={
                "class": "formInput",
                "placeholder": "Dirección de entrega",
                "autocomplete": "street-address",
                "minlength": "5",
                "maxlength": "120",
                "required": True,
            }),
        }

    def clean_nombre(self):
        """Valida el nombre del cliente."""

        return validar_nombre_persona(
            self.cleaned_data.get("nombre"),
            campo="nombre"
        )

    def clean_apellido(self):
        """Valida el apellido del cliente."""

        return validar_nombre_persona(
            self.cleaned_data.get("apellido"),
            campo="apellido"
        )

    def clean_telefono(self):
        """Valida el teléfono del cliente."""

        return validar_telefono(
            self.cleaned_data.get("telefono")
        )

    def clean_direccion(self):
        """Valida la dirección de entrega."""

        direccion = limpiar_texto(
            self.cleaned_data.get("direccion")
        )

        if not direccion:
            raise forms.ValidationError(
                "La dirección es obligatoria."
            )

        if len(direccion) < 5:
            raise forms.ValidationError(
                "La dirección debe tener al menos 5 caracteres."
            )

        if len(direccion) > 120:
            raise forms.ValidationError(
                "La dirección no puede superar los 120 caracteres."
            )

        if contiene_caracteres_de_control(direccion):
            raise forms.ValidationError(
                "La dirección contiene caracteres no permitidos."
            )

        if not any(caracter.isalnum() for caracter in direccion):
            raise forms.ValidationError(
                "Ingresa una dirección válida."
            )

        return direccion


# ============================================================================
# 8. FORMULARIO AUXILIAR DE INICIO DE SESIÓN
# ============================================================================

class CustomLoginForm(AuthenticationForm):
    """
    Formulario auxiliar de inicio de sesión.

    Permite ingresar:
    - Nombre de usuario.
    - Correo electrónico.
    - Contraseña.

    Límites:
    - Identificador: entre 3 y 30 caracteres.
    - Contraseña: entre 3 y 30 caracteres.

    IMPORTANTE:
    La vista login_usuario que revisamos utiliza
    EmailAuthenticationForm de auth_views.py.

    Para que este formulario se utilice, debe conectarse
    expresamente a la vista correspondiente.
    """

    username = forms.CharField(
        label="Usuario o correo electrónico",
        min_length=MINIMO_IDENTIFICADOR if False else MINIMO_NOMBRE,
        max_length=MAXIMO_IDENTIFICADOR if False else MAXIMO_NOMBRE,
        required=True,
        strip=True,
        widget=forms.TextInput(attrs={
            "class": "formInput",
            "placeholder": "Correo o usuario",
            "autocomplete": "username",
            "autofocus": True,
            "minlength": str(MINIMO_NOMBRE),
            "maxlength": str(MAXIMO_NOMBRE),
            "required": True,
        }),
        error_messages={
            "required": "El usuario o correo electrónico es obligatorio.",
            "min_length": "El identificador debe tener mínimo 3 caracteres.",
            "max_length": "El identificador no puede superar los 30 caracteres.",
        }
    )

    password = forms.CharField(
        label="Contraseña",
        min_length=MINIMO_CONTRASENA,
        max_length=MAXIMO_CONTRASENA,
        required=True,
        strip=False,
        widget=forms.PasswordInput(attrs={
            "class": "formInput",
            "placeholder": "••••••••",
            "autocomplete": "current-password",
            "minlength": str(MINIMO_CONTRASENA),
            "maxlength": str(MAXIMO_CONTRASENA),
            "required": True,
        }),
        error_messages={
            "required": "La contraseña es obligatoria.",
            "min_length": "La contraseña debe tener mínimo 3 caracteres.",
            "max_length": "La contraseña no puede superar los 30 caracteres.",
        }
    )
