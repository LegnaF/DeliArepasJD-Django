
"""
============================================================================
AUTENTICACIÓN Y GESTIÓN DE USUARIOS - DELI AREPAS JD
Aplicación: deliapp

Este módulo administra:
- Inicio de sesión mediante correo electrónico o nombre de usuario.
- Protección contra intentos fallidos de autenticación.
- Registro de nuevos usuarios.
- Generación automática de nombres de usuario.
- Recuperación de contraseñas por correo electrónico.
- Cierre seguro de sesión.

Las notificaciones de autenticación utilizan la etiqueta "inicio"
cuando deben mostrarse exclusivamente en la página principal.
============================================================================
"""


# ============================================================================
# 1. IMPORTACIONES
# ============================================================================

import hashlib
import logging
import math
import re
import time
import unicodedata

from smtplib import SMTPException

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import (
    authenticate,
    get_user_model,
    login,
    logout,
)
from django.contrib.auth.forms import (
    PasswordResetForm,
    UserCreationForm,
)
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.mail import BadHeaderError
from django.shortcuts import redirect, render
from django.template import TemplateDoesNotExist
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST


# ============================================================================
# 2. CONFIGURACIÓN GENERAL
# ============================================================================

# Registra los errores técnicos sin mostrarlos al usuario.
logger = logging.getLogger(__name__)

# Obtiene el modelo de usuario configurado en Django.
User = get_user_model()

# Máximo de intentos fallidos antes de bloquear el acceso.
MAX_INTENTOS_LOGIN = 5

# Duración del bloqueo: 15 minutos.
TIEMPO_BLOQUEO_LOGIN = 15 * 60

# Mensaje que se muestra durante el bloqueo.
MENSAJE_BLOQUEO = (
    "Has superado el límite de intentos. "
    "Intenta de nuevo más tarde."
)

# Etiqueta de los mensajes que deben aparecer en Inicio.
TAG_MENSAJES_INICIO = "inicio"

# Límites de los campos de autenticación.
MINIMO_IDENTIFICADOR = 3
MAXIMO_IDENTIFICADOR = 30

MINIMO_NOMBRE = 3
MAXIMO_NOMBRE = 30

MAXIMO_CORREO = 30

MINIMO_CONTRASENA = 3
MAXIMO_CONTRASENA = 30


# ============================================================================
# 3. FUNCIONES AUXILIARES PARA EL BLOQUEO
# ============================================================================

def _obtener_clave_login(request, identificador):
    """
    Genera una clave única para identificar los intentos de inicio
    de sesión mediante la dirección IP y el identificador ingresado.

    El identificador puede ser un correo electrónico o username.

    Se utiliza SHA-256 para evitar almacenar directamente
    el identificador en la clave de caché.
    """

    ip = request.META.get("REMOTE_ADDR", "IP-desconocida")

    identificador = (identificador or "").strip().lower()

    contenido = f"{ip}:{identificador}"

    return hashlib.sha256(
        contenido.encode("utf-8")
    ).hexdigest()


def _obtener_estado_bloqueo(request, identificador):
    """
    Comprueba si existe un bloqueo activo.

    Retorna:
    - Los segundos restantes cuando existe un bloqueo.
    - Cero cuando el usuario puede volver a intentarlo.
    """

    if not identificador:
        return 0

    clave = _obtener_clave_login(request, identificador)

    clave_bloqueo = f"login_bloqueo_{clave}"

    expiracion = cache.get(clave_bloqueo)

    if expiracion is None:
        return 0

    segundos_restantes = math.ceil(
        expiracion - time.time()
    )

    if segundos_restantes <= 0:

        # Elimina el bloqueo vencido.
        cache.delete(clave_bloqueo)

        # Elimina también el contador de intentos.
        cache.delete(f"login_intentos_{clave}")

        return 0

    return segundos_restantes


