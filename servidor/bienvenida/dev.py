"""Herramientas solo para desarrollo (DEBUG=1). En el servidor estas direcciones responden 404.

- /                         la web de GEMA completa, tal como está en la carpeta (landing, /bienvenida/, etc.)
- /bienvenida/demo/         demostración: entra sin correo a una solicitud de prueba (los archivos están en servidor/dev/demo/)
- /dev/bienvenida/preview/  índice con todas las pantallas y correos con datos ficticios
- /dev/correos/             buzón con los correos generados (acceso, aviso a GENEOS, confirmación, descargas)
"""
import json
import mimetypes
from email import policy
from email.parser import BytesParser
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse
from django.utils.html import escape

from . import configuracion as conf
from .correo_dev import carpeta

SITIO = Path(settings.SITIO_DIR)
PLANES = ("basico", "plus")
DEMO = Path(settings.BASE_DIR) / "dev" / "demo"


def _solo_dev():
    if not settings.DEBUG:
        raise Http404()


def _dentro(base, ruta):
    f = (base / ruta).resolve()
    if base.resolve() not in f.parents and f != base.resolve():
        raise Http404()
    return f


def entorno_js(api, whatsapp, demo):
    datos = {"api": api, "whatsapp": whatsapp, "demo": demo}
    return ("// Entorno de la página de bienvenida.\n"
            f"window.BIENVENIDA_ENTORNO = {json.dumps(datos, ensure_ascii=False)};\n")


def _archivo(f):
    r = FileResponse(f.open("rb"), content_type=mimetypes.guess_type(f.name)[0] or "application/octet-stream")
    r["Cache-Control"] = "no-store"
    return r


def plan_dev(request, plan):
    """/dev/bienvenida/basico/ y /dev/bienvenida/plus/: atajos a la página de cada plan."""
    _solo_dev()
    if plan not in PLANES:
        raise Http404()
    from django.shortcuts import redirect
    return redirect(f"/bienvenida/{plan}/")


def sitio(request, ruta=""):
    """Sirve la web de GEMA desde la carpeta, como la verá el cliente. Nunca la carpeta servidor/ ni archivos ocultos."""
    _solo_dev()
    partes = [p for p in ruta.split("/") if p]
    if (partes and partes[0] == "servidor") or any(p.startswith(".") for p in partes):
        raise Http404()
    if ruta == "bienvenida/assets/entorno.js":
        js = entorno_js("/api/bienvenida/gema/", conf.whatsapp(), True)
        return HttpResponse(js, content_type="text/javascript; charset=utf-8")
    if partes[:2] == ["bienvenida", "demo"]:
        f = _dentro(DEMO, "/".join(partes[2:]))
    elif len(partes) == 2 and partes[0] == "bienvenida" and partes[1] in PLANES:
        # Enlaces fijos por plan: la misma página (en el servidor, la misma regla en nginx)
        f = SITIO / "bienvenida" / "index.html"
    else:
        f = _dentro(SITIO, ruta)
    if f.is_dir():
        f = f / "index.html"
    if not f.is_file():
        no = SITIO / "404.html"
        if no.is_file():
            return HttpResponse(no.read_bytes(), status=404, content_type="text/html; charset=utf-8")
        raise Http404()
    return _archivo(f)


def _leer(f):
    return BytesParser(policy=policy.default).parsebytes(f.read_bytes())


def buzon(request):
    _solo_dev()
    filas = []
    for f in sorted(carpeta().glob("*.eml"), reverse=True)[:200]:
        m = _leer(f)
        filas.append(f'<tr><td>{escape(m["Date"] or "")}</td><td>{escape(m["To"] or "")}</td>'
                     f'<td><a href="{f.stem}/">{escape(m["Subject"] or "(sin asunto)")}</a></td></tr>')
    cuerpo = "".join(filas) or '<tr><td colspan="3">Todavía no hay correos. Pedí un enlace desde /bienvenida/.</td></tr>'
    return HttpResponse(f"""<!doctype html><meta charset="utf-8"><title>Buzón de desarrollo</title>
<style>body{{font:15px system-ui;margin:24px;color:#1d2230}}table{{border-collapse:collapse;width:100%}}td,th{{padding:8px 10px;border-bottom:1px solid #e5e7eb;text-align:left}}
a{{color:#1455a0}}.n{{color:#545b6b}}</style>
<h1>Buzón de desarrollo</h1><p class="n">Correos generados en esta computadora. No se envían a nadie. Los más nuevos, arriba.
· <a href="/bienvenida/">Página de bienvenida</a> · <a href="/bienvenida/demo/">Demostración</a></p>
<table><tr><th>Fecha</th><th>Para</th><th>Asunto</th></tr>{cuerpo}</table>""")


