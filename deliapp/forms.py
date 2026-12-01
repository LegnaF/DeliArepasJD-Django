
import re

from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.core.validators import validate_email
from django.core.exceptions import ValidationError as DjangoValidationError

from .models import pqr, producto, cliente


# =========================================================
# VALIDACIONES GENERALES
# =========================================================

def limpiar_texto(valor):
    """Elimina espacios sobrantes al inicio y al final."""
    return str(valor or "").strip()


def contiene_caracteres_de_control(valor):
    """Detecta caracteres de control no permitidos."""
    return any(
        ord(caracter) < 32 and caracter not in "\n\r\t"
        for caracter in valor
    )


def validar_nombre_persona(nombre, minimo=3, maximo=255):
    nombre = limpiar_texto(nombre)

    if not nombre:
        raise forms.ValidationError("Este campo es obligatorio.")

    if len(nombre) < minimo:
        raise forms.ValidationError(
            f"Escribe al menos {minimo} caracteres."
        )

    if len(nombre) > maximo:
        raise forms.ValidationError(
            f"No puede superar los {maximo} caracteres."
        )

    if contiene_caracteres_de_control(nombre):
        raise forms.ValidationError(
            "El texto contiene caracteres no permitidos."
        )

    patron = r"[^\W\d_]+(?:[ '\u2019-][^\W\d_]+)*"

    if not re.fullmatch(patron, nombre, flags=re.UNICODE):
        raise forms.ValidationError(
            "Utiliza únicamente letras, espacios, apóstrofes y guiones."
        )

    palabras = nombre.split()

    if len(palabras) < 2:
        raise forms.ValidationError(
            "Ingresa al menos un nombre y un apellido."
        )

    if any(len(palabra) < 2 for palabra in palabras):
        raise forms.ValidationError(
            "Revisa el nombre y el apellido ingresados."
        )

    return nombre


def validar_telefono(telefono, minimo=7, maximo=15):
    telefono = limpiar_texto(telefono)

    if not telefono:
        raise forms.ValidationError(
            "El número de teléfono es obligatorio."
        )

    if not re.fullmatch(r"[0-9+().\-\s]+", telefono):
        raise forms.ValidationError(
            "El teléfono contiene letras o símbolos no permitidos."
        )

    digitos = re.sub(r"\D", "", telefono)

    if not minimo <= len(digitos) <= maximo:
        raise forms.ValidationError(
            f"El teléfono debe contener entre {minimo} y {maximo} dígitos."
        )

    return telefono


# =========================================================
# FORMULARIO DE PQR
# =========================================================

