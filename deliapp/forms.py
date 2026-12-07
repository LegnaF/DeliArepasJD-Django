import re

from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User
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
    validar_sin_numeros,
    validar_texto_sin_controles,
)


# =========================================================
# VALIDACIONES GENERALES (SINCRONIZADAS CON MODELS.PY)
# =========================================================

def limpiar_texto(valor):
    """Elimina espacios sobrantes al inicio y al final."""
    return str(valor or "").strip()


def contiene_caracteres_de_control(valor):
    """Detecta caracteres de control no permitidos."""
    return any(
        #ord(caracter) < 32 and caracter not in "\n\r\t" sirve
        #  para detectar caracteres de control, pero 
        # permite saltos de línea, retorno de carro y tabulaciones.
        ord(caracter) < 32 and caracter not in "\n\r\t"
        for caracter in str(valor or "")
    )


def validar_nombre_persona(nombre, minimo=2, maximo=50):
    nombre = limpiar_texto(nombre)

    if not nombre:
        raise forms.ValidationError("El nombre es obligatorio.")

    if len(nombre) < minimo:
        raise forms.ValidationError(
            f"El nombre debe contener mínimo {minimo} caracteres."
        )

    if len(nombre) > maximo:
        raise forms.ValidationError(
            f"El nombre no puede superar los {maximo} caracteres."
        )

    if contiene_caracteres_de_control(nombre):
        raise forms.ValidationError(
            "El texto contiene caracteres de control no permitidos."
        )

    try:
        validar_sin_numeros(nombre, "El nombre no puede contener números.")
        VALIDAR_NOMBRE(nombre)
    except DjangoValidationError as exc:
        raise forms.ValidationError(exc.message)

    return nombre


def validar_telefono(telefono, minimo=10, maximo=16):
    telefono = limpiar_texto(telefono)

    if not telefono:
        raise forms.ValidationError(
            "El teléfono es obligatorio."
        )

    if len(telefono) > maximo:
        raise forms.ValidationError(
            f"El teléfono no puede superar los {maximo} caracteres."
        )

    try:
        VALIDAR_TELEFONO(telefono)
    except DjangoValidationError as exc:
        raise forms.ValidationError(exc.message)

    return telefono


# =========================================================
# FORMULARIO DE REGISTRO DE USUARIOS
# =========================================================

