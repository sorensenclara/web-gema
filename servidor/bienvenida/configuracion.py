"""Configuración del circuito de bienvenida. Todo sale de variables de entorno (archivo .env), con valores por defecto
pensados para probar en la computadora. Ninguna credencial vive en el código.

Tres plazos distintos (no confundir):
- Enlace de acceso (magic link): BIENVENIDA_ENLACE_MINUTOS. Un solo uso.
- Sesión en el navegador: BIENVENIDA_SESION_HORAS. Independiente del enlace.
- Conservación del borrador: BIENVENIDA_BORRADOR_DIAS. Independiente de los dos anteriores.
"""
import os
from pathlib import Path

from django.conf import settings


def _env(nombre, defecto=""):
    return os.environ.get(nombre, defecto)


def _int(nombre, defecto):
    try:
        return int(_env(nombre, str(defecto)))
    except ValueError:
        return defecto


def _lista(nombre, defecto=""):
    return [x.strip() for x in _env(nombre, defecto).split(",") if x.strip()]


def url_sitio():
    """Dirección pública de la web de GEMA. La página, la API y la descarga del ZIP están en el mismo dominio,
    así que de acá salen todos los enlaces de los correos. En la computadora: http://localhost:8000."""
    return _env("BIENVENIDA_URL_SITIO", "http://localhost:8000" if settings.DEBUG else "https://gema.geneos.com.ar").rstrip("/")


url_admin = url_sitio  # la API vive en el mismo dominio que la página


CORREO_INSTITUCIONAL = "info@geneos.com.ar"


def remitente():
    """Remitente de todos los correos del circuito. El servidor SMTP tiene que permitir enviar desde esa dirección."""
    return _env("BIENVENIDA_REMITENTE", f"GEMA | GENEOS <{CORREO_INSTITUCIONAL}>")


def responder_a():
    """A dónde van las respuestas del cliente (correo de acceso, confirmación y renovación de descarga)."""
    return _lista("BIENVENIDA_RESPONDER_A", CORREO_INSTITUCIONAL)


def contacto():
    """Correo de contacto institucional que se muestra en los correos y páginas."""
    r = responder_a()
    return r[0] if r else CORREO_INSTITUCIONAL


def destinatarios_internos():
    """Correos de GENEOS que reciben las solicitudes y los únicos autorizados a pedir enlaces de descarga del ZIP.
    Separados por coma: para sumar destinatarios no hace falta tocar el código."""
    return [x.lower() for x in _lista("BIENVENIDA_DESTINATARIOS", CORREO_INSTITUCIONAL)]


def conexion_correo():
    """Conexión de correo del circuito. En desarrollo (DEBUG=1) los correos siempre quedan en el buzón local
    (/dev/correos/), aunque haya un SMTP configurado: las pruebas nunca llegan a info@geneos.com.ar ni a clientes reales.
    En el servidor usa el SMTP configurado en las variables EMAIL_*."""
    from django.core.mail import get_connection
    if settings.DEBUG and not settings.EMAIL_BACKEND.endswith("locmem.EmailBackend"):  # locmem: pruebas automáticas
        return get_connection("bienvenida.correo_dev.Buzon")
    return get_connection()


def whatsapp():
    return _env("BIENVENIDA_WHATSAPP", "5492494521418")


ENLACE_MINUTOS = lambda: _int("BIENVENIDA_ENLACE_MINUTOS", 30)  # noqa: E731
SESION_HORAS = lambda: _int("BIENVENIDA_SESION_HORAS", 12)  # noqa: E731
DESCARGA_DIAS = lambda: _int("BIENVENIDA_DESCARGA_DIAS", 7)  # noqa: E731
BORRADOR_DIAS = lambda: _int("BIENVENIDA_BORRADOR_DIAS", 90)  # noqa: E731
ARCHIVOS_DIAS = lambda: _int("BIENVENIDA_ARCHIVOS_DIAS", 180)  # noqa: E731
MAX_MB_LOGO = lambda: _int("BIENVENIDA_MAX_MB_LOGO", 5)  # noqa: E731
MAX_MB_PLANILLA = lambda: _int("BIENVENIDA_MAX_MB_PLANILLA", 15)  # noqa: E731
REENVIO_SEGUNDOS = lambda: _int("BIENVENIDA_REENVIO_SEGUNDOS", 60)  # noqa: E731
ENLACES_POR_HORA = lambda: _int("BIENVENIDA_ENLACES_POR_HORA", 5)  # noqa: E731
PEDIDOS_POR_IP_HORA = lambda: _int("BIENVENIDA_PEDIDOS_POR_IP_HORA", 20)  # noqa: E731


def archivos_dir():
    """Carpeta privada de los archivos de los clientes (fuera de MEDIA_ROOT: nunca se sirve directo)."""
    return Path(_env("BIENVENIDA_ARCHIVOS_DIR", str(Path(settings.DATOS_DIR) / "archivos")))


def planillas_dir():
    """Planillas modelo oficiales (vacías, públicas): bienvenida/planillas/ de la web de GEMA."""
    return Path(_env("BIENVENIDA_PLANILLAS_DIR", str(Path(settings.SITIO_DIR) / "bienvenida" / "planillas")))


def planillas_disponibles():
    """Nombres de las planillas modelo presentes. El botón «Descargar planilla modelo» se activa solo para estas."""
    d = planillas_dir()
    return sorted(f.name for f in d.glob("*") if f.suffix.lower() in (".xlsx", ".xls", ".csv")) if d.is_dir() else []


def cookie_samesite():
    return _env("BIENVENIDA_COOKIE_SAMESITE", "Lax")


def origenes_permitidos():
    """Webs que pueden usar la API: la propia web de GEMA (mismo dominio) más las de BIENVENIDA_ORIGENES."""
    from urllib.parse import urlsplit
    o = set(_lista("BIENVENIDA_ORIGENES"))
    s = urlsplit(url_sitio())
    if s.netloc:
        o.add(f"{s.scheme}://{s.netloc}")
    if settings.DEBUG:
        o.update({"http://localhost:8000", "http://127.0.0.1:8000"})
    return o