def _registrar_intento_fallido(request, identificador):
    """
    Registra un intento fallido de autenticación.

    Al alcanzar cinco intentos:
    - Activa un bloqueo de quince minutos.
    - Elimina el contador anterior.
    - Retorna True para indicar que se activó el bloqueo.
    """

    clave = _obtener_clave_login(request, identificador)

    clave_intentos = f"login_intentos_{clave}"

    clave_bloqueo = f"login_bloqueo_{clave}"

    # Obtiene el contador actual y suma un intento.
    intentos = cache.get(clave_intentos, 0) + 1

    if intentos >= MAX_INTENTOS_LOGIN:

        # Calcula cuándo finalizará el bloqueo.
        expiracion = time.time() + TIEMPO_BLOQUEO_LOGIN

        # Registra el bloqueo temporal.
        cache.set(
            clave_bloqueo,
            expiracion,
            timeout=TIEMPO_BLOQUEO_LOGIN
        )

        # Reinicia el contador.
        cache.delete(clave_intentos)

        return True

    # Guarda el contador de intentos fallidos.
    cache.set(
        clave_intentos,
        intentos,
        timeout=TIEMPO_BLOQUEO_LOGIN
    )

    return False


def _limpiar_intentos_login(request, identificador):
    """
    Elimina el contador de intentos y el bloqueo cuando
    el usuario consigue autenticarse correctamente.
    """

    clave = _obtener_clave_login(request, identificador)

    cache.delete(f"login_intentos_{clave}")

    cache.delete(f"login_bloqueo_{clave}")


# ============================================================================
# 4. VALIDACIÓN DE NOMBRES Y APELLIDOS
# ============================================================================

def _validar_nombre_persona(valor, etiqueta):
    """
    Valida nombres y apellidos.

    Permite:
    - Letras con tildes.
    - Letra ñ.
    - Espacios entre palabras.
    - Guiones.
    - Apóstrofes.

    No permite:
    - Números.
    - Guiones bajos.
    - Caracteres especiales no permitidos.
    """

    valor = unicodedata.normalize(
        "NFC",
        (valor or "").strip()
    )

    if len(valor) < MINIMO_NOMBRE:
        raise ValidationError(
            f"El {etiqueta.lower()} debe tener mínimo "
            f"{MINIMO_NOMBRE} caracteres."
        )

    if len(valor) > MAXIMO_NOMBRE:
        raise ValidationError(
            f"El {etiqueta.lower()} no puede superar "
            f"los {MAXIMO_NOMBRE} caracteres."
        )

    patron = r"[^\W\d_]+(?:[ '\u2019-][^\W\d_]+)*"

    if not re.fullmatch(patron, valor, flags=re.UNICODE):
        raise ValidationError(
            f"El {etiqueta.lower()} solo puede contener letras, "
            "espacios, guiones o apóstrofes."
        )

    return valor


# ============================================================================
# 5. FORMULARIO DE INICIO DE SESIÓN
# ============================================================================

