"""API de la página de bienvenida (gema.geneos.com.ar/bienvenida/).

Seguridad:
- Acceso solo con el enlace que llega al correo (token aleatorio, guardado como hash, 30 minutos, un solo uso).
- Sesión en una cookie HttpOnly propia (no la del administrador), con su propio vencimiento.
- Protección CSRF: los pedidos que cambian datos tienen que venir de una web autorizada (encabezado Origin) y traer
  el encabezado X-Requested-With, que un formulario de otro sitio no puede enviar sin permiso del servidor (CORS).
- Cada sesión ve únicamente su solicitud: ningún identificador de solicitud viaja en la dirección ni en los datos.
- Los tokens viajan en el cuerpo del pedido (POST), nunca en la dirección: no quedan en los registros del servidor.
"""
import hashlib
import json
import time
from datetime import timedelta
from functools import wraps
from urllib.parse import unquote

from django.conf import settings
from django.core.cache import cache
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import FileResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from . import archivos as arch
from . import configuracion as conf
from . import correos
from .models import Enlace, Sesion, Solicitud, hash_token, nuevo_token
from .productos import campos_archivo, plan_valido
from .productos import producto as get_producto
from .validacion import errores_envio

COOKIE = "gwa_bienvenida"
MAX_BORRADOR = 300_000  # bytes del JSON del borrador


# ------------------------------------------------------------------------------------------------ utilidades
def _huella(request):
    return hashlib.sha256((settings.SECRET_KEY + request.META.get("REMOTE_ADDR", "")).encode()).hexdigest()


def _iso(dt):
    return dt.isoformat() if dt else None


def _json(request):
    try:
        return json.loads(request.body or b"{}")
    except ValueError:
        return None


def _respuesta(request, datos, status=200):
    r = JsonResponse(datos, status=status)
    r["Cache-Control"] = "no-store"
    origen = request.headers.get("Origin")
    if origen and origen in conf.origenes_permitidos():
        r["Access-Control-Allow-Origin"] = origen
        r["Access-Control-Allow-Credentials"] = "true"
        r["Vary"] = "Origin"
    return r


def _cors(r, request):
    origen = request.headers.get("Origin")
    if origen and origen in conf.origenes_permitidos():
        r["Access-Control-Allow-Origin"] = origen
        r["Access-Control-Allow-Credentials"] = "true"
        r["Vary"] = "Origin"
    return r


def _sesion(request, producto):
    valor = request.COOKIES.get(COOKIE)
    if not valor:
        return None
    s = Sesion.objects.select_related("solicitud").filter(token_hash=hash_token(valor), expira__gt=timezone.now(),
                                                         solicitud__producto=producto).first()
    return s.solicitud if s else None


def endpoint(metodos, requiere_sesion=True):
    """Decorador común: CORS con credenciales, verificación de origen (CSRF) y sesión del cliente."""
    def deco(vista):
        @csrf_exempt
        @wraps(vista)
        def envoltura(request, producto, *args, **kwargs):
            p = get_producto(producto)
            if request.method == "OPTIONS":
                r = _respuesta(request, {})
                if r.has_header("Access-Control-Allow-Origin"):
                    r["Access-Control-Allow-Methods"] = ", ".join(sorted(set(metodos) | {"OPTIONS"}))
                    r["Access-Control-Allow-Headers"] = "Content-Type, X-Requested-With, X-Archivo-Nombre, X-CSRFToken"
                    r["Access-Control-Max-Age"] = "600"
                return r
            if p is None:
                return _respuesta(request, {"mensaje": "Producto no disponible."}, 404)
            if request.method not in metodos:
                return _respuesta(request, {"mensaje": "Método no permitido."}, 405)
            if request.method != "GET":
                origen = request.headers.get("Origin")
                if not origen or origen not in conf.origenes_permitidos() or request.headers.get("X-Requested-With") != "fetch":
                    return _respuesta(request, {"mensaje": "Pedido no autorizado."}, 403)
            solicitud = None
            if requiere_sesion:
                solicitud = _sesion(request, producto)
                if solicitud is None:
                    return _respuesta(request, {"mensaje": "Tu sesión venció. Pedí un nuevo enlace de acceso."}, 401)
            return vista(request, producto, p, solicitud, *args, **kwargs)
        return envoltura
    return deco


def _reintentar_avisos():
    """Reintento de avisos fallidos aprovechando el tráfico de la página (sin tareas programadas obligatorias)."""
    if cache.get("bienvenida-reintento"):
        return
    cache.set("bienvenida-reintento", 1, 600)
    try:
        correos.reintentar_pendientes(limite=3)
    except Exception:  # noqa: BLE001
        pass


def _archivos_publicos(s):
    out = {}
    for campo, a in (s.archivos or {}).items():
        out[campo] = {"nombre": a["nombre"], "tamano": a["tamano"], "subido": a.get("subido")}
        if campo == "logo":
            out[campo]["url"] = f"{conf.url_admin()}/api/bienvenida/{s.producto}/archivos/logo/?v={int(time.time())}"
    return out


def _estado(s):
    if s.estado == "enviada":
        return "enviada"
    return "nueva" if s.version == 0 and not s.archivos else "en_progreso"


def _datos_sesion(s):
    return {
        "entorno": "demo" if s.es_demo else ("desarrollo" if settings.DEBUG else "produccion"),
        "estado": _estado(s), "plan": s.plan, "email": s.email,
        "referencia": s.referencia, "enviada": _iso(s.enviada),
        "borrador": {"datos": s.datos or None, "paso": s.paso, "version": s.version, "actualizado": _iso(s.actualizada)},
        "archivos": _archivos_publicos(s),
        "limites": {"logo": conf.MAX_MB_LOGO(), "planilla": conf.MAX_MB_PLANILLA()},
        "planillas": conf.planillas_disponibles(),
    }


def _iniciar_sesion(request, s, datos):
    valor, h = nuevo_token()
    horas = conf.SESION_HORAS()
    Sesion.objects.create(solicitud=s, token_hash=h, expira=timezone.now() + timedelta(hours=horas))
    r = _respuesta(request, datos)
    r.set_cookie(COOKIE, valor, max_age=horas * 3600, path="/api/bienvenida/", httponly=True,
                 secure=not settings.DEBUG, samesite=conf.cookie_samesite())
    return r


# ------------------------------------------------------------------------------------------------ acceso por correo
@endpoint(["POST"], requiere_sesion=False)
def pedir_acceso(request, producto, p, _s):
    d = _json(request) or {}
    email = str(d.get("email", "")).strip().lower()[:254]
    try:
        validate_email(email)
    except Exception:
        return _respuesta(request, {"mensaje": "Revisá el correo: debería tener el formato nombre@empresa.com.ar."}, 400)
    ahora, huella = timezone.now(), _huella(request)
    hora_atras = ahora - timedelta(hours=1)
    recientes = Enlace.objects.filter(proposito="acceso", producto=producto, email=email, creado__gte=hora_atras)
    ultimo = recientes.order_by("-creado").first()
    espera = conf.REENVIO_SEGUNDOS()
    if ultimo and (ahora - ultimo.creado).total_seconds() < espera:
        falta = int(espera - (ahora - ultimo.creado).total_seconds()) + 1
        return _respuesta(request, {"mensaje": f"Ya te enviamos un enlace. Podés pedir otro en {falta} segundos.", "reenviar_en": falta}, 429)
    if recientes.count() >= conf.ENLACES_POR_HORA():
        primero = recientes.order_by("creado").first()
        falta = int((primero.creado + timedelta(hours=1) - ahora).total_seconds()) + 1
        return _respuesta(request, {"mensaje": "Pediste varios enlaces seguidos. Revisá tu correo o probá más tarde.", "reenviar_en": falta}, 429)
    if Enlace.objects.filter(ip_hash=huella, creado__gte=hora_atras).count() >= conf.PEDIDOS_POR_IP_HORA():
        return _respuesta(request, {"mensaje": "Recibimos muchos pedidos desde tu conexión. Probá más tarde.", "reenviar_en": 600}, 429)
    # El plan sale del enlace fijo desde el que entró el cliente (/bienvenida/basico/ o /bienvenida/plus/)
    plan = plan_valido(p, str(d.get("plan") or "")) or p["plan_inicial"]
    token, h = nuevo_token()
    enlace = Enlace.objects.create(proposito="acceso", producto=producto, email=email, token_hash=h, ip_hash=huella, plan=plan,
                                   expira=ahora + timedelta(minutes=conf.ENLACE_MINUTOS()))
    try:
        correos.enviar_acceso(email, token, producto)
    except Exception:  # noqa: BLE001
        enlace.delete()
        return _respuesta(request, {"mensaje": "No pudimos enviar el correo en este momento. Probá de nuevo en unos minutos o escribinos por WhatsApp."}, 503)
    _reintentar_avisos()
    return _respuesta(request, {"email": email, "minutos": conf.ENLACE_MINUTOS(), "reenviar_en": espera})


@endpoint(["POST"], requiere_sesion=False)
def validar_acceso(request, producto, p, _s):
    d = _json(request) or {}
    token = str(d.get("token", "")).strip()[:100]
    enlace = Enlace.objects.filter(proposito="acceso", producto=producto, token_hash=hash_token(token)).first() if token else None
    if enlace is None:
        return _respuesta(request, {"motivo": "invalido", "mensaje": "El enlace no es válido."}, 400)
    if enlace.usado:
        return _respuesta(request, {"motivo": "usado", "mensaje": "Este enlace ya se usó."}, 400)
    if enlace.expira <= timezone.now():
        return _respuesta(request, {"motivo": "vencido", "mensaje": "Este enlace venció."}, 400)
    # Un solo uso, aunque lleguen dos pedidos a la vez
    if Enlace.objects.filter(pk=enlace.pk, usado__isnull=True).update(usado=timezone.now()) != 1:
        return _respuesta(request, {"motivo": "usado", "mensaje": "Este enlace ya se usó."}, 400)
    # La solicitud se crea con el plan del enlace. Si ya existía, conserva su plan: entrar desde el enlace del otro plan
    # no la modifica (la página avisa la diferencia y ofrece contactar a GENEOS).
    plan = plan_valido(p, enlace.plan) or p["plan_inicial"]
    try:
        s, _creada = Solicitud.objects.get_or_create(producto=producto, email=enlace.email, defaults={"plan": plan})
    except IntegrityError:
        s = Solicitud.objects.get(producto=producto, email=enlace.email)
    _reintentar_avisos()
    return _iniciar_sesion(request, s, {"ok": True, "estado": _estado(s), "plan": s.plan, "plan_pedido": plan})


@endpoint(["POST"], requiere_sesion=False)
def demo(request, producto, p, _s):
    """Solo en desarrollo: entra sin correo a una solicitud de prueba (separada de las reales)."""
    if not settings.DEBUG:
        return _respuesta(request, {"mensaje": "No disponible."}, 404)
    d = _json(request) or {}
    plan = plan_valido(p, str(d.get("plan") or "")) or p["plan_inicial"]
    email = "demo@ejemplo.com.ar" if plan == p["plan_inicial"] else f"demo.{plan}@ejemplo.com.ar"  # una demostración por plan
    s, _c = Solicitud.objects.get_or_create(producto=producto, email=email, defaults={"plan": plan, "es_demo": True})
    if d.get("reiniciar"):
        arch.eliminar_todos(s)
        s.delete()
        s = Solicitud.objects.create(producto=producto, email=email, plan=plan, es_demo=True)
    return _iniciar_sesion(request, s, {"ok": True})


# ------------------------------------------------------------------------------------------------ sesión y borrador
@endpoint(["GET", "DELETE"])
def sesion(request, producto, p, s):
    if request.method == "DELETE":
        valor = request.COOKIES.get(COOKIE)
        Sesion.objects.filter(token_hash=hash_token(valor)).delete()
        r = _respuesta(request, {"ok": True})
        r.delete_cookie(COOKIE, path="/api/bienvenida/", samesite=conf.cookie_samesite())
        return r
    return _respuesta(request, _datos_sesion(s))


@endpoint(["PUT"])
def borrador(request, producto, p, s):
    if len(request.body) > MAX_BORRADOR:
        return _respuesta(request, {"mensaje": "Los datos son demasiado grandes."}, 413)
    d = _json(request)
    if not isinstance(d, dict) or not isinstance(d.get("datos"), dict):
        return _respuesta(request, {"mensaje": "Datos inválidos."}, 400)
    with transaction.atomic():
        s = Solicitud.objects.select_for_update().get(pk=s.pk)
        if s.estado == "enviada":
            return _respuesta(request, {"estado": "enviada", "mensaje": "La solicitud ya fue enviada."}, 409)
        if not d.get("forzar") and d.get("version") != s.version:
            return _respuesta(request, {"mensaje": "Hay cambios más recientes guardados desde otro dispositivo.",
                                        "version": s.version, "actualizado": _iso(s.actualizada)}, 409)
        try:
            paso = min(max(int(d.get("paso") or 1), 1), 3)
        except (TypeError, ValueError):
            paso = 1
        s.datos, s.paso, s.version = d["datos"], paso, s.version + 1
        s.tocar()
        s.save(update_fields=["datos", "paso", "version", "actualizada"])
    return _respuesta(request, {"version": s.version, "actualizado": _iso(s.actualizada)})


# ------------------------------------------------------------------------------------------------ archivos
@endpoint(["GET", "PUT", "DELETE"])
def archivo(request, producto, p, s, campo):
    if campo not in campos_archivo(p):
        return _respuesta(request, {"mensaje": "Campo no válido."}, 404)
    if request.method == "GET":
        r = arch.ruta(s, campo)
        if campo != "logo" or r is None:
            return _respuesta(request, {"mensaje": "No encontrado."}, 404)
        resp = FileResponse(r.open("rb"), content_type="image/png" if r.suffix == ".png" else "image/jpeg")
        resp["Cache-Control"] = "private, no-store"
        resp["Content-Security-Policy"] = "default-src 'none'"
        resp["Cross-Origin-Resource-Policy"] = "same-site"
        return _cors(resp, request)
    if s.estado == "enviada":
        return _respuesta(request, {"estado": "enviada", "mensaje": "La solicitud ya fue enviada."}, 409)
    registro = None
    if request.method == "PUT":
        # El archivo se recibe fuera de la transacción: una subida lenta no bloquea el guardado del borrador
        try:
            largo = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            largo = 0
        try:
            registro = arch.guardar(s, campo, unquote(request.headers.get("X-Archivo-Nombre", "")), request.read, largo)
        except arch.ArchivoInvalido as e:
            return _respuesta(request, {"mensaje": str(e)}, e.status)
        registro["subido"] = _iso(timezone.now())
    with transaction.atomic():
        s = Solicitud.objects.select_for_update().get(pk=s.pk)
        if s.estado == "enviada":
            return _respuesta(request, {"estado": "enviada", "mensaje": "La solicitud ya fue enviada."}, 409)
        if registro is None:
            arch.eliminar(s, campo)
            s.archivos.pop(campo, None)
        else:
            s.archivos = dict(s.archivos or {}, **{campo: registro})
        s.tocar()
        s.save(update_fields=["archivos", "actualizada"])
    publico = _archivos_publicos(s).get(campo)
    return _respuesta(request, {"archivo": publico, "actualizado": _iso(s.actualizada)})


# ------------------------------------------------------------------------------------------------ envío definitivo
@endpoint(["POST"])
def enviar(request, producto, p, s):
    d = _json(request) or {}
    with transaction.atomic():
        s = Solicitud.objects.select_for_update().get(pk=s.pk)
        if s.estado == "enviada":  # doble clic, recarga o nuevo acceso: no se duplica
            return _respuesta(request, {"estado": "enviada", "ya_enviada": True, "referencia": s.referencia, "enviada": _iso(s.enviada)})
        if d.get("version") != s.version:
            return _respuesta(request, {"mensaje": "Hay cambios más recientes guardados desde otro dispositivo.",
                                        "version": s.version, "actualizado": _iso(s.actualizada)}, 409)
        errores = errores_envio(s.datos, p, s.archivos, s.plan)
        if errores:
            return _respuesta(request, {"mensaje": "Revisá estos datos antes de enviar.", "errores": errores}, 400)
        s.estado, s.enviada = "enviada", timezone.now()
        s.referencia = f"{'DEMO' if s.es_demo else p['prefijo']}-{s.pk:06d}"
        s.save(update_fields=["estado", "enviada", "referencia"])
    correos.notificar(s)  # si falla, la solicitud ya quedó guardada y el aviso se reintenta
    return _respuesta(request, {"estado": "enviada", "referencia": s.referencia, "enviada": _iso(s.enviada)})