class PQRForm(forms.ModelForm):

    class Meta:
        model = pqr

        fields = [
            "nombre",
            "contacto",
            "mensaje",
        ]

        labels = {
            "nombre": "Nombre completo",
            "contacto": "Correo electrónico o celular",
            "mensaje": "¿Cómo podemos ayudarte?",
        }

        widgets = {
            "nombre": forms.TextInput(attrs={
                "class": "formInput",
                "placeholder": "Escribe tu nombre y apellido",
                "autocomplete": "name",
                "required": True,
                "minlength": 5,
                "maxlength": 80,
                "aria-describedby": "error-nombre",
            }),

            "contacto": forms.TextInput(attrs={
                "class": "formInput",
                "placeholder": "Correo electrónico o celular",
                "autocomplete": "email",
                "required": True,
                "minlength": 5,
                "maxlength": 150,
                "aria-describedby": "error-contacto",
            }),

            "mensaje": forms.Textarea(attrs={
                "class": "formTextarea",
                "placeholder": "Cuéntanos en qué podemos ayudarte...",
                "rows": 5,
                "required": True,
                "minlength": 10,
                "maxlength": 200,
                "aria-describedby": "error-mensaje",
            }),
        }

    def clean_nombre(self):
        return validar_nombre_persona(
            self.cleaned_data.get("nombre"),
            minimo=5,
            maximo=80,
        )

    def clean_contacto(self):
        contacto = limpiar_texto(
            self.cleaned_data.get("contacto")
        )

        if not contacto:
            raise forms.ValidationError(
                "Ingresa tu correo electrónico o número de celular."
            )

        if len(contacto) > 150:
            raise forms.ValidationError(
                "El contacto no puede superar los 150 caracteres."
            )

        if contiene_caracteres_de_control(contacto):
            raise forms.ValidationError(
                "El contacto contiene caracteres no permitidos."
            )

        # Validar correo y guardarlo siempre en minúsculas.
        try:
            validate_email(contacto)
            return contacto.lower()
        except DjangoValidationError:
            pass

        # Si no es correo, validar como celular colombiano.
        if not re.fullmatch(r"[0-9+().\-\s]+", contacto):
            raise forms.ValidationError(
                "Ingresa un correo válido o un celular sin letras."
            )

        digitos = re.sub(r"\D", "", contacto)

        if len(digitos) != 10 or not digitos.startswith("3"):
            raise forms.ValidationError(
                "Ingresa un celular colombiano válido de 10 dígitos."
            )

        return contacto

    def clean_mensaje(self):
        mensaje = limpiar_texto(
            self.cleaned_data.get("mensaje")
        )

        if not mensaje:
            raise forms.ValidationError(
                "El mensaje de la PQR es obligatorio."
            )

        if len(mensaje) < 10:
            raise forms.ValidationError(
                "Tu mensaje debe tener al menos 10 caracteres."
            )

        if len(mensaje) > 200:
            raise forms.ValidationError(
                "Tu mensaje no puede superar los 200 caracteres."
            )

        if contiene_caracteres_de_control(mensaje):
            raise forms.ValidationError(
                "El mensaje contiene caracteres no permitidos."
            )

        patron = r"""[\w\s.,;:!?¡¿'"()\-]+"""

        if not re.fullmatch(patron, mensaje, flags=re.UNICODE):
            raise forms.ValidationError(
                "Utiliza texto normal y puntuación básica. "
                "No se permiten etiquetas HTML ni código."
            )

        if not any(caracter.isalpha() for caracter in mensaje):
            raise forms.ValidationError(
                "El mensaje debe contener palabras."
            )

        return mensaje


# =========================================================
# FORMULARIO DE PRODUCTOS
# =========================================================

class ProductoForm(forms.ModelForm):

    class Meta:
        model = producto

        fields = [
            "nombre",
            "descripcion",
            "precio",
            "stock",
            "imagen_archivo",
            "descuento",
            "activo",
        ]

        labels = {
            "nombre": "Nombre de la arepa",
            "descripcion": "Descripción",
            "precio": "Precio de venta",
            "stock": "Unidades disponibles",
            "imagen_archivo": "Fotografía de la arepa",
            "descuento": "Descuento (%)",
            "activo": "Producto disponible en el menú",
        }

        widgets = {
            "nombre": forms.TextInput(attrs={
                "class": "product-input",
                "placeholder": "Ej. Arepa de queso",
                "minlength": 3,
                "maxlength": 255,
            }),

            "descripcion": forms.Textarea(attrs={
                "class": "product-input",
                "rows": 4,
                "placeholder": "Describe los ingredientes y características...",
                "maxlength": 1000,
            }),

            "precio": forms.NumberInput(attrs={
                "class": "product-input",
                "min": "0",
                "step": "0.01",
                "placeholder": "Ej. 8000",
            }),

            "stock": forms.NumberInput(attrs={
                "class": "product-input",
                "min": "0",
                "step": "1",
                "placeholder": "Cantidad disponible",
            }),

            "imagen_archivo": forms.ClearableFileInput(attrs={
                "class": "product-file-input",
                "accept": ".jpg,.jpeg,.png,.webp",
            }),

            "descuento": forms.NumberInput(attrs={
                "class": "product-input",
                "min": "0",
                "max": "100",
                "step": "1",
                "placeholder": "0",
            }),

            "activo": forms.CheckboxInput(attrs={
                "class": "product-checkbox",
            }),
        }

    def clean_nombre(self):
        nombre = limpiar_texto(
            self.cleaned_data.get("nombre")
        )

        if len(nombre) < 3:
            raise forms.ValidationError(
                "El nombre debe tener al menos 3 caracteres."
            )

        if len(nombre) > 255:
            raise forms.ValidationError(
                "El nombre no puede superar los 255 caracteres."
            )

        if contiene_caracteres_de_control(nombre):
            raise forms.ValidationError(
                "El nombre contiene caracteres no permitidos."
            )

        return nombre

    def clean_descripcion(self):
        descripcion = limpiar_texto(
            self.cleaned_data.get("descripcion")
        )

        if len(descripcion) > 1000:
            raise forms.ValidationError(
                "La descripción no puede superar los 1.000 caracteres."
            )

        if contiene_caracteres_de_control(descripcion):
            raise forms.ValidationError(
                "La descripción contiene caracteres no permitidos."
            )

        return descripcion

    def clean_precio(self):
        precio = self.cleaned_data.get("precio")

        if precio is None or precio < 0:
            raise forms.ValidationError(
                "El precio debe ser un valor igual o superior a cero."
            )

        return precio

    def clean_stock(self):
        stock = self.cleaned_data.get("stock")

        if stock is None or stock < 0:
            raise forms.ValidationError(
                "El inventario no puede ser negativo."
            )

        return stock

    def clean_descuento(self):
        descuento = self.cleaned_data.get("descuento")

        if descuento is None or not 0 <= descuento <= 100:
            raise forms.ValidationError(
                "El descuento debe estar entre 0 y 100."
            )

        return descuento

    def clean_imagen_archivo(self):
        imagen = self.cleaned_data.get("imagen_archivo")

        if not imagen:
            return imagen

        if imagen.size > 5 * 1024 * 1024:
            raise forms.ValidationError(
                "La imagen no puede superar los 5 MB."
            )

        extensiones = (".jpg", ".jpeg", ".png", ".webp")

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