class EmailAuthenticationForm(forms.Form):
    """
    Formulario de autenticación.

    Permite ingresar:
    - Correo electrónico.
    - Nombre de usuario.

    El campo se mantiene con el nombre "email" para conservar
    la compatibilidad con el template actual de inicio de sesión.
    """

    email = forms.CharField(
        required=True,
        min_length=MINIMO_IDENTIFICADOR,
        max_length=MAXIMO_IDENTIFICADOR,
        label="Correo electrónico o usuario",
        strip=True,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Correo electrónico o usuario",
            "autocomplete": "username",
            "minlength": str(MINIMO_IDENTIFICADOR),
            "maxlength": str(MAXIMO_IDENTIFICADOR),
        }),
        error_messages={
            "required": "Ingresa tu correo electrónico o usuario.",
            "min_length": "El identificador debe tener mínimo 3 caracteres.",
            "max_length": "El identificador no puede superar 30 caracteres.",
        }
    )

    password = forms.CharField(
        required=True,
        min_length=MINIMO_CONTRASENA,
        max_length=MAXIMO_CONTRASENA,
        label="Contraseña",
        strip=False,
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Escribe tu contraseña",
            "autocomplete": "current-password",
            "minlength": str(MINIMO_CONTRASENA),
            "maxlength": str(MAXIMO_CONTRASENA),
        }),
        error_messages={
            "required": "La contraseña es obligatoria.",
            "min_length": "La contraseña debe tener mínimo 3 caracteres.",
            "max_length": "La contraseña no puede superar 30 caracteres.",
        }
    )

    def __init__(self, request=None, *args, **kwargs):
        """
        Guarda la solicitud HTTP para utilizar authenticate()
        durante la comprobación de las credenciales.
        """

        self.request = request
        self.user_cache = None

        super().__init__(*args, **kwargs)

    def clean(self):
        """
        Comprueba las credenciales.

        Primero busca el identificador como correo electrónico.
        Si no encuentra coincidencia, lo busca como username.
        """

        cleaned_data = super().clean()

        identificador = (
            cleaned_data.get("email") or ""
        ).strip()

        password = cleaned_data.get("password")

        if not identificador or not password:
            return cleaned_data

        # Busca primero por correo.
        usuario_obj = User.objects.filter(
            email__iexact=identificador
        ).first()

        # Si no existe, busca por nombre de usuario.
        if usuario_obj is None:
            usuario_obj = User.objects.filter(
                username__iexact=identificador
            ).first()

        if usuario_obj is not None:

            # Comprueba la contraseña mediante Django.
            self.user_cache = authenticate(
                self.request,
                username=usuario_obj.username,
                password=password,
            )

        # No revela si el correo o el usuario existen.
        if self.user_cache is None:
            raise ValidationError(
                "Correo electrónico, usuario o contraseña incorrectos.",
                code="invalid_login"
            )

        # Comprueba el estado de la cuenta.
        if not self.user_cache.is_active:
            raise ValidationError(
                "Esta cuenta se encuentra inactiva.",
                code="inactive"
            )

        return cleaned_data

    def get_user(self):
        """Retorna el usuario autenticado."""

        return self.user_cache


# ============================================================================
# 6. FORMULARIO DE REGISTRO
# ============================================================================