def correo(request, nombre, parte=""):
    _solo_dev()
    f = _dentro(carpeta(), nombre + ".eml")
    if not f.is_file():
        raise Http404()
    m = _leer(f)
    if parte == "html":
        html = m.get_body(("html",))
        contenido = html.get_content() if html else "<p>(sin versión HTML)</p>"
        return HttpResponse(contenido.replace("<head>", '<head><base target="_top">', 1), content_type="text/html; charset=utf-8")
    texto = m.get_body(("plain",))
    return HttpResponse(f"""<!doctype html><meta charset="utf-8"><title>{escape(m["Subject"] or "")}</title>
<style>body{{font:15px system-ui;margin:0;color:#1d2230;background:#f3f4f6}}header{{background:#fff;padding:14px 24px;border-bottom:1px solid #e5e7eb}}
main{{display:grid;grid-template-columns:minmax(0,1fr) 420px;gap:20px;padding:20px 24px}}iframe{{width:100%;height:80vh;border:1px solid #e5e7eb;background:#fff;border-radius:8px}}
pre{{white-space:pre-wrap;background:#fff;border:1px solid #e5e7eb;border-radius:8px;padding:14px;margin:0;font-size:13px;max-height:80vh;overflow:auto}}
@media(max-width:900px){{main{{grid-template-columns:1fr}}}}a{{color:#1455a0}}</style>
<header><a href="../">← Buzón</a><h2 style="margin:8px 0 4px">{escape(m["Subject"] or "")}</h2>
<div>De: {escape(m["From"] or "")} · Para: {escape(m["To"] or "")}{" · Responder a: " + escape(m["Reply-To"]) if m["Reply-To"] else ""}</div></header>
<main><iframe src="html/" title="Versión HTML"></iframe><div><h3 style="margin-top:0">Versión en texto</h3><pre>{escape(texto.get_content() if texto else "")}</pre></div></main>""")


# ------------------------------------------------------------------------------------------------ Vista previa (datos ficticios)
ESCENARIOS = [
    ("Pantallas de acceso", [
        ("bienvenida", "Bienvenida inicial"), ("correo-ingreso", "Ingreso de correo electrónico"), ("revisa-correo", "«¡Revisá tu correo!»"),
        ("acceso", "Acceso mediante el enlace (magic link)"), ("enlace-vencido", "Enlace vencido"), ("enlace-usado", "Enlace utilizado"),
        ("sesion-vencida", "Sesión vencida"), ("recuperacion", "Recuperación de progreso")]),
    ("Formulario", [
        ("paso1", "Paso 1 · Datos de tu empresa"), ("paso1-arca-no", "Paso 1 · Sin punto de venta (Plus)"), ("paso2-cero", "Paso 2 · Empezar desde cero"), ("paso2-importar", "Paso 2 · Importar mis datos"),
        ("paso2-usuarios", "Paso 2 · Usuarios adicionales"), ("paso2-precios", "Paso 2 · Listas de precios y almacenes (Plus)"), ("paso3-completo", "Paso 3 · Confirmación con todos los datos"),
        ("paso3-sin-archivos", "Paso 3 · Confirmación sin importación de archivos"), ("salida", "Guardar y salir"),
        ("exito", "Confirmación final"), ("enviada", "Solicitud previamente enviada"),
        ("otro-plan", "Solicitud de un plan entrando desde el enlace del otro")]),
]
# Escenarios que solo existen en el Plan Plus
SOLO_PLUS = {"paso1-arca-no", "paso2-precios"}
CORREOS = [("acceso", "Correo de acceso (magic link)"), ("cliente", "Confirmación al cliente"),
           ("interno", "Relevamiento completo para GENEOS"), ("interno-sin-archivos", "Relevamiento sin archivos (empezar desde cero)"),
           ("descarga", "Renovación del enlace de descarga")]
DESCARGAS = [("normal", "Descarga del ZIP"), ("vencido", "Enlace de descarga vencido"), ("renovado", "Renovación pedida")]


