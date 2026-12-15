"""Archivos de los clientes: validación en el servidor y almacenamiento privado (fuera de MEDIA_ROOT, nunca con URL pública)."""
import io
import re
import shutil
import zipfile
from pathlib import Path

from . import configuracion as conf

FORMATOS = {"logo": {"png", "jpg", "jpeg"}, "planilla": {"xlsx", "xls", "csv"}}


class ArchivoInvalido(Exception):
    def __init__(self, mensaje, status=400):
        super().__init__(mensaje)
        self.status = status


def tipo_de(campo):
    return "logo" if campo == "logo" else "planilla"


def max_bytes(tipo):
    return (conf.MAX_MB_LOGO() if tipo == "logo" else conf.MAX_MB_PLANILLA()) * 1024 * 1024


def carpeta(solicitud):
    return conf.archivos_dir() / str(solicitud.uid)


def nombre_limpio(nombre):
    nombre = Path(str(nombre or "archivo")).name.strip().replace("\x00", "")
    nombre = re.sub(r"[\\/:*?\"<>|\r\n\t]+", "_", nombre)[:120]
    return nombre or "archivo"


def _contenido_valido(ext, ruta):
    """Revisa el contenido real (no solo la extensión)."""
    cabeza = ruta.open("rb").read(8)
    if ext == "png":
        return cabeza.startswith(b"\x89PNG\r\n\x1a\n") and _imagen_ok(ruta)
    if ext in ("jpg", "jpeg"):
        return cabeza.startswith(b"\xff\xd8\xff") and _imagen_ok(ruta)
    if ext == "xlsx":
        if not zipfile.is_zipfile(ruta):
            return False
        with zipfile.ZipFile(ruta) as z:
            return "[Content_Types].xml" in z.namelist()
    if ext == "xls":
        return cabeza.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1")
    if ext == "csv":
        muestra = ruta.open("rb").read(65536)
        if b"\x00" in muestra:
            return False
        for cod in ("utf-8", "latin-1"):
            try:
                muestra.decode(cod)
                return True
            except UnicodeDecodeError:
                continue
    return False


def _imagen_ok(ruta):
    try:
        from PIL import Image
        with Image.open(ruta) as im:
            im.verify()
        return True
    except Exception:
        return False


def guardar(solicitud, campo, nombre, leer, largo):
    """Guarda el archivo que llega en el cuerpo del pedido. `leer(n)` lee del pedido. Devuelve el registro para solicitud.archivos."""
    tipo = tipo_de(campo)
    nombre = nombre_limpio(nombre)
    ext = nombre.rsplit(".", 1)[-1].lower() if "." in nombre else ""
    if ext not in FORMATOS[tipo]:
        raise ArchivoInvalido("Formato no permitido. " + ("Subí un PNG o JPG." if tipo == "logo" else "Subí una planilla XLSX, XLS o CSV."), 415)
    limite = max_bytes(tipo)
    if largo <= 0:
        raise ArchivoInvalido("El archivo está vacío.")
    if largo > limite:
        raise ArchivoInvalido(f"El archivo supera el máximo de {limite // (1024 * 1024)} MB.", 413)
    d = carpeta(solicitud)
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f".{campo}.subiendo"
    recibido = 0
    with tmp.open("wb") as f:
        while recibido < largo:
            trozo = leer(min(65536, largo - recibido))
            if not trozo:
                break
            recibido += len(trozo)
            if recibido > limite:
                break
            f.write(trozo)
    if recibido != largo:
        tmp.unlink(missing_ok=True)
        raise ArchivoInvalido("El archivo no llegó completo. Volvé a intentarlo.")
    if not _contenido_valido(ext, tmp):
        tmp.unlink(missing_ok=True)
        raise ArchivoInvalido("El contenido del archivo no corresponde a su formato. Revisalo y volvé a subirlo.", 415)
    guardado = f"{campo}.{ext}"
    previo = (solicitud.archivos or {}).get(campo)
    if previo and previo.get("guardado") != guardado:
        (d / previo["guardado"]).unlink(missing_ok=True)
    tmp.replace(d / guardado)
    return {"nombre": nombre, "tamano": recibido, "guardado": guardado}


def eliminar(solicitud, campo):
    previo = (solicitud.archivos or {}).get(campo)
    if previo:
        (carpeta(solicitud) / previo["guardado"]).unlink(missing_ok=True)


def eliminar_todos(solicitud):
    shutil.rmtree(carpeta(solicitud), ignore_errors=True)


def ruta(solicitud, campo):
    previo = (solicitud.archivos or {}).get(campo)
    if not previo:
        return None
    r = carpeta(solicitud) / previo["guardado"]
    return r if r.exists() else None


def slug(texto):
    import unicodedata
    t = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", t).strip("-")[:50] or "empresa"


def nombre_zip(solicitud):
    return f"{solicitud.referencia}-{slug(solicitud.empresa)}.zip"


def armar_zip(solicitud, producto, resumen_txt):
    """ZIP en memoria con los archivos del cliente, con nombres claros y ordenados, más un resumen en texto."""
    buf = io.BytesIO()
    ref = solicitud.referencia
    from .productos import importaciones
    orden = [("logo", "Logo")] + [(f"importacion_{c}", z) for c, _t, z, _g in importaciones(producto, solicitud.plan)]
    if producto.get("planilla_usuarios"):
        orden.append(producto["planilla_usuarios"])
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{ref} - Resumen.txt", resumen_txt)
        n = 1
        for campo, titulo in orden:
            r = ruta(solicitud, campo)
            if r:
                ext = r.suffix.lower()
                z.write(r, f"{n:02d} - {ref} - {titulo}{ext}")
                n += 1
    return buf.getvalue()
