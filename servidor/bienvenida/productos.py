"""Productos que usan el circuito de bienvenida. Para sumar GERP, GEAGRO o GEMEDICAL más adelante se agrega una entrada
acá (y su página en la web del producto). La lógica del circuito no cambia.

Estos datos tienen que coincidir con bienvenida/assets/producto-gema.js (la página).
"""

PRODUCTOS = {
    "gema": {
        "nombre": "GEMA",
        "prefijo": "GEMA",
        "plan_inicial": "basico",
        "planes": {"basico": "Básico", "plus": "Plus"},
        "numeracion": [("veh", "Vehicular"), ("dom", "Domiciliario")],
        # (clave, título, nombre del archivo en el ZIP)
        "importaciones": [
            ("clientes", "Clientes", "Clientes"),
            ("matafuegos", "Matafuegos", "Matafuegos"),
            ("rubros", "Rubros y marcas", "Rubros y marcas"),
            ("productos", "Productos y servicios", "Productos y servicios"),
        ],
        "importacion_clientes": "clientes",
        # Roles oficiales de GEMA (los mismos de la planilla modelo de usuarios)
        "roles_internos": ["Admin de compañía", "Operador"],
        "rol_admin": "Admin de compañía",
        "rol_externo": "Cliente final",
        # Planilla opcional de usuarios (para cargar muchos de una vez): (campo, nombre en el ZIP)
        "planilla_usuarios": ("planilla_usuarios", "Usuarios"),
    },
}


def producto(clave):
    return PRODUCTOS.get(clave)


def campos_archivo(p):
    """Campos de archivo admitidos: el logo, una planilla por importación y la planilla opcional de usuarios."""
    extra = [p["planilla_usuarios"][0]] if p.get("planilla_usuarios") else []
    return ["logo"] + [f"importacion_{c}" for c, _t, _z in p["importaciones"]] + extra