class RegistroForm(UserCreationForm):
    """
    Formulario de registro de Deli Arepas JD.

    Campos:
    - Nombre: entre 3 y 30 caracteres.
    - Apellido: entre 3 y 30 caracteres.
    - Correo: obligatorio y de máximo 30 caracteres.
    - Contraseña: máximo 30 caracteres.

    El username se genera automáticamente a partir del nombre
    y apellido para que el cliente no tenga que inventarlo.
    """

    first_name = forms.CharField(
        min_length=MINIMO_NOMBRE,
        max_length=MAXIMO_NOMBRE,
        required=True,
        label="Nombre",
        strip=True,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Ej. Jefferson",
            "autocomplete": "given-name",
            "minlength": str(MINIMO_NOMBRE),
            "maxlength": str(MAXIMO_NOMBRE),
        }),
        error_messages={
            "required": "El nombre es obligatorio.",
            "min_length": "El nombre debe tener mínimo 3 caracteres.",
            "max_length": "El nombre no puede superar 30 caracteres.",
        }
    )

    last_name = forms.CharField(
        min_length=MINIMO_NOMBRE,
        max_length=MAXIMO_NOMBRE,
        required=True,
        label="Apellido",
        strip=True,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Ej. Alfonso",
            "autocomplete": "family-name",
            "minlength": str(MINIMO_NOMBRE),
            "maxlength": str(MAXIMO_NOMBRE),
        }),
        error_messages={
            "required": "El apellido es obligatorio.",
            "min_length": "El apellido debe tener mínimo 3 caracteres.",
            "max_length": "El apellido no puede superar 30 caracteres.",
        }
    )

    email = forms.EmailField(
        required=True,
        max_length=MAXIMO_CORREO,
        label="Correo electrónico",
        widget=forms.EmailInput(attrs={
            "class": "form-control",
            "placeholder": "ejemplo@correo.com",
            "autocomplete": "email",
            "maxlength": str(MAXIMO_CORREO),
        }),
        error_messages={
            "required": "El correo electrónico es obligatorio.",
            "invalid": "Introduce un correo electrónico válido.",
            "max_length": "El correo no puede superar 30 caracteres.",
        }
    )

    class Meta:
        model = User
        fields = (
            "first_name",
            "last_name",
            "email",
        )

    def __init__(self, *args, **kwargs):
        """
        Configura los campos de contraseña de Django.

        Se conserva la validación de contraseñas configurada
        en el proyecto para no debilitar su seguridad.
        """

        super().__init__(*args, **kwargs)

        self.fields["password1"].min_length = MINIMO_CONTRASENA
        self.fields["password1"].max_length = MAXIMO_CONTRASENA

        self.fields["password2"].min_length = MINIMO_CONTRASENA
        self.fields["password2"].max_length = MAXIMO_CONTRASENA

        for campo in ("password1", "password2"):

            self.fields[campo].widget.attrs.update({
                "class": "form-control",
                "placeholder": (
                    "Escribe tu contraseña"
                    if campo == "password1"
                    else "Confirma tu contraseña"
                ),
                "autocomplete": "new-password",
                "minlength": str(MINIMO_CONTRASENA),
                "maxlength": str(MAXIMO_CONTRASENA),
            })

    def clean_first_name(self):
        """Valida y normaliza el nombre."""

        nombre = self.cleaned_data.get("first_name", "")

        return _validar_nombre_persona(
            nombre,
            "Nombre"
        )

    def clean_last_name(self):
        """Valida y normaliza el apellido."""

        apellido = self.cleaned_data.get("last_name", "")

        return _validar_nombre_persona(
            apellido,
            "Apellido"
        )

    def clean_email(self):
        """
        Normaliza el correo y comprueba que no esté registrado
        ni utilizado como nombre de usuario por otra cuenta.
        """

        email = (
            self.cleaned_data.get("email", "")
            .strip()
            .lower()
        )

        if len(email) > MAXIMO_CORREO:
            raise ValidationError(
                "El correo no puede superar 30 caracteres."
            )

        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError(
                "Este correo electrónico ya está registrado."
            )

        if User.objects.filter(username__iexact=email).exists():
            raise ValidationError(
                "Este correo no puede utilizarse porque ya está "
                "registrado como nombre de usuario."
            )

        return email

    def _generar_username(self):
        """
        Genera un username interno, único y de máximo 30 caracteres.

        Ejemplo:
        Nombre: Juan
        Apellido: Pérez
        Username generado: juan.perez

        Si ya existe, agrega un consecutivo.
        """

        from django.utils.text import slugify

        nombre = self.cleaned_data.get("first_name", "")
        apellido = self.cleaned_data.get("last_name", "")

        base = slugify(
            f"{nombre}.{apellido}"
        ) or "usuario"

        base = base[:MAXIMO_IDENTIFICADOR].rstrip(".-_") or "usuario"

        username = base
        consecutivo = 1

        while User.objects.filter(
            username__iexact=username
        ).exists():

            sufijo = str(consecutivo)

            parte_base = base[
                :MAXIMO_IDENTIFICADOR - len(sufijo)
            ]

            username = f"{parte_base}{sufijo}"

            consecutivo += 1

        return username

    def save(self, commit=True):
        """
        Guarda el usuario.

        UserCreationForm se encarga de almacenar la contraseña
        mediante el mecanismo de hash de Django.

        No se guarda la contraseña como texto plano.
        """

        usuario = super().save(commit=False)

        usuario.first_name = self.cleaned_data["first_name"]
        usuario.last_name = self.cleaned_data["last_name"]
        usuario.email = self.cleaned_data["email"]
        usuario.username = self._generar_username()

        if commit:
            usuario.save()
            self.save_m2m()

        return usuario


# ============================================================================
# 7. VISTA DE INICIO DE SESIÓN
# ============================================================================

def login_usuario(request):
    """
    Gestiona el inicio de sesión.

    Funcionalidades:
    - Acceso mediante correo o username.
    - Máximo cinco intentos fallidos.
    - Bloqueo de quince minutos.
    - Conservación del identificador durante el bloqueo.
    - Redirección segura.
    """

    if request.user.is_authenticated:
        return redirect("inicio")

    # Recupera el identificador asociado a un bloqueo anterior.
    identificador_bloqueado = request.session.get(
        "login_bloqueo_email",
        ""
    )

    # Obtiene el identificador enviado.
    identificador_post = (
        request.POST.get("email") or ""
    ).strip()

    identificador = (
        identificador_bloqueado or identificador_post
    )

    # Inicializa el formulario.
    form = EmailAuthenticationForm(
        request,
        data=request.POST or None
    )

    # Obtiene el destino solicitado.
    destino = (
        request.POST.get("next")
        or request.GET.get("next")
        or ""
    )

    # Comprueba si existe un bloqueo activo.
    bloqueo_segundos = (
        _obtener_estado_bloqueo(
            request,
            identificador
        )
        if identificador else 0
    )

    # Si el bloqueo anterior terminó, limpia la sesión.
    if identificador_bloqueado and not bloqueo_segundos:

        request.session.pop(
            "login_bloqueo_email",
            None
        )

        identificador_bloqueado = ""

        identificador = identificador_post

        bloqueo_segundos = (
            _obtener_estado_bloqueo(
                request,
                identificador
            )
            if identificador else 0
        )

    mensaje_bloqueo = (
        MENSAJE_BLOQUEO
        if bloqueo_segundos
        else ""
    )

    if request.method == "POST":

        # Impide intentar acceder durante un bloqueo activo.
        if bloqueo_segundos:

            request.session["login_bloqueo_email"] = identificador

            return render(
                request,
                "deliapp/login.html",
                {
                    "form": form,
                    "next": destino,
                    "bloqueo_activo": True,
                    "bloqueo_segundos": bloqueo_segundos,
                    "mensaje_bloqueo": MENSAJE_BLOQUEO,
                    "email_bloqueado": identificador,
                }
            )

        if form.is_valid():

            usuario_autenticado = form.get_user()

            # Reinicia los intentos fallidos.
            _limpiar_intentos_login(
                request,
                identificador
            )

            # Elimina el identificador de bloqueo.
            request.session.pop(
                "login_bloqueo_email",
                None
            )

            # Inicia la sesión.
            login(
                request,
                usuario_autenticado
            )

            messages.success(
                request,
                "¡Te damos la bienvenida a Deli Arepas JD!",
                extra_tags=TAG_MENSAJES_INICIO
            )

            # Evita redirecciones hacia sitios externos.
            if destino and url_has_allowed_host_and_scheme(
                url=destino,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure()
            ):
                return redirect(destino)

            return redirect("inicio")

        # Obtiene la contraseña ingresada.
        password_enviado = request.POST.get(
            "password",
            ""
        )

        # Cuenta los intentos cuando se enviaron ambos campos.
        if identificador and password_enviado:

            bloqueo_activado = _registrar_intento_fallido(
                request,
                identificador
            )

            if bloqueo_activado:

                request.session["login_bloqueo_email"] = identificador

                return render(
                    request,
                    "deliapp/login.html",
                    {
                        "form": form,
                        "next": destino,
                        "bloqueo_activo": True,
                        "bloqueo_segundos": TIEMPO_BLOQUEO_LOGIN,
                        "mensaje_bloqueo": MENSAJE_BLOQUEO,
                        "email_bloqueado": identificador,
                    }
                )

        messages.error(
            request,
            "No pudimos iniciar sesión. "
            "Revisa tu correo electrónico o usuario y contraseña."
        )

        identificador_bloqueado = identificador

    if bloqueo_segundos:
        identificador_bloqueado = identificador

    return render(
        request,
        "deliapp/login.html",
        {
            "form": form,
            "next": destino,
            "bloqueo_activo": bool(bloqueo_segundos),
            "bloqueo_segundos": bloqueo_segundos,
            "mensaje_bloqueo": mensaje_bloqueo,
            "email_bloqueado": identificador_bloqueado,
        }
    )


