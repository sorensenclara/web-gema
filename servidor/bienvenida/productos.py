"""Productos que usan el circuito de bienvenida. Para sumar GERP, GEAGRO o GEMEDICAL más adelante se agrega una entrada
acá (y su página en la web del producto). La lógica del circuito no cambia.

Estos datos tienen que coincidir con bienvenida/assets/producto-gema.js (la página).
"""

BASICO, PLUS = "basico", "plus"
AMBOS = (BASICO, PLUS)

PRODUCTOS = {
    "gema": {
        "nombre": "GEMA",
        "prefijo": "GEMA",
        # Cada plan tiene su enlace fijo: /bienvenida/basico/ y /bienvenida/plus/. /bienvenida/ (sin plan) es el Básico.
        "plan_inicial": BASICO,
        "planes": {BASICO: "Básico", PLUS: "Plus"},
        "numeracion": [("veh", "Vehicular"), ("dom", "Domiciliario")],
        # Planillas de importación: (clave, título, nombre en el ZIP, planes en los que se ofrece, grupo en el Plus)
        "importaciones": [
            ("clientes", "Clientes", "Clientes", AMBOS, "Clientes y matafuegos"),
            ("saldos", "Saldos iniciales de clientes", "Saldos iniciales de clientes", (PLUS,), "Clientes y matafuegos"),
            ("matafuegos", "Matafuegos", "Matafuegos", AMBOS, "Clientes y matafuegos"),
            ("rubros", "Rubros y marcas", "Rubros y marcas", AMBOS, "Productos y servicios"),
            ("productos", "Productos y servicios", "Productos y servicios", AMBOS, "Productos y servicios"),
            ("almacenes", "Almacenes y stock inicial", "Almacenes y stock", (PLUS,), "Administración y stock"),
            ("proveedores", "Proveedores y saldos", "Proveedores", (PLUS,), "Administración y stock"),
        ],
        # Importaciones que necesitan la planilla de clientes (para vincular cada registro con su cliente)
        "requieren_clientes": ["saldos", "matafuegos"],
        "importacion_clientes": "clientes",
        # Roles oficiales de GEMA (los mismos de la planilla modelo de usuarios)
        "roles_internos": ["Admin de compañía", "Operador"],
        "rol_admin": "Admin de compañía",
        "rol_externo": "Cliente final",
        # Planilla opcional de usuarios (para cargar muchos de una vez): (campo, nombre en el ZIP)
        "planilla_usuarios": ("planilla_usuarios", "Usuarios"),
        # Plan Plus: mismas opciones de condición frente al IVA que las planillas modelo
        "condiciones_iva": ["Responsable Inscripto", "Monotributista", "Exento", "Consumidor Final"],
    },
}


def producto(clave):
    return PRODUCTOS.get(clave)


def plan_valido(p, plan):
    return plan if plan in p["planes"] else None


def importaciones(p, plan):
    """Importaciones que se ofrecen en un plan, en orden: [(clave, título, nombre en el ZIP, grupo)]."""
    return [(c, t, z, g) for c, t, z, planes, g in p["importaciones"] if plan in planes]


def campos_archivo(p):
    """Campos de archivo admitidos: el logo, una planilla por importación y la planilla opcional de usuarios."""
    extra = [p["planilla_usuarios"][0]] if p.get("planilla_usuarios") else []
    return ["logo"] + [f"importacion_{c[0]}" for c in p["importaciones"]] + extra
