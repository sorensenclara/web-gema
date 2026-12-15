"""Validación en el servidor de lo que el cliente envía. Mismas reglas que la página (app.js): la página ayuda a completar,
el servidor decide. Devuelve una lista de errores legibles (vacía si está todo bien)."""
import re

from django.core.validators import validate_email

RE_USUARIO = re.compile(r"^[a-z0-9][a-z0-9._-]{2,39}$")
RE_DIGITOS = re.compile(r"^\d{1,20}$")
RE_PREFIJO = re.compile(r"^[A-Za-z0-9-]{1,10}$")


def _txt(v, n=300):
    return str(v or "").strip()[:n]


def _email_ok(v):
    try:
        validate_email(v)
        return True
    except Exception:
        return False


RE_PV = re.compile(r"^\d{1,5}$")
RE_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
RE_PORCENTAJE = re.compile(r"^\d{1,4}([.,]\d{1,2})?$")


def cuit_valido(v):
    """CUIT/CUIL: 11 dígitos con dígito verificador correcto (se aceptan guiones o espacios)."""
    n = re.sub(r"[\s-]", "", str(v or ""))
    if not re.fullmatch(r"\d{11}", n):
        return False
    suma = sum(int(a) * b for a, b in zip(n[:10], (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)))
    dv = 11 - suma % 11
    dv = 0 if dv == 11 else dv
    return dv != 10 and dv == int(n[10])


def _filas(v, maximo=50):
    return [f if isinstance(f, dict) else {} for f in (v if isinstance(v, list) else [])][:maximo]


def errores_plus(d, producto, archivos):
    """Datos propios del Plan Plus: información fiscal, facturación electrónica (ARCA), listas de precios y almacenes."""
    from datetime import date
    e = []
    emp = d.get("empresa") or {}
    if not cuit_valido(emp.get("cuit")):
        e.append("El CUIT de la empresa no es válido (11 dígitos).")
    if _txt(emp.get("iva")) not in producto["condiciones_iva"]:
        e.append("Falta la condición frente al IVA.")
    if not _txt(emp.get("iibb")):
        e.append("Falta el número de Ingresos Brutos.")
    if not _txt(emp.get("domicilio_fiscal")):
        e.append("Falta el domicilio fiscal.")
    f = _txt(emp.get("inicio_actividades"), 10)
    try:
        if not RE_FECHA.match(f) or date.fromisoformat(f) > date.today():
            raise ValueError
    except ValueError:
        e.append("La fecha de inicio de actividades no es válida.")
    arca = d.get("arca") or {}
    if arca.get("pv") not in ("si", "no"):
        e.append("Falta indicar si ya tenés un punto de venta para facturación electrónica.")
    elif arca.get("pv") == "si":
        puntos, vistos = _filas(arca.get("puntos")), set()
        if not puntos:
            e.append("Agregá al menos un punto de venta.")
        for i, pv in enumerate(puntos, 1):
            n = _txt(pv.get("numero"), 5)
            if not RE_PV.match(n) or int(n) == 0 or int(n) in vistos:
                e.append(f"Punto de venta {i}: el número no es válido o está repetido.")
            else:
                vistos.add(int(n))
            if not _txt(pv.get("nombre")):
                e.append(f"Punto de venta {i}: falta el nombre o uso.")
            if pv.get("factura_ot") not in ("si", "no"):
                e.append(f"Punto de venta {i}: indicá si se usa para facturar órdenes de trabajo.")
    listas = d.get("listas") or {}
    if listas.get("quiere") == "si":
        filas = _filas(listas.get("lista"))
        if not filas:
            e.append("Indicaste que usás más de una lista de precios: agregá al menos una.")
        for i, l in enumerate(filas, 1):
            if not _txt(l.get("nombre")):
                e.append(f"Lista de precios {i}: falta el nombre.")
            if l.get("tipo") not in ("recargo", "descuento"):
                e.append(f"Lista de precios {i}: elegí recargo o descuento.")
            if not RE_PORCENTAJE.match(_txt(l.get("porcentaje"), 10)):
                e.append(f"Lista de precios {i}: el porcentaje no es válido.")
    for i, a in enumerate(_filas((d.get("almacenes") or {}).get("lista")), 1):
        if not _txt(a.get("nombre")):
            e.append(f"Almacén {i}: falta el nombre.")
        if a.get("principal") not in ("si", "no"):
            e.append(f"Almacén {i}: indicá si es el principal.")
    # Saldos iniciales y matafuegos se vinculan con los clientes: necesitan la planilla de clientes
    if (d.get("inicio") or {}).get("modo") == "importar":
        clientes = archivos.get(f"importacion_{producto['importacion_clientes']}")
        for clave, titulo, _z, _planes, _g in producto["importaciones"]:
            if clave in producto.get("requieren_clientes", []) and archivos.get(f"importacion_{clave}") and not clientes:
                e.append(f"La planilla de {titulo.lower()} necesita también la planilla de clientes.")
    return e


