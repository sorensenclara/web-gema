"""Correos del circuito: enlace de acceso, aviso a GENEOS con toda la información, confirmación al cliente y
enlace de descarga de archivos. Cada uno en HTML (identidad de GEMA) y en texto plano.

Si un correo falla, la solicitud ya quedó guardada en la base: el aviso se reintenta solo (ver reintentar_pendientes)."""
import logging
from datetime import timedelta
from urllib.parse import quote

from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone

from . import configuracion as conf
from .models import Enlace, Solicitud, nuevo_token
from .productos import importaciones
from .productos import producto as get_producto

log = logging.getLogger("bienvenida")
MAX_INTENTOS = 12


def _wa(texto=""):
    return f"https://wa.me/{conf.whatsapp()}" + (f"?text={quote(texto)}" if texto else "")


def _base_ctx(producto_clave):
    p = get_producto(producto_clave)
    sitio = conf.url_sitio()
    return {
        "producto": p, "nombre_producto": p["nombre"],
        "logo_url": f"{sitio}/bienvenida/assets/correo/{producto_clave}-logo.png",
        "geneos_logo_url": f"{sitio}/bienvenida/assets/correo/geneos-logo-blanco.png",
        "whatsapp_url": _wa(f"Hola, necesito ayuda con la configuración inicial de {p['nombre']}."),
        "whatsapp_footer": _wa(), "contacto": conf.contacto(),
        "anio": timezone.localdate().year,
    }


def _enviar(asunto, plantilla, ctx, para, responder_a=None):
    texto = render_to_string(f"bienvenida/correo/{plantilla}.txt", ctx)
    html = render_to_string(f"bienvenida/correo/{plantilla}.html", ctx)
    m = EmailMultiAlternatives(asunto, texto, conf.remitente(), para, reply_to=responder_a or conf.responder_a() or None,
                               connection=conf.conexion_correo())
    m.attach_alternative(html, "text/html")
    m.send(fail_silently=False)


# ------------------------------------------------------------------------------------------------ Acceso del cliente
def url_acceso(token):
    # El token va después de «#»: el navegador no lo envía a ningún servidor (no queda en registros) y la página
    # lo canjea recién cuando la persona toca el botón (los antivirus de correo que abren enlaces no lo consumen).
    return f"{conf.url_sitio()}/bienvenida/acceso/#{token}"


def enviar_acceso(email, token, producto_clave, demo=False):
    p = get_producto(producto_clave)
    ctx = dict(_base_ctx(producto_clave), url=url_acceso(token), minutos=conf.ENLACE_MINUTOS())
    _enviar(f"{p['nombre']} | Tu enlace de acceso para configurar tu taller", "acceso", ctx, [email])


# ------------------------------------------------------------------------------------------------ Resumen de la solicitud
def _fecha(dt):
    return timezone.localtime(dt).strftime("%d/%m/%Y · %H:%M") + " h" if dt else ""