class RegistroForm(forms.Form):
    nombre = forms.CharField(
        label="Nombre completo",
        min_length=2,
        max_length=50,
        widget=forms.TextInput(attrs={
            "class": "formInput",
            "placeholder": "Escribe tu nombre completo",
            "autocomplete": "name",
            "minlength": 2,
            "maxlength": 50,
            #pattern para permitir 
            # letras, tildes, espacios, apóstrofes y guiones,
            #  pero no números
            "pattern": r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+([ '\-][A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)*",
            "title": "Solo se permiten letras, tildes, espacios, apóstrofes y guiones (sin números).",
            "required": True,
        })
    )

    email = forms.EmailField(
        label="Correo electrónico",
        min_length=8,
        max_length=30,
        widget=forms.EmailInput(attrs={
            "class": "formInput",
            "placeholder": "correo@ejemplo.com",
            "autocomplete": "email",
            "minlength": 8,
            "maxlength": 30,
            "required": True,
        })
    )

    password = forms.CharField(
        label="Contraseña",
        min_length=6,
        max_length=255,
        widget=forms.PasswordInput(attrs={
            "class": "formInput",
            "placeholder": "••••••••",
            "autocomplete": "new-password",
            "minlength": 6,
            "maxlength": 255,
            "required": True,
        })
    )

    def clean_nombre(self):
        return validar_nombre_persona(
            self.cleaned_data.get("nombre"),
            minimo=2,
            maximo=50,
        )

    def clean_email(self):
        correo = limpiar_texto(self.cleaned_data.get("email")).lower()
        try:
            validar_correo(correo)
        except DjangoValidationError as exc:
            raise forms.ValidationError(exc.message)

        if (
            User.objects.filter(email__iexact=correo).exists()
            or User.objects.filter(username__iexact=correo).exists()
        ):
            raise forms.ValidationError("Este correo electrónico ya está registrado.")

        return correo


# =========================================================
# FORMULARIO DE PQR (MODELO: pqr)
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
            "nombre": "Nombre del cliente",
            "contacto": "Correo o teléfono de contacto",
            "mensaje": "Mensaje de la PQR",
        }

        widgets = {
            "nombre": forms.TextInput(attrs={
                "class": "formInput",
                "placeholder": "Escribe tu nombre",
                "autocomplete": "name",
                "required": True,
                "minlength": 2,
                "maxlength": 50,
                "pattern": r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+([ '\-][A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)*",
                "title": "Solo se permiten letras, tildes, espacios, apóstrofes y guiones (sin números).",
                "aria-describedby": "error-nombre",
            }),

            "contacto": forms.TextInput(attrs={
                "class": "formInput",
                "placeholder": "Correo electrónico o celular",
                "autocomplete": "email",
                "required": True,
                "minlength": 8,
                "maxlength": 30,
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
            minimo=2,
            maximo=50,
        )

    def clean_contacto(self):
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
            raise forms.ValidationError(exc.message)

        return contacto

    
def clean_mensaje(self):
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

    if len(mensaje) > 200:
        raise forms.ValidationError(
            "El mensaje no puede superar los 200 caracteres."
        )

    if contiene_caracteres_de_control(mensaje):
        raise forms.ValidationError(
            "El mensaje contiene caracteres de control no permitidos."
        )

    if not any(caracter.isalpha() for caracter in mensaje):
        raise forms.ValidationError(
            "El mensaje debe contener palabras."
        )

    return mensaje

# =========================================================
# FORMULARIO DE PRODUCTOS (MODELO: producto)
# =========================================================

class ProductoForm(forms.ModelForm):

    categoria = forms.CharField(
        required=False,
        initial="Arepas",
        min_length=3,
        max_length=50,
        label="Categoría",
        widget=forms.TextInput(attrs={
            "class": "product-input",
            "placeholder": "Ej. Arepas",
            "minlength": 3,
            "maxlength": 50,
            "pattern": r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+([ '\-][A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)*",
            "title": "La categoría solo permite letras, tildes y espacios (sin números).",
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
                "minlength": 3,
                "maxlength": 50,
                "pattern": r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ][A-Za-zÁÉÍÓÚÜÑáéíóúüñ '\-.,()]*",
                "title": "El nombre del producto no puede contener números.",
            }),

            "descripcion": forms.Textarea(attrs={
                "class": "product-input",
                "rows": 4,
                "placeholder": "Describe los ingredientes y características...",
                "maxlength": 200,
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

        if contiene_caracteres_de_control(nombre):
            raise forms.ValidationError(
                "El nombre contiene caracteres de control no permitidos."
            )

        try:
            validar_sin_numeros(nombre, "El nombre del producto no puede contener números.")
            VALIDAR_NOMBRE_PRODUCTO(nombre)
        except DjangoValidationError as exc:
            raise forms.ValidationError(exc.message)

        return nombre

    def clean_categoria(self):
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
            validar_sin_numeros(categoria, "La categoría no puede contener números.")
            VALIDAR_CATEGORIA(categoria)
        except DjangoValidationError as exc:
            raise forms.ValidationError(exc.message)

        return categoria

    def clean_descripcion(self):
        descripcion = limpiar_texto(
            self.cleaned_data.get("descripcion")
        )

        if len(descripcion) > 200:
            raise forms.ValidationError(
                "La descripción no puede superar los 200 caracteres."
            )

        if contiene_caracteres_de_control(descripcion):
            raise forms.ValidationError(
                "La descripción contiene caracteres de control no permitidos."
            )

        return descripcion

    def clean_precio(self):
        precio = self.cleaned_data.get("precio")

        if precio is None or precio < 1:
            raise forms.ValidationError(
                "El precio mínimo permitido es $1."
            )

        if precio > 99999999:
            raise forms.ValidationError(
                "El precio máximo permitido es $99.999.999 (8 dígitos)."
            )

        return precio

    def clean_stock(self):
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
        descuento = self.cleaned_data.get("descuento")

        if descuento is None:
            return 0

        if not 0 <= descuento <= 100:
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
                "La imagen no puede superar el tamaño máximo de 5 MB."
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
# FORMULARIO DE CLIENTES (MODELO: cliente)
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
            "telefono": "Número de teléfono",
            "direccion": "Dirección de entrega",
        }

        widgets = {
            "nombre": forms.TextInput(attrs={
                "class": "formInput",
                "placeholder": "Nombre completo",
                "autocomplete": "name",
                "minlength": 2,
                "maxlength": 50,
                "pattern": r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+([ '\-][A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)*",
                "title": "Solo se permiten letras, tildes, espacios, apóstrofes y guiones (sin números).",
            }),

            "telefono": forms.TextInput(attrs={
                "class": "formInput",
                "placeholder": "Teléfono de contacto",
                "autocomplete": "tel",
                "minlength": 10,
                "maxlength": 16,
            }),

            "direccion": forms.TextInput(attrs={
                "class": "formInput",
                "placeholder": "Dirección de entrega",
                "autocomplete": "street-address",
                "minlength": 5,
                "maxlength": 120,
            }),
        }

    def clean_nombre(self):
        return validar_nombre_persona(
            self.cleaned_data.get("nombre"),
            minimo=2,
            maximo=50,
        )

    def clean_telefono(self):
        return validar_telefono(
            self.cleaned_data.get("telefono")
        )

    def clean_direccion(self):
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
                "La dirección contiene caracteres de control no permitidos."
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
        min_length=2,
        max_length=50,
        widget=forms.TextInput(attrs={
            "class": "formInput",
            "placeholder": "Correo o usuario",
            "autocomplete": "username",
            "autofocus": True,
            "minlength": 2,
            "maxlength": 50,
        })
    )

    password = forms.CharField(
        label="Contraseña",
        max_length=255,
        widget=forms.PasswordInput(attrs={
            "class": "formInput",
            "placeholder": "••••••••",
            "autocomplete": "current-password",
            "maxlength": 255,
        })
    )