
# ============================================================
# AUTENTICACIÓN Y GESTIÓN DE USUARIOS
# Proyecto: Deli Arepas JD
# Aplicación: deliapp
# ============================================================

import hashlib
import logging
import math
import re
import time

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


# ============================================================
# 1. CONFIGURACIÓN GENERAL
# ============================================================

logger = logging.getLogger(__name__)

User = get_user_model()

MAX_INTENTOS_LOGIN = 5
TIEMPO_BLOQUEO_LOGIN = 15 * 60

MENSAJE_BLOQUEO = (
    "Has superado el límite de intentos. "
    "Intenta de nuevo más tarde"
)


# ============================================================
# 2. SEGURIDAD DEL INICIO DE SESIÓN
# ============================================================

def _obtener_clave_login(request, email):
    ip = request.META.get(
        "REMOTE_ADDR",
        "IP-desconocida"
    )

    identificador = f"{ip}:{email.strip().lower()}"

    return hashlib.sha256(
        identificador.encode("utf-8")
    ).hexdigest()


def _obtener_estado_bloqueo(request, email):
    clave = _obtener_clave_login(request, email)
    clave_bloqueo = f"login_bloqueo_{clave}"

    expiracion = cache.get(clave_bloqueo)

    if expiracion is None:
        return 0

    segundos_restantes = math.ceil(
        expiracion - time.time()
    )

    if segundos_restantes <= 0:
        cache.delete(clave_bloqueo)
        cache.delete(f"login_intentos_{clave}")
        return 0

    return segundos_restantes


def _registrar_intento_fallido(request, email):
    clave = _obtener_clave_login(request, email)

    clave_intentos = f"login_intentos_{clave}"
    clave_bloqueo = f"login_bloqueo_{clave}"

    intentos = cache.get(clave_intentos, 0) + 1

    if intentos >= MAX_INTENTOS_LOGIN:
        expiracion = time.time() + TIEMPO_BLOQUEO_LOGIN

        cache.set(
            clave_bloqueo,
            expiracion,
            timeout=TIEMPO_BLOQUEO_LOGIN
        )

        cache.delete(clave_intentos)

        return True

    cache.set(
        clave_intentos,
        intentos,
        timeout=TIEMPO_BLOQUEO_LOGIN
    )

    return False


def _limpiar_intentos_login(request, email):
    clave = _obtener_clave_login(request, email)

    cache.delete(f"login_intentos_{clave}")
    cache.delete(f"login_bloqueo_{clave}")


# ============================================================
# 3. FORMULARIO DE INICIO DE SESIÓN
# ============================================================

class EmailAuthenticationForm(forms.Form):

    email = forms.EmailField(
        required=True,
        label="Correo electrónico",
        widget=forms.EmailInput(attrs={
            "class": "form-control",
            "autocomplete": "email",
        })
    )

    password = forms.CharField(
        required=True,
        label="Contraseña",
        strip=False,
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "autocomplete": "current-password",
        })
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()

        email = (
            cleaned_data.get("email") or ""
        ).strip().lower()

        password = cleaned_data.get("password")

        if email and password:
            usuario_obj = (
                User.objects.filter(
                    email__iexact=email
                ).first()
                or User.objects.filter(
                    username__iexact=email
                ).first()
            )

            if usuario_obj is not None:
                self.user_cache = authenticate(
                    self.request,
                    username=usuario_obj.username,
                    password=password,
                )

            if self.user_cache is None:
                raise ValidationError(
                    "Correo electrónico o contraseña incorrectos.",
                    code="invalid_login",
                )

            if not self.user_cache.is_active:
                raise ValidationError(
                    "Esta cuenta se encuentra inactiva.",
                    code="inactive",
                )

        return cleaned_data

    def get_user(self):
        return self.user_cache

#---------------------------------------------------------
# 4. FORMULARIO DE REGISTRO DE USUARIOS
#---------------------------------------------------------

class RegistroForm(UserCreationForm):
    """
    Registro de usuarios de Deli Arepas JD.

    Nombre de usuario:
    - Mínimo 3 caracteres.
    - Máximo 50 caracteres.
    - Permite espacios entre palabras.
    - Permite letras, números y @ . + - _.

    Correo:
    - Obligatorio.
    - Formato válido.
    - Único.

    Las contraseñas conservan las validaciones originales de Django.
    """

    username = forms.CharField(
        min_length=3,
        max_length=50,
        required=True,
        label="Nombre de usuario",
        strip=True,
        validators=[],
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Ej. Jefferson Alfonso",
            "autocomplete": "username",
            "minlength": "3",
            "maxlength": "50",
        }),
        error_messages={
            "required": "El nombre de usuario es obligatorio.",
            "min_length": "Debe tener mínimo 3 caracteres.",
            "max_length": "No puede superar los 50 caracteres.",
        }
    )

    email = forms.EmailField(
        required=True,
        label="Correo electrónico",
        widget=forms.EmailInput(attrs={
            "class": "form-control",
            "placeholder": "ejemplo@correo.com",
            "autocomplete": "email",
        }),
        error_messages={
            "required": "El correo electrónico es obligatorio.",
            "invalid": "Introduce un correo electrónico válido.",
        }
    )

    class Meta:
        model = User
        fields = ("username", "email")

    def _get_validation_exclusions(self):
        exclude = super()._get_validation_exclusions()
        exclude.add("username")
        return exclude

    def clean_username(self):
        username = self.cleaned_data.get("username", "").strip()

        if len(username) < 3:
            raise ValidationError(
                "El nombre de usuario debe tener mínimo 3 caracteres."
            )

        if len(username) > 50:
            raise ValidationError(
                "El nombre de usuario no puede superar los 50 caracteres."
            )

        if not re.fullmatch(
            r"[\w.@+\- ]+",
            username,
            flags=re.UNICODE
        ):
            raise ValidationError(
                "Solo se permiten letras, números, espacios y los caracteres @ . + - _."
            )

        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError(
                "Este nombre de usuario ya está registrado."
            )

        return username

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip().lower()

        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError(
                "Este correo electrónico ya está registrado."
            )

        return email