def errores_envio(datos, producto, archivos=None, plan=None):
    d = datos if isinstance(datos, dict) else {}
    archivos = archivos or {}
    e = []
    emp = d.get("empresa") or {}
    if len(_txt(emp.get("nombre"))) < 2:
        e.append("Falta el nombre de la empresa o razón social.")
    if not _txt(emp.get("habilitacion")):
        e.append("Falta el número de recargador o habilitación.")
    num = d.get("numeracion") or {}
    for clave, nombre in producto["numeracion"]:
        n = num.get(clave) or {}
        valores = {c: _txt(n.get(c), 30) for c in ("prefijo", "inicio", "fin", "actual")}
        if not all(RE_DIGITOS.match(valores[c]) for c in ("inicio", "fin", "actual")):
            e.append(f"Numeración {nombre}: inicio, fin y número actual tienen que ser números.")
            continue
        if valores["prefijo"] and not RE_PREFIJO.match(valores["prefijo"]):
            e.append(f"Numeración {nombre}: el prefijo admite letras, números o guion.")
        ini, fin, act = int(valores["inicio"]), int(valores["fin"]), int(valores["actual"])
        if ini > fin:
            e.append(f"Numeración {nombre}: el fin tiene que ser mayor o igual que el inicio.")
        elif not ini <= act <= fin:
            e.append(f"Numeración {nombre}: el número actual tiene que estar entre el inicio y el fin.")
    adm = d.get("admin") or {}
    usuario_admin = _txt(adm.get("usuario"), 40)
    if not RE_USUARIO.match(usuario_admin):
        e.append("El nombre de usuario del administrador no es válido.")
    if not _email_ok(_txt(adm.get("email"), 254)):
        e.append("El correo del administrador no es válido.")
    if (d.get("inicio") or {}).get("modo") not in ("cero", "importar"):
        e.append("Falta elegir cómo querés empezar.")
    us = d.get("usuarios") or {}
    if us.get("quiere") not in ("si", "no"):
        e.append("Falta indicar si querés agregar usuarios.")
    elif us.get("quiere") == "si":
        lista = us.get("lista") or []
        planilla = producto.get("planilla_usuarios") and archivos.get(producto["planilla_usuarios"][0])
        if not isinstance(lista, list) or (not lista and not planilla):
            e.append("Agregaste la opción de más usuarios pero no cargaste ninguno ni adjuntaste la planilla de usuarios.")
        else:
            vistos = {usuario_admin}
            for i, u in enumerate(lista[:50], 1):
                u = u if isinstance(u, dict) else {}
                nom = _txt(u.get("usuario"), 40)
                if u.get("tipo") not in ("interno", "externo"):
                    e.append(f"Usuario {i}: falta el tipo.")
                if not RE_USUARIO.match(nom) or nom in vistos:
                    e.append(f"Usuario {i}: el nombre de usuario no es válido o está repetido.")
                vistos.add(nom)
                if not _txt(u.get("nombre")) or not _txt(u.get("apellido")):
                    e.append(f"Usuario {i}: faltan nombre y apellido.")
                if not _email_ok(_txt(u.get("email"), 254)):
                    e.append(f"Usuario {i}: el correo no es válido.")
                if u.get("tipo") == "externo" and u.get("admin") == "si":
                    e.append(f"Usuario {i}: un usuario externo no puede ser administrador.")
                if u.get("tipo") == "interno" and _txt(u.get("rol")) not in producto["roles_internos"]:
                    e.append(f"Usuario {i}: falta el rol o no es válido.")
    if plan == "plus":
        e += errores_plus(d, producto, archivos)
    return e