def resumen(s):
    """Datos ordenados como en el paso 3 de la página, listos para los correos y el ZIP."""
    p = get_producto(s.producto)
    d = s.datos or {}
    emp, adm, num = d.get("empresa") or {}, d.get("admin") or {}, d.get("numeracion") or {}
    importar = d.get("importar") or {}
    modo = (d.get("inicio") or {}).get("modo")
    archivos = s.archivos or {}
    logo = archivos.get("logo")
    filas_num = []
    for clave, nombre in p["numeracion"]:
        n = num.get(clave) or {}
        filas_num.append({"tipo": nombre, "prefijo": n.get("prefijo") or "—", "inicio": n.get("inicio", ""), "fin": n.get("fin", ""), "actual": n.get("actual", "")})
    plus = s.plan == "plus"
    imps = importaciones(p, s.plan)
    carga = []
    for clave, titulo, _z, grupo in imps:
        a = archivos.get(f"importacion_{clave}")
        if a:
            estado = "Archivo recibido"
        elif modo == "importar" and importar.get(clave):
            estado = "Seleccionado, sin archivo"
        else:
            estado = "Sin archivo"
        carga.append({"titulo": titulo, "estado": estado, "recibido": bool(a), "grupo": grupo if plus else ""})
    us = d.get("usuarios") or {}
    lista = [u for u in (us.get("lista") or []) if isinstance(u, dict)] if us.get("quiere") == "si" else []
    campo_pu = (p.get("planilla_usuarios") or ("", ""))[0]
    planilla_usuarios = archivos.get(campo_pu) if campo_pu else None
    usuarios = []
    for u in lista:
        externo = u.get("tipo") == "externo"
        usuarios.append({
            "nombre": f"{u.get('nombre', '')} {u.get('apellido', '')}".strip(), "usuario": u.get("usuario", ""), "email": u.get("email", ""),
            "tipo": "Externo" if externo else "Interno", "rol": u.get("rol") or (p["rol_externo"] if externo else ""),
            "admin": "Sí" if (not externo and (u.get("admin") == "si" or u.get("rol") == p.get("rol_admin"))) else "No",
            "cliente": ("Alta pendiente (no se importaron clientes)" if u.get("clientePendiente") else u.get("cliente", "")) if externo else "—",
        })
    lista_archivos = []
    if logo:
        lista_archivos.append(logo["nombre"])
    for clave, _t, _z, _g in imps:
        a = archivos.get(f"importacion_{clave}")
        if a:
            lista_archivos.append(a["nombre"])
    if planilla_usuarios:
        lista_archivos.append(planilla_usuarios["nombre"])
    modalidad = "Importar mis datos" if modo == "importar" else "Empezar desde cero"
    partes = []
    if usuarios:
        partes.append(f"{len(usuarios)} usuario{'s' if len(usuarios) != 1 else ''} cargado{'s' if len(usuarios) != 1 else ''} en el formulario")
    if planilla_usuarios:
        partes.append("planilla de usuarios adjunta")
    usuarios_resumen = (" + ".join(partes)).capitalize() if partes else "Solo administrador principal"
    plus_ctx = _resumen_plus(d, archivos, importar, modo) if plus else {}
    return {
        **plus_ctx, "es_plus": plus, "plan_titulo": f"{p['nombre']} {p['planes'].get(s.plan, s.plan)}".upper(),
        # Filas listas para las tablas del correo interno
        "filas_empresa": [("Razón social", emp.get("nombre", "")), ("Número de recargador", emp.get("habilitacion", "")),
                          ("Correo de contacto", s.email), ("Logo", "Archivo adjunto disponible" if logo else "Sin logo")],
        "filas_admin": [("Nombre de usuario", adm.get("usuario", "")), ("Correo electrónico", adm.get("email", ""))],
        "filas_carga": [("Modalidad", modalidad)] + [(f"{c['grupo']} › {c['titulo']}" if c["grupo"] else c["titulo"], c["estado"]) for c in carga]
        + [("Usuarios adicionales", usuarios_resumen)],
        "encabezados_num": ["Tipo", "Prefijo", "Inicio", "Fin", "Actual"],
        "s": s, "referencia": s.referencia, "fecha_envio": _fecha(s.enviada), "plan": p["planes"].get(s.plan, s.plan),
        "empresa": emp.get("nombre", ""), "habilitacion": emp.get("habilitacion", ""), "email_contacto": s.email,
        "logo": "Archivo adjunto disponible" if logo else "Sin logo", "numeracion": filas_num,
        "admin_usuario": adm.get("usuario", ""), "admin_email": adm.get("email", ""),
        "modalidad": "Importar mis datos" if modo == "importar" else "Empezar desde cero", "carga": carga,
        "usuarios": usuarios, "usuarios_resumen": usuarios_resumen, "planilla_usuarios": bool(planilla_usuarios),
        "archivos": lista_archivos, "observaciones": (d.get("observaciones") or "").strip(),
        "archivos_eliminados": bool(s.archivos_eliminados),
    }


def _fecha_iso(v):
    try:
        a, m, d = str(v or "").split("-")
        return f"{d}/{m}/{a}"
    except ValueError:
        return v or ""


def _si_no(v):
    return {"si": "Sí", "no": "No"}.get(v, "—")


def _resumen_plus(d, archivos, importar, modo):
    """Secciones del Plan Plus: información fiscal, facturación electrónica (ARCA), listas de precios y almacenes."""
    emp = d.get("empresa") or {}
    arca = d.get("arca") or {}
    puntos = [{"numero": x.get("numero", ""), "nombre": x.get("nombre", ""), "factura_ot": _si_no(x.get("factura_ot"))}
              for x in (arca.get("puntos") or []) if isinstance(x, dict)] if arca.get("pv") == "si" else []
    # Gestiones con ARCA que quedan pendientes después del envío (la facturación no está habilitada hasta completarlas)
    pendientes_arca = []
    if arca.get("pv") == "no":
        pendientes_arca.append("Crear el punto de venta de factura electrónica por web service: el cliente pidió ayuda para configurarlo.")
    pendientes_arca += [
        "Certificado digital: GENEOS genera el pedido (.csr) con el CUIT y la razón social y se lo envía al cliente.",
        "El cliente lo da de alta en ARCA (Administración de Certificados Digitales) y devuelve el certificado (.crt).",
        "El cliente autoriza el servicio «Facturación electrónica» para ese certificado (Administrador de Relaciones de Clave Fiscal).",
    ]
    listas = d.get("listas") or {}
    filas_listas = [{"nombre": x.get("nombre", ""), "tipo": {"recargo": "Recargo", "descuento": "Descuento"}.get(x.get("tipo"), "—"),
                     "porcentaje": str(x.get("porcentaje", "")).replace(".", ",")}
                    for x in (listas.get("lista") or []) if isinstance(x, dict)] if listas.get("quiere") == "si" else []
    planilla_almacenes = bool(modo == "importar" and (importar.get("almacenes") or archivos.get("importacion_almacenes")))
    almacenes = [{"nombre": x.get("nombre", ""), "ubicacion": x.get("ubicacion") or "—", "principal": _si_no(x.get("principal"))}
                 for x in ((d.get("almacenes") or {}).get("lista") or []) if isinstance(x, dict)]
    return {
        "filas_fiscal": [("CUIT", emp.get("cuit", "")), ("Condición frente al IVA", emp.get("iva", "")),
                         ("Ingresos Brutos", emp.get("iibb", "")), ("Domicilio fiscal", emp.get("domicilio_fiscal", "")),
                         ("Inicio de actividades", _fecha_iso(emp.get("inicio_actividades")))],
        "arca_pv": {"si": "Sí, ya tiene punto de venta", "no": "No, necesita ayuda para configurarlo"}.get(arca.get("pv"), "—"),
        "puntos_venta": puntos, "pendientes_arca": pendientes_arca,
        "listas_resumen": ("Sí" if filas_listas else "No, solo la lista general") if listas.get("quiere") in ("si", "no") else "No informado",
        "listas": filas_listas,
        "almacenes": almacenes,
        "almacenes_resumen": (f"{len(almacenes)} cargado{'s' if len(almacenes) != 1 else ''} en el formulario" if almacenes else "Ninguno cargado en el formulario")
        + (" + planilla Almacenes y stock" if planilla_almacenes else ""),
    }