# =========================================================
# FORMULARIO DE CLIENTES
# =========================================================

class ClienteForm(forms.ModelForm):

    class Meta:
        model = cliente

        fields = [
            "nombre",
            "telefono",
            "direccion",
        ]

        labels = {
            "nombre": "Nombre completo",
            "telefono": "Teléfono",
            "direccion": "Dirección",
        }

        widgets = {
            "nombre": forms.TextInput(attrs={
                "class": "formInput",
                "placeholder": "Nombre completo",
                "autocomplete": "name",
                "minlength": 3,
                "maxlength": 255,
            }),

            "telefono": forms.TextInput(attrs={
                "class": "formInput",
                "placeholder": "Teléfono de contacto",
                "autocomplete": "tel",
                "minlength": 7,
                "maxlength": 50,
            }),

            "direccion": forms.TextInput(attrs={
                "class": "formInput",
                "placeholder": "Dirección de entrega",
                "autocomplete": "street-address",
                "minlength": 5,
                "maxlength": 255,
            }),
        }

    def clean_nombre(self):
        return validar_nombre_persona(
            self.cleaned_data.get("nombre"),
            minimo=3,
            maximo=255,
        )

    def clean_telefono(self):
        return validar_telefono(
            self.cleaned_data.get("telefono"),
            minimo=7,
            maximo=15,
        )

    def clean_direccion(self):
        direccion = limpiar_texto(
            self.cleaned_data.get("direccion")
        )

        if len(direccion) < 5:
            raise forms.ValidationError(
                "La dirección debe tener al menos 5 caracteres."
            )

        if len(direccion) > 255:
            raise forms.ValidationError(
                "La dirección no puede superar los 255 caracteres."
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


# =========================================================
# FORMULARIO DE INICIO DE SESIÓN
# =========================================================

class CustomLoginForm(AuthenticationForm):

    username = forms.CharField(
        label="Usuario o correo electrónico",
        max_length=150,
        widget=forms.TextInput(attrs={
            "class": "formInput",
            "placeholder": "Correo o usuario",
            "autocomplete": "username",
            "autofocus": True,
            "maxlength": 150,
        })
    )

    password = forms.CharField(
        label="Contraseña",
        max_length=128,
        widget=forms.PasswordInput(attrs={
            "class": "formInput",
            "placeholder": "••••••••",
            "autocomplete": "current-password",
            "maxlength": 128,
        })
    )
