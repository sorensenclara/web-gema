/* =========================================================
   Bienvenida · configuración del producto GEMA
   Todo lo que cambia entre productos de GENEOS (GEMA, GERP, GEAGRO, GEMEDICAL…)
   vive en este archivo. Para otro producto: copiar este archivo, ajustar los
   textos y planillas, y cargarlo en lugar de este desde index.html.
   ========================================================= */
window.BIENVENIDA_PRODUCTO = {
  clave: "gema",
  nombre: "GEMA",

  // Contacto de ayuda (mismo número que la landing comercial)
  whatsapp: "5492494521418",
  whatsappTexto: "Hola, estoy completando la configuración inicial de GEMA y necesito ayuda.",
  whatsappNumeracion: "Hola, tengo dudas sobre la numeración de obleas y tarjetas al configurar GEMA.",

  // Etiqueta del plan según lo que informe el servidor (solicitud.plan)
  planes: {
    basico: "Plan Básico",
    plus: "Plan Plus"
  },
  planPorDefecto: "basico",

  // Numeración de obleas y tarjetas.
  // PENDIENTE: confirmar en GEMA qué guarda el sistema y cambiar `significadoActual`:
  //   "ultimo"    → el último número que el taller ya emitió (GEMA sigue con el siguiente)
  //   "proximo"   → el número que se va a usar en la próxima tarjeta
  //   "pendiente" → texto neutro (mientras no esté confirmado)
  // La etiqueta, la ayuda y la aclaración debajo de la tabla salen de `actual[significadoActual]`.
  numeracion: {
    significadoActual: "pendiente",
    tipos: [
      { clave: "veh", nombre: "Vehicular", sigla: "VEH" },
      { clave: "dom", nombre: "Domiciliario", sigla: "DOM" }
    ],
    ayudas: {
      prefijo: "Letras o números que van antes del número, si tu numeración los usa. Si no usás prefijo, dejalo vacío.",
      inicio: "Primer número del rango que tenés habilitado.",
      fin: "Último número del rango que tenés habilitado."
    },
    actual: {
      pendiente: {
        etiqueta: "Número actual",
        corta: "Actual",
        ayuda: "El número en el que está hoy tu numeración. Si tiene ceros adelante, escribilos igual (por ejemplo, 000125).",
        aclaracion: "<strong>Número actual:</strong> el número en el que está hoy tu numeración, dentro del rango de inicio y fin. Escribí los ceros de adelante tal como los usás."
      },
      ultimo: {
        etiqueta: "Último número usado",
        corta: "Último usado",
        ayuda: "El último número que ya emitiste. GEMA va a continuar desde el siguiente.",
        aclaracion: "<strong>Último número usado:</strong> el de la última tarjeta que emitiste. GEMA va a empezar a numerar desde el siguiente. Escribí los ceros de adelante tal como los usás."
      },
      proximo: {
        etiqueta: "Próximo número",
        corta: "Próximo",
        ayuda: "El número que vas a usar en la próxima tarjeta que emitas.",
        aclaracion: "<strong>Próximo número:</strong> el que va a llevar la próxima tarjeta que emitas. Escribí los ceros de adelante tal como los usás."
      }
    }
  },

  // Planillas de importación. Las planillas modelo oficiales (vacías, públicas) van en
  // bienvenida/planillas/ con el nombre de `planilla`. El botón «Descargar planilla modelo»
  // se activa solo cuando el archivo está en esa carpeta; si falta, dice «Planilla modelo en preparación».
  importaciones: [
    {
      clave: "clientes",
      titulo: "Clientes",
      icono: "usuarios",
      descripcion: "Importá tu base de clientes para evitar cargarlos individualmente.",
      subir: "Subir planilla de clientes",
      planilla: "GEMA-Clientes.xlsx"
    },
    {
      clave: "matafuegos",
      titulo: "Matafuegos",
      icono: "matafuego",
      descripcion: "Incorporá el inventario de matafuegos de tus clientes y mantené todos sus registros centralizados.",
      subir: "Subir planilla de matafuegos",
      planilla: "GEMA-Matafuegos.xlsx",
      requiere: "clientes",
      avisoRequiere: "Para asociar cada matafuego con su titular, necesitamos que también completes la planilla de clientes."
    },
    {
      clave: "rubros",
      titulo: "Rubros y marcas",
      icono: "etiqueta",
      descripcion: "Incorporá las categorías y marcas que utilizás habitualmente en tu taller.",
      ayuda: "Esta información facilitará la configuración de tu catálogo de productos y servicios.",
      subir: "Subir planilla de rubros y marcas",
      planilla: "GEMA-Rubros-y-Marcas.xlsx"
    },
    {
      clave: "productos",
      titulo: "Productos y servicios",
      icono: "lista",
      descripcion: "Importá tu lista de precios, recargas, pruebas hidráulicas, repuestos y servicios técnicos.",
      subir: "Subir planilla de productos y servicios",
      planilla: "GEMA-Productos-y-Servicios.xlsx"
    }
  ],

  // Clave de la importación que habilita a los usuarios externos (clientes con acceso)
  importacionClientes: "clientes",

  // Roles oficiales de GEMA (los mismos de la planilla modelo de usuarios). Un usuario interno con el rol
  // `rolAdmin` es administrador de la empresa. Tienen que coincidir con servidor/bienvenida/productos.py.
  rolesInternos: ["Admin de compañía", "Operador"],
  rolAdmin: "Admin de compañía",
  rolExterno: "Cliente final",
  textoExterno: "Clientes que tendrán acceso exclusivamente a la consulta del estado, vencimientos e historial de sus propios matafuegos.",
  textoInterno: "Personal del taller: Admin de compañía u Operador.",

  // Planilla opcional de usuarios, para quien tiene muchos usuarios para cargar (campo de archivo `planilla_usuarios`)
  planillaUsuarios: "GEMA-Usuarios.xlsx",

  // Archivos
  archivos: {
    logo: { extensiones: ["png", "jpg", "jpeg"], maxMB: 5 },
    planilla: { extensiones: ["xlsx", "xls", "csv"], maxMB: 15 }
  }
};
