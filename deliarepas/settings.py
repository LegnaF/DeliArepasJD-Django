
"""
Django settings for deliarepas project.
Configuración de Deli Arepas JD.
"""

from pathlib import Path
import os


# =====================================================
# RUTAS DEL PROYECTO
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent


# =====================================================
# SEGURIDAD
# =====================================================

SECRET_KEY = os.environ.get(
    'DJANGO_SECRET_KEY',
    'django-insecure-cambia-esta-clave-para-desarrollo'
)

DEBUG = True

ALLOWED_HOSTS = [
    'localhost',
    '127.0.0.1',
]


# =====================================================
# APLICACIONES INSTALADAS
# =====================================================

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    'deliapp',
]


# =====================================================
# MIDDLEWARE
# =====================================================

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]


# =====================================================
# CONFIGURACIÓN PRINCIPAL
# =====================================================

ROOT_URLCONF = 'deliarepas.urls'

WSGI_APPLICATION = 'deliarepas.wsgi.application'


# =====================================================
# PLANTILLAS HTML
# =====================================================

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [
            BASE_DIR / 'templates',
        ],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]


# =====================================================
# BASE DE DATOS POSTGRESQL
# =====================================================

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'deliarepas',
        'USER': 'postgres',
        'PASSWORD': '123456',
        'HOST': 'localhost',
        'PORT': '5432',
    }
}


# =====================================================
# VALIDACIÓN DE CONTRASEÑAS
# =====================================================

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': (
            'django.contrib.auth.password_validation.'
            'UserAttributeSimilarityValidator'
        ),
    },
    {
        'NAME': (
            'django.contrib.auth.password_validation.'
            'MinimumLengthValidator'
        ),
    },
    {
        'NAME': (
            'django.contrib.auth.password_validation.'
            'CommonPasswordValidator'
        ),
    },
    {
        'NAME': (
            'django.contrib.auth.password_validation.'
            'NumericPasswordValidator'
        ),
    },
]


# =====================================================
# IDIOMA Y ZONA HORARIA
# =====================================================

LANGUAGE_CODE = 'es'

TIME_ZONE = 'America/Bogota'

USE_I18N = True

USE_TZ = True


# =====================================================
# ARCHIVOS ESTÁTICOS
# =====================================================

STATIC_URL = '/static/'

#STATICFILES_DIRS = [
#    BASE_DIR / 'static',
#]

STATIC_ROOT = BASE_DIR / 'staticfiles'


# =====================================================
# ARCHIVOS MULTIMEDIA
# =====================================================

MEDIA_URL = '/media/'

MEDIA_ROOT = BASE_DIR / 'media'


# =====================================================
# AUTENTICACIÓN
# =====================================================

LOGIN_URL = 'login'

LOGIN_REDIRECT_URL = 'inicio'

LOGOUT_REDIRECT_URL = 'inicio'


# =====================================================
# RECUPERACIÓN DE CONTRASEÑA
# =====================================================

# El enlace de recuperación tiene una duración de 15 minutos.

PASSWORD_RESET_TIMEOUT = 900


# =====================================================
# CORREO ELECTRÓNICO MEDIANTE GMAIL
# =====================================================

EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'

EMAIL_HOST = 'smtp.gmail.com'

EMAIL_PORT = 587

EMAIL_USE_TLS = True

EMAIL_USE_SSL = False

# Reemplazar por tu correo real de Gmail.
EMAIL_HOST_USER = 'deliarepassjd@gmail.com'

# Utilizar una contraseña de aplicación de Google,
# no la contraseña normal de Gmail.
EMAIL_HOST_PASSWORD = 'iomm ebtb tupf rvrq'

DEFAULT_FROM_EMAIL = EMAIL_HOST_USER

EMAIL_SUBJECT_PREFIX = '[Deli Arepas JD] '

EMAIL_TIMEOUT = 20

SERVER_EMAIL = DEFAULT_FROM_EMAIL


# =====================================================
# CACHÉ PARA CONTROL DE INTENTOS DE INICIO DE SESIÓN
# =====================================================

CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'deliarepas-login-lockout',
        'TIMEOUT': 900,
        'OPTIONS': {
            'MAX_ENTRIES': 1000,
        },
    },
}


# =====================================================
# CONFIGURACIÓN DE SESIONES
# =====================================================

SESSION_COOKIE_AGE = 86400

SESSION_SAVE_EVERY_REQUEST = True

SESSION_COOKIE_HTTPONLY = True

CSRF_COOKIE_HTTPONLY = False


# =====================================================
# CLAVE PRIMARIA PREDETERMINADA
# =====================================================

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# =========================================================
# SISTEMA DE REGISTROS LOG - DELI AREPAS JD
# =========================================================

import logging
from logging.handlers import RotatingFileHandler

# Carpeta donde se almacenarán los registros
LOG_DIR = BASE_DIR / 'logs'

# Crear la carpeta automáticamente si no existe
LOG_DIR.mkdir(parents=True, exist_ok=True)

# Configuración general de registros
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,

    'formatters': {
        'detallado': {
            'format': (
                '%(asctime)s | %(levelname)s | '
                '%(name)s | %(message)s'
            ),
            'datefmt': '%Y-%m-%d %H:%M:%S',
        },
    },

    'handlers': {
        'archivo': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': LOG_DIR / 'deliarepas.log',
            'maxBytes': 5 * 1024 * 1024,
            'backupCount': 5,
            'formatter': 'detallado',
            'encoding': 'utf-8',
        },
    },

    'loggers': {
        'django': {
            'handlers': ['archivo'],
            'level': 'INFO',
            'propagate': False,
        },

        'deliapp': {
            'handlers': ['archivo'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}

# =========================================================
# WOMPI COLOMBIA (SANDBOX / PRODUCCIÓN)
# =========================================================
WOMPI_PUBLIC_KEY = "pub_test_7GWFerL4aEfp79VzbjDrJaVd9N9x3zUK"
WOMPI_PRIVATE_KEY = "prv_test_54uQGvdmHwZGIN1upeF3YZ51yYe9TIEx"
WOMPI_INTEGRITY_SECRET = "test_integrity_4bswAPxEc26d5UisUPCXXECS4PkTB8UY"
WOMPI_API_URL = "https://sandbox.wompi.co/v1"  # En producción cambia a https://production.wompi.co/v1