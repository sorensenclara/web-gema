"""Descarga de los archivos de una solicitud para el equipo de GENEOS, sin panel de administración.

El correo interno trae un enlace temporal (BIENVENIDA_DESCARGA_DIAS). El token va después de «#» (no llega a los registros
del servidor) y el ZIP se entrega recién al tocar «Descargar», con un POST (los antivirus de correo no lo disparan).
Si el enlace venció, cualquier correo autorizado de GENEOS (BIENVENIDA_DESTINATARIOS) puede pedir uno nuevo: llega a ese correo.
"""
from datetime import timedelta

from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from . import archivos as arch
from . import configuracion as conf
from . import correos
from .models import Enlace, Solicitud, hash_token
from .productos import producto as get_producto


def _ctx(ref, **extra):
    return dict({"ref": ref, "whatsapp": conf.whatsapp()}, **extra)


@require_GET
def pagina(request):
    return render(request, "bienvenida/descarga.html", _ctx(request.GET.get("ref", "")[:20]))


@require_POST
def zip_archivos(request):
    ref = request.POST.get("ref", "")[:20]
    token = request.POST.get("token", "")[:100]
    e = Enlace.objects.select_related("solicitud").filter(proposito="descarga", token_hash=hash_token(token)).first() if token else None
    if e is None or e.solicitud is None or e.solicitud.referencia != ref:
        return render(request, "bienvenida/descarga.html", _ctx(ref, error="El enlace de descarga no es válido."), status=400)
    if e.expira <= timezone.now():
        return render(request, "bienvenida/descarga.html", _ctx(ref, error="El enlace de descarga venció.", vencido=True), status=410)
    s = e.solicitud
    if s.archivos_eliminados or not s.archivos:
        return render(request, "bienvenida/descarga.html", _ctx(ref, error="Esta solicitud no tiene archivos disponibles."), status=404)
    contenido = arch.armar_zip(s, get_producto(s.producto), correos.resumen_texto(s))
    e.usado = timezone.now()
    e.save(update_fields=["usado"])
    r = HttpResponse(contenido, content_type="application/zip")
    r["Content-Disposition"] = f'attachment; filename="{arch.nombre_zip(s)}"'
    r["Cache-Control"] = "private, no-store"
    return r


@require_POST
def renovar(request):
    ref = request.POST.get("ref", "")[:20]
    email = request.POST.get("email", "").strip().lower()[:254]
    aviso = "Si el correo está autorizado por GENEOS, te enviamos un enlace nuevo. Revisá tu bandeja de entrada."
    if email in conf.destinatarios_internos():
        recientes = Enlace.objects.filter(proposito="descarga", email=email, creado__gte=timezone.now() - timedelta(hours=1)).count()
        s = Solicitud.objects.filter(referencia=ref, estado="enviada").first()
        if s and recientes < 5:
            try:
                correos.enviar_renovacion_descarga(s, email)
            except Exception:  # noqa: BLE001
                return render(request, "bienvenida/descarga.html", _ctx(ref, error="No pudimos enviar el correo. Probá de nuevo en unos minutos."), status=503)
    return render(request, "bienvenida/descarga.html", _ctx(ref, aviso=aviso))