# ============================================================================
# 8. VISTA DE REGISTRO
# ============================================================================

def registro_usuario(request):
    """
    Registra nuevos usuarios.

    Después de crear la cuenta:
    - Genera el username automáticamente.
    - Guarda nombre y apellido por separado.
    - Guarda el correo electrónico.
    - Inicia sesión automáticamente.
    - Redirige a Inicio.
    """

    if request.user.is_authenticated:
        return redirect("inicio")

    form = RegistroForm(
        request.POST or None
    )

    if request.method == "POST" and form.is_valid():

        # Guarda la nueva cuenta.
        usuario = form.save()

        # Inicia sesión con el backend de Django.
        login(
            request,
            usuario,
            backend="django.contrib.auth.backends.ModelBackend"
        )

        messages.success(
            request,
            "Tu cuenta ha sido creada correctamente. "
            "¡Te damos la bienvenida a Deli Arepas JD!",
            extra_tags=TAG_MENSAJES_INICIO
        )

        return redirect("inicio")

    return render(
        request,
        "deliapp/registro.html",
        {
            "form": form,
        }
    )


# ============================================================================
# 9. RECUPERACIÓN DE CONTRASEÑA
# ============================================================================

def recuperar_password(request):
    """
    Gestiona la recuperación de contraseñas.

    Envía un enlace de recuperación al correo registrado,
    utilizando las plantillas personalizadas del proyecto.
    """

    if request.user.is_authenticated:
        return redirect("inicio")

    form = PasswordResetForm(
        request.POST or None
    )

    if request.method == "POST" and form.is_valid():

        # Comprueba la configuración del servicio de correo.
        if (
            not getattr(settings, "EMAIL_HOST_USER", None)
            or not getattr(settings, "EMAIL_HOST_PASSWORD", None)
        ):

            logger.error(
                "Faltan las credenciales del servicio de correo."
            )

            messages.error(
                request,
                "El servicio de correo todavía no está configurado. "
                "Por favor, inténtalo más tarde."
            )

        else:

            try:

                form.save(
                    request=request,
                    use_https=request.is_secure(),
                    email_template_name=(
                        "deliapp/emails/password_reset_email.txt"
                    ),
                    subject_template_name=(
                        "deliapp/emails/password_reset_subject.txt"
                    ),
                    html_email_template_name=(
                        "deliapp/emails/password_reset_email.html"
                    ),
                    extra_email_context={
                        "nombre_negocio": "Deli Arepas JD",
                        "dominio": request.get_host(),
                    },
                )

                return redirect("password_reset_done")

            except TemplateDoesNotExist:

                logger.exception(
                    "No se encontró una plantilla de recuperación."
                )

                messages.error(
                    request,
                    "No se encontraron las plantillas necesarias "
                    "para enviar la recuperación."
                )

            except (
                BadHeaderError,
                SMTPException,
                OSError
            ):

                logger.exception(
                    "Error al enviar el correo de recuperación."
                )

                messages.error(
                    request,
                    "No fue posible enviar el correo de recuperación. "
                    "Verifica la configuración e inténtalo nuevamente."
                )

            except Exception:

                logger.exception(
                    "Error inesperado durante la recuperación."
                )

                messages.error(
                    request,
                    "Ocurrió un problema al procesar la recuperación."
                )

    return render(
        request,
        "deliapp/recuperar_password.html",
        {
            "form": form,
        }
    )


# ============================================================================
# 10. CIERRE DE SESIÓN
# ============================================================================

@require_POST
def cerrar_sesion(request):
    """
    Cierra la sesión del usuario.

    Se utiliza POST para evitar que una solicitud GET
    cierre la sesión accidentalmente.
    """

    if request.user.is_authenticated:

        logout(request)

        messages.success(
            request,
            "Has cerrado sesión correctamente.",
            extra_tags=TAG_MENSAJES_INICIO
        )

    return redirect("inicio")