def solicitud_ficticia(con_archivos=True, plan="basico"):
    """Solicitud de ejemplo en memoria (no se guarda en la base)."""
    from django.utils import timezone

    from .models import Solicitud
    usuarios = [
        {"id": "u1", "tipo": "interno", "usuario": "laura.gomez", "nombre": "Laura", "apellido": "Gómez", "email": "laura@matafuegostandil.com.ar", "rol": "Operador", "admin": "no"},
        {"id": "u2", "tipo": "externo", "usuario": "pedro.ruiz", "nombre": "Pedro", "apellido": "Ruiz", "email": "pedro@transporteruiz.com.ar",
         "rol": "Cliente final", "admin": "no", "cliente": "C001"},
    ]
    datos = {
        "empresa": {"nombre": "Matafuegos Tandil SRL", "habilitacion": "REC-1234"},
        "numeracion": {"veh": {"prefijo": "V", "inicio": "000001", "fin": "005000", "actual": "000125"},
                       "dom": {"prefijo": "D", "inicio": "000001", "fin": "003000", "actual": "000087"}},
        "admin": {"usuario": "admin.tandil", "email": "admin@matafuegostandil.com.ar"},
        "inicio": {"modo": "importar" if con_archivos else "cero"},
        "importar": {"clientes": con_archivos, "matafuegos": con_archivos, "rubros": False, "productos": con_archivos},
        "usuarios": {"quiere": "si" if con_archivos else "no", "lista": usuarios if con_archivos else []},
        "observaciones": "Trabajamos de lunes a sábado de 8 a 17 h." if con_archivos else "",
    }
    archivos = {"logo": {"nombre": "logo-empresa.png", "tamano": 48213, "guardado": "logo.png"},
                "importacion_clientes": {"nombre": "clientes.xlsx", "tamano": 182400, "guardado": "importacion_clientes.xlsx"},
                "importacion_productos": {"nombre": "productos.xlsx", "tamano": 96300, "guardado": "importacion_productos.xlsx"}} if con_archivos else {}
    if plan == "plus":
        datos["empresa"].update({"cuit": "30-71563438-0", "iva": "Responsable Inscripto", "iibb": "901-123456-7",
                                 "domicilio_fiscal": "Av. Colón 1234, Tandil, Buenos Aires", "inicio_actividades": "2015-03-01"})
        datos["arca"] = {"pv": "si", "puntos": [{"numero": "2", "nombre": "Taller", "factura_ot": "si"},
                                                {"numero": "3", "nombre": "Mostrador", "factura_ot": "no"}]} if con_archivos else {"pv": "no", "puntos": []}
        datos["importar"].update({"saldos": con_archivos, "almacenes": False, "proveedores": con_archivos})
        datos["listas"] = {"quiere": "si", "lista": [{"nombre": "Mayorista", "tipo": "descuento", "porcentaje": "12,5"},
                                                      {"nombre": "Consorcios", "tipo": "recargo", "porcentaje": "8"}]} if con_archivos else {"quiere": "no", "lista": []}
        datos["almacenes"] = {"lista": [{"nombre": "Depósito central", "ubicacion": "Av. Colón 1234", "principal": "si"},
                                        {"nombre": "Camioneta de servicio", "ubicacion": "", "principal": "no"}] if con_archivos else []}
        if con_archivos:
            archivos.update({"importacion_saldos": {"nombre": "saldos.xlsx", "tamano": 22100, "guardado": "importacion_saldos.xlsx"},
                             "importacion_proveedores": {"nombre": "proveedores.xlsx", "tamano": 31800, "guardado": "importacion_proveedores.xlsx"}})
    return Solicitud(producto="gema", email="taller@matafuegostandil.com.ar", plan=plan, estado="enviada", datos=datos, paso=3,
                     archivos=archivos, referencia="GEMA-000123", enviada=timezone.now())


