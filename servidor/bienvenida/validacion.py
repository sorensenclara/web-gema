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


def errores_envio(datos, producto, archivos=None):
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
    return e
