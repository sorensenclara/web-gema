"""Servidor de la bienvenida de clientes nuevos de GEMA (gema.geneos.com.ar/bienvenida/).

Programa chico que guarda lo que carga el cliente, recibe sus archivos, manda los correos y arma el ZIP para GENEOS.
La web de GEMA (la carpeta de arriba) sigue siendo HTML fijo; este programa solo atiende /api/bienvenida/ y
/bienvenida/descargas/. En la computadora (DEBUG=1) además muestra la web completa en http://localhost:8000/.

Todo lo que cambia entre la computadora y el servidor sale de variables de entorno (archivo servidor/.env, opcional).
"""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent          # gema-web/servidor
SITIO_DIR = BASE_DIR.parent                                # gema-web (la web de GEMA)


def _cargar_env():
    f = BASE_DIR / ".env"
    if f.exists():
        for linea in f.read_text().splitlines():
            linea = linea.strip()
            if linea and not linea.startswith("#") and "=" in linea:
                k, v = linea.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


_cargar_env()
env = os.environ.get

DEBUG = env("DEBUG", "1") == "1"
TESTING = len(sys.argv) > 1 and sys.argv[1] == "test"
SECRET_KEY = env("SECRET_KEY", "solo-para-desarrollo-local-cambiar-en-servidor")
if not DEBUG and SECRET_KEY.startswith("solo-para"):
    raise RuntimeError("Definí SECRET_KEY en el servidor.")
ALLOWED_HOSTS = [h for h in env("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]
CSRF_TRUSTED_ORIGINS = [o for o in env("CSRF_TRUSTED_ORIGINS", "").split(",") if o]

# Datos privados (base de datos y archivos de los clientes). En el servidor van FUERA de la carpeta de la web,
# para que nunca puedan quedar publicados por error: BIENVENIDA_DATOS_DIR es obligatoria con DEBUG=0.
DATOS_DIR = Path(env("BIENVENIDA_DATOS_DIR", str(BASE_DIR / "var")))
if not DEBUG and not env("BIENVENIDA_DATOS_DIR"):
    raise RuntimeError("Definí BIENVENIDA_DATOS_DIR (carpeta privada fuera de la web) en el servidor.")
DATOS_DIR.mkdir(parents=True, exist_ok=True)

INSTALLED_APPS = ["bienvenida", "django.contrib.contenttypes", "django.contrib.staticfiles"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [], "APP_DIRS": True,
              "OPTIONS": {"context_processors": ["django.template.context_processors.request"]}}]
WSGI_APPLICATION = "config.wsgi.application"

if env("DB_NAME"):
    DATABASES = {"default": {"ENGINE": "django.db.backends.postgresql", "NAME": env("DB_NAME"), "USER": env("DB_USER", ""),
                             "PASSWORD": env("DB_PASSWORD", ""), "HOST": env("DB_HOST", "localhost"), "PORT": env("DB_PORT", "5432")}}
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": DATOS_DIR / "bienvenida.sqlite3"}}

LANGUAGE_CODE = "es"
TIME_ZONE = "America/Argentina/Buenos_Aires"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Seguridad
CSRF_COOKIE_SECURE = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "SAMEORIGIN" if DEBUG else "DENY"  # el buzón de desarrollo muestra los correos en un marco
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")  # detrás del proxy (nginx) que atiende el HTTPS
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# Correo. En la computadora los correos de la bienvenida quedan siempre en el buzón local (/dev/correos/):
# nunca salen, aunque haya un SMTP configurado. En el servidor: EMAIL_HOST, EMAIL_PORT, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD.
if env("EMAIL_HOST"):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST, EMAIL_PORT = env("EMAIL_HOST"), int(env("EMAIL_PORT", "587"))
    EMAIL_HOST_USER, EMAIL_HOST_PASSWORD = env("EMAIL_HOST_USER", ""), env("EMAIL_HOST_PASSWORD", "")
    EMAIL_USE_TLS = env("EMAIL_USE_TLS", "1") == "1"
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "GEMA | GENEOS <info@geneos.com.ar>")

LOGGING = {"version": 1, "disable_existing_loggers": False, "handlers": {"consola": {"class": "logging.StreamHandler"}},
           "loggers": {"bienvenida": {"handlers": ["consola"], "level": "INFO"}}}