def resumen_texto(s):
    return render_to_string("bienvenida/correo/resumen.txt", resumen(s))


# ------------------------------------------------------------------------------------------------ Aviso a GENEOS y confirmación
def url_descarga(s, token):
    return f"{conf.url_admin()}/bienvenida/descargas/?ref={quote(s.referencia)}#{token}"


def crear_enlace_descarga(s, email="geneos"):
    token, h = nuevo_token()
    Enlace.objects.create(proposito="descarga", producto=s.producto, email=email if "@" in email else "interno@geneos",
                          token_hash=h, solicitud=s, expira=timezone.now() + timedelta(days=conf.DESCARGA_DIAS()))
    return token


def enviar_interno(s):
    para = conf.destinatarios_internos()
    if not para:
        raise RuntimeError("No hay destinatarios internos configurados (BIENVENIDA_DESTINATARIOS).")
    p = get_producto(s.producto)
    token = crear_enlace_descarga(s)
    ctx = dict(_base_ctx(s.producto), **resumen(s), url_zip=url_descarga(s, token) if s.archivos else "", dias_descarga=conf.DESCARGA_DIAS())
    demo = "[DEMO] " if s.es_demo else ""
    _enviar(f"{demo}[{ctx['plan_titulo']}] Nueva solicitud de alta — {s.empresa or s.email}", "interno", ctx, para, responder_a=[s.email])


def enviar_cliente(s):
    p = get_producto(s.producto)
    ctx = dict(_base_ctx(s.producto), empresa=s.empresa, referencia=s.referencia,
               whatsapp_url=_wa(f"Hola, envié la configuración inicial de {p['nombre']} (referencia {s.referencia})."))
    _enviar(f"{p['nombre']} | Recibimos tu información", "cliente", ctx, [s.email])


def notificar(s):
    """Envía lo que falte (aviso interno y confirmación al cliente). Nunca lanza: registra el error y se reintenta después."""
    errores = []
    if not s.notif_interna:
        try:
            enviar_interno(s)
            s.notif_interna = timezone.now()
        except Exception as e:  # noqa: BLE001
            errores.append(f"aviso interno: {e}")
    if not s.notif_cliente:
        try:
            enviar_cliente(s)
            s.notif_cliente = timezone.now()
        except Exception as e:  # noqa: BLE001
            errores.append(f"confirmación al cliente: {e}")
    s.notif_intentos += 1
    s.notif_ultimo_intento = timezone.now()
    s.notif_error = "; ".join(errores)[:2000]
    s.save(update_fields=["notif_interna", "notif_cliente", "notif_intentos", "notif_ultimo_intento", "notif_error"])
    if errores:
        log.warning("Bienvenida %s: no se pudieron enviar %s", s.referencia, s.notif_error)
    return not errores


def pendientes():
    from django.db.models import Q
    return Solicitud.objects.filter(estado="enviada", notif_intentos__lt=MAX_INTENTOS).filter(Q(notif_interna__isnull=True) | Q(notif_cliente__isnull=True))


def reintentar_pendientes(limite=10, espera_minutos=10):
    """Reintenta los avisos que fallaron. Espera creciente entre intentos (10, 20, 40… minutos, máximo 6 h)."""
    ahora = timezone.now()
    hechos = 0
    for s in pendientes().order_by("enviada")[:50]:
        espera = min(espera_minutos * 2 ** max(s.notif_intentos - 1, 0), 360)
        if s.notif_ultimo_intento and ahora - s.notif_ultimo_intento < timedelta(minutes=espera):
            continue
        notificar(s)
        hechos += 1
        if hechos >= limite:
            break
    return hechos


def enviar_renovacion_descarga(s, email):
    token = crear_enlace_descarga(s, email)
    ctx = dict(_base_ctx(s.producto), referencia=s.referencia, empresa=s.empresa, url=url_descarga(s, token), dias=conf.DESCARGA_DIAS())
    _enviar(f"[{get_producto(s.producto)['nombre']}] Enlace de descarga — {s.referencia}", "descarga", ctx, [email])