def preview(request):
    _solo_dev()
    bloques = ""

    def enlaces(k, base):
        return " · ".join(f'<a href="{base.format(plan=pl)}">{nombre}</a>' for pl, nombre in (("basico", "Básico"), ("plus", "Plus"))
                          if not (k in SOLO_PLUS and pl == "basico"))
    for titulo, items in ESCENARIOS:
        bloques += f"<h2>{titulo}</h2><ul>" + "".join(
            f'<li>{escape(t)}: {enlaces(k, "/bienvenida/{plan}/#vista=" + k)}</li>' for k, t in items) + "</ul>"
    bloques += "<h2>Correos electrónicos</h2><ul>" + "".join(
        f'<li>{escape(t)}: ' + " · ".join(f'<a href="correo/{k}/?plan={pl}">{n}</a> (<a href="correo/{k}/?plan={pl}&amp;formato=texto" class="n">texto</a>)'
                                          for pl, n in (("basico", "Básico"), ("plus", "Plus"))) + "</li>" for k, t in CORREOS) + "</ul>"
    bloques += "<h2>Descarga de archivos (equipo GENEOS)</h2><ul>" + "".join(
        f'<li><a href="descarga/{k}/">{escape(t)}</a></li>' for k, t in DESCARGAS) + \
        '<li><a href="zip/">Archivo ZIP de ejemplo</a> <span class="n">(resumen y logo ficticios; las planillas reales se incluyen con sus nombres)</span></li></ul>'
    return HttpResponse(f"""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Vista previa · Bienvenida GEMA</title>
<style>body{{font:16px/1.6 system-ui;margin:0;color:#1d2230;background:#f3f4f6}}main{{max-width:760px;margin:0 auto;padding:28px 20px}}
section{{background:#fff;border-radius:14px;padding:6px 22px 14px;margin-bottom:14px}}h1{{color:#0f2f5c;margin:0 0 4px}}h2{{color:#0f2f5c;font-size:1.05rem;margin:16px 0 6px}}
ul{{margin:0;padding-left:20px}}a{{color:#1455a0}}.n{{color:#545b6b;font-size:.9rem}}</style>
<main><h1>Vista previa · Bienvenida GEMA</h1>
<p class="n">Solo en desarrollo. Datos ficticios: nada se guarda ni se envía. Para ver la versión celular, usá el modo responsive del navegador
(Cmd + Opción + M en Firefox, o el ícono de dispositivo en las herramientas de desarrollo de Chrome y Safari).</p>
<section>{bloques}</section>
<section><h2>Circuito real en la computadora</h2><ul>
<li>Página de bienvenida: <a href="/bienvenida/basico/">Plan Básico</a> · <a href="/bienvenida/plus/">Plan Plus</a> (pedís un enlace y lo abrís desde el buzón)</li>
<li><a href="/dev/correos/">Buzón de desarrollo</a></li>
<li>Demostración sin correo: <a href="/bienvenida/basico/#demo">Plan Básico</a> · <a href="/bienvenida/plus/#demo">Plan Plus</a></li></ul></section></main>""")


def preview_correo(request, tipo):
    _solo_dev()
    from django.template.loader import render_to_string

    from . import correos
    s = solicitud_ficticia(con_archivos=tipo != "interno-sin-archivos", plan="plus" if request.GET.get("plan") == "plus" else "basico")
    base = correos._base_ctx("gema")
    url_zip = "/dev/bienvenida/preview/descarga/normal/"
    if tipo == "acceso":
        plantilla, ctx = "acceso", dict(base, url=correos.url_acceso("TOKEN-DE-EJEMPLO"), minutos=conf.ENLACE_MINUTOS())
    elif tipo == "cliente":
        plantilla, ctx = "cliente", dict(base, empresa=s.empresa, referencia=s.referencia)
    elif tipo in ("interno", "interno-sin-archivos"):
        plantilla, ctx = "interno", dict(base, **correos.resumen(s), url_zip=url_zip if s.archivos else "", dias_descarga=conf.DESCARGA_DIAS())
    elif tipo == "descarga":
        plantilla, ctx = "descarga", dict(base, referencia=s.referencia, empresa=s.empresa, url=url_zip, dias=conf.DESCARGA_DIAS())
    else:
        raise Http404()
    if request.GET.get("formato") == "texto":
        return HttpResponse(render_to_string(f"bienvenida/correo/{plantilla}.txt", ctx), content_type="text/plain; charset=utf-8")
    return HttpResponse(render_to_string(f"bienvenida/correo/{plantilla}.html", ctx))


def preview_descarga(request, estado):
    _solo_dev()
    from django.shortcuts import render
    ctx = {"ref": "GEMA-000123", "whatsapp": conf.whatsapp(), "preview_zip": "/dev/bienvenida/preview/zip/"}
    if estado == "vencido":
        ctx.update(error="El enlace de descarga venció.", vencido=True)
    elif estado == "renovado":
        ctx.update(aviso="Si el correo está autorizado por GENEOS, te enviamos un enlace nuevo. Revisá tu bandeja de entrada.")
    elif estado != "normal":
        raise Http404()
    return render(request, "bienvenida/descarga.html", ctx)


def preview_zip(request):
    _solo_dev()
    import io
    import zipfile

    from . import correos
    s = solicitud_ficticia()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{s.referencia} - Resumen.txt", correos.resumen_texto(s))
        z.write(SITIO / "bienvenida" / "assets" / "correo" / "gema-logo.png", f"01 - {s.referencia} - Logo.png")
    r = HttpResponse(buf.getvalue(), content_type="application/zip")
    r["Content-Disposition"] = f'attachment; filename="{s.referencia}-Matafuegos-Tandil-SRL-EJEMPLO.zip"'
    return r