# ============================================================
# 5. INICIAR SESIÓN
# ============================================================

def login_usuario(request):

    if request.user.is_authenticated:
        return redirect("inicio")

    email_bloqueado = request.session.get(
        "login_bloqueo_email",
        ""
    )

    email_post = (
        request.POST.get("email") or ""
    ).strip().lower()

    email = (
        email_bloqueado or email_post
    ).strip().lower()

    form = EmailAuthenticationForm(
        request,
        data=request.POST or None
    )

    destino = (
        request.POST.get("next")
        or request.GET.get("next")
        or ""
    )

    bloqueo_segundos = (
        _obtener_estado_bloqueo(request, email)
        if email else 0
    )

    if email_bloqueado and not bloqueo_segundos:
        request.session.pop(
            "login_bloqueo_email",
            None
        )

        email_bloqueado = ""
        email = email_post or ""

        bloqueo_segundos = (
            _obtener_estado_bloqueo(request, email)
            if email else 0
        )

    mensaje_bloqueo = (
        MENSAJE_BLOQUEO
        if bloqueo_segundos
        else ""
    )

    if request.method == "POST":

        if bloqueo_segundos:
            request.session["login_bloqueo_email"] = email

            return render(
                request,
                "deliapp/login.html",
                {
                    "form": form,
                    "next": destino,
                    "bloqueo_activo": True,
                    "bloqueo_segundos": bloqueo_segundos,
                    "mensaje_bloqueo": MENSAJE_BLOQUEO,
                    "email_bloqueado": email,
                }
            )

        if form.is_valid():
            usuario_autenticado = form.get_user()

            _limpiar_intentos_login(
                request,
                email
            )

            request.session.pop(
                "login_bloqueo_email",
                None
            )

            login(
                request,
                usuario_autenticado
            )

            messages.success(
                request,
                "¡Bienvenido a Deli Arepas JD!"
            )

            if destino and url_has_allowed_host_and_scheme(
                url=destino,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure()
            ):
                return redirect(destino)

            return redirect("inicio")

        password_enviado = request.POST.get(
            "password",
            ""
        )

        if email and password_enviado:
            bloqueo_activado = _registrar_intento_fallido(
                request,
                email
            )

            if bloqueo_activado:
                request.session["login_bloqueo_email"] = email

                return render(
                    request,
                    "deliapp/login.html",
                    {
                        "form": form,
                        "next": destino,
                        "bloqueo_activo": True,
                        "bloqueo_segundos": TIEMPO_BLOQUEO_LOGIN,
                        "mensaje_bloqueo": MENSAJE_BLOQUEO,
                        "email_bloqueado": email,
                    }
                )

        messages.error(
            request,
            "No pudimos iniciar sesión. "
            "Revisa tu correo electrónico y contraseña."
        )

        email_bloqueado = email

    if bloqueo_segundos:
        email_bloqueado = email

    return render(
        request,
        "deliapp/login.html",
        {
            "form": form,
            "next": destino,
            "bloqueo_activo": bool(bloqueo_segundos),
            "bloqueo_segundos": bloqueo_segundos,
            "mensaje_bloqueo": mensaje_bloqueo,
            "email_bloqueado": email_bloqueado,
        }
    )


# ============================================================
# 6. REGISTRO DE USUARIOS
# ============================================================

def registro_usuario(request):

    if request.user.is_authenticated:
        return redirect("inicio")

    form = RegistroForm(
        request.POST or None
    )

    if request.method == "POST":

        if form.is_valid():

            usuario = form.save()

            login(
                request,
                usuario,
                backend=(
                    "django.contrib.auth.backends.ModelBackend"
                )
            )

            messages.success(
                request,
                "Tu cuenta ha sido creada correctamente. "
                "¡Bienvenido a Deli Arepas JD!"
            )

            return redirect("inicio")

    return render(
        request,
        "deliapp/registro.html",
        {
            "form": form,
        }
    )


# ============================================================
# 7. RECUPERAR CONTRASEÑA
# ============================================================

def recuperar_password(request):

    if request.user.is_authenticated:
        return redirect("inicio")

    form = PasswordResetForm(
        request.POST or None
    )

    if request.method == "POST" and form.is_valid():

        if (
            not getattr(settings, "EMAIL_HOST_USER", None)
            or not getattr(settings, "EMAIL_HOST_PASSWORD", None)
        ):
            logger.error(
                "Recuperación de contraseña: faltan las credenciales "
                "EMAIL_HOST_USER o EMAIL_HOST_PASSWORD."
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

                return redirect(
                    "password_reset_done"
                )

            except TemplateDoesNotExist:
                logger.exception(
                    "No se encontró una plantilla de recuperación "
                    "de contraseña."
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
                    "Error al preparar o enviar el correo de recuperación."
                )

                messages.error(
                    request,
                    "No fue posible enviar el correo de recuperación. "
                    "Verifica la configuración e inténtalo nuevamente."
                )

            except Exception:
                logger.exception(
                    "Error inesperado durante la recuperación "
                    "de contraseña."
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


# ============================================================
# 8. CERRAR SESIÓN
# ============================================================

@require_POST
def cerrar_sesion(request):

    if request.user.is_authenticated:
        logout(request)

        messages.success(
            request,
            "Has cerrado sesión correctamente."
        )

    return redirect("inicio")
