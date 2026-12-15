/* =========================================================
   Vista previa de la bienvenida con datos ficticios (solo desarrollo).
   Índice: http://localhost:8000/dev/bienvenida/preview/
   Cada escenario se abre con /bienvenida/#vista=<nombre>. Nada se guarda ni se envía:
   la API se reemplaza por una simulada en el navegador. Esta carpeta (demo/) no se publica en la web.
   ========================================================= */
(function () {
  "use strict";

  var EMAIL = "taller@matafuegostandil.com.ar";
  var hace = function (dias) { return new Date(Date.now() - dias * 864e5).toISOString(); };
  var LOGO = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" width="240" height="90" viewBox="0 0 240 90"><rect width="240" height="90" rx="10" fill="#0f2f5c"/>' +
    '<text x="120" y="56" font-family="Arial" font-size="30" font-weight="700" fill="#fff" text-anchor="middle">MT</text></svg>');

  function base() {
    return {
      empresa: { nombre: "Matafuegos Tandil SRL", habilitacion: "REC-1234" },
      numeracion: { veh: { prefijo: "V", inicio: "000001", fin: "005000", actual: "000125" },
                    dom: { prefijo: "D", inicio: "000001", fin: "003000", actual: "000087" } },
      admin: { usuario: "admin.tandil", email: "admin@matafuegostandil.com.ar" },
      inicio: { modo: "" },
      importar: { clientes: false, matafuegos: false, rubros: false, productos: false },
      usuarios: { quiere: "", lista: [] },
      observaciones: "",
      progreso: { pasoMax: 1 }
    };
  }
  var USUARIOS = [
    { id: "u1", tipo: "interno", usuario: "laura.gomez", nombre: "Laura", apellido: "Gómez", email: "laura@matafuegostandil.com.ar", rol: "Operador", admin: "no", cliente: "", clientePendiente: false },
    { id: "u2", tipo: "externo", usuario: "pedro.ruiz", nombre: "Pedro", apellido: "Ruiz", email: "pedro@transporteruiz.com.ar", rol: "Cliente final", admin: "no", cliente: "C001", clientePendiente: false }
  ];
  var ARCH_LOGO = { logo: { nombre: "logo-matafuegos-tandil.png", tamano: 48213, url: LOGO } };
  var ARCH_CLIENTES = { importacion_clientes: { nombre: "clientes.xlsx", tamano: 182400 } };

  function con(cambios) {
    var d = base();
    Object.keys(cambios).forEach(function (k) { d[k] = cambios[k]; });
    return d;
  }
  function sesion(estado, datos, paso, archivos) {
    return {
      entorno: "demo", estado: estado, plan: "basico", email: EMAIL, referencia: estado === "enviada" ? "GEMA-000123" : null,
      enviada: estado === "enviada" ? hace(1) : null,
      borrador: { datos: datos, paso: paso || 1, version: datos ? 3 : 0, actualizado: datos ? hace(2) : null },
      archivos: archivos || {}, limites: { logo: 5, planilla: 15 },
      planillas: ["GEMA-Clientes.xlsx", "GEMA-Matafuegos.xlsx", "GEMA-Productos-y-Servicios.xlsx", "GEMA-Rubros-y-Marcas.xlsx", "GEMA-Usuarios.xlsx"]
    };
  }

  var DATOS = {
    paso1: con({}),
    cero: con({ inicio: { modo: "cero" }, usuarios: { quiere: "no", lista: [] }, progreso: { pasoMax: 2 } }),
    importar: con({ inicio: { modo: "importar" }, importar: { clientes: true, matafuegos: true, rubros: false, productos: false },
                    usuarios: { quiere: "no", lista: [] }, progreso: { pasoMax: 2 } }),
    usuarios: con({ inicio: { modo: "cero" }, usuarios: { quiere: "si", lista: USUARIOS }, progreso: { pasoMax: 2 } }),
    completo: con({ inicio: { modo: "importar" }, importar: { clientes: true, matafuegos: true, rubros: false, productos: false },
                    usuarios: { quiere: "si", lista: USUARIOS }, observaciones: "Trabajamos de lunes a sábado de 8 a 17 h.", progreso: { pasoMax: 3 } }),
    sinArchivos: con({ inicio: { modo: "cero" }, usuarios: { quiere: "no", lista: [] }, progreso: { pasoMax: 3 } }),
    progreso: con({ inicio: { modo: "importar" }, importar: { clientes: true, matafuegos: false, rubros: false, productos: false },
                    usuarios: { quiere: "", lista: [] }, progreso: { pasoMax: 2 } })
  };

  function ApiSimulada(opciones) {
    opciones = opciones || {};
    var version = 3;
    var ok = function (d) { return new Promise(function (r) { setTimeout(function () { r(d); }, 350); }); };
    var mal = function (tipo, datos) { return new Promise(function (_r, rechazar) { setTimeout(function () { rechazar({ tipo: tipo, status: 400, datos: datos || {} }); }, 350); }); };
    return {
      pedirAcceso: function (email) { return ok({ email: email, minutos: 30, reenviar_en: 60 }); },
      validarAcceso: function () { return opciones.motivo ? mal("validacion", { motivo: opciones.motivo }) : ok({ ok: true }); },
      demo: function () { return ok({ ok: true }); },
      sesion: function () { return ok(opciones.sesion || sesion("en_progreso", DATOS.progreso, 2, Object.assign({}, ARCH_LOGO, ARCH_CLIENTES))); },
      cerrarSesion: function () { return ok({ ok: true }); },
      guardar: function () { version += 1; return ok({ version: version, actualizado: new Date().toISOString() }); },
      enviar: function () { return ok({ estado: "enviada", referencia: "GEMA-000123", enviada: new Date().toISOString() }); },
      eliminarArchivo: function () { return ok({ ok: true }); },
      subirArchivo: function (campo, archivo, progreso) {
        var p = new Promise(function (r) {
          var n = 0, t = setInterval(function () { n += 0.25; if (progreso) progreso(Math.min(n, 1)); if (n >= 1) { clearInterval(t); r({ archivo: { nombre: archivo.name, tamano: archivo.size } }); } }, 200);
        });
        p.cancelar = function () {};
        return p;
      }
    };
  }

  function entrarAlPaso(c, s, paso, despues) {
    c.aplicarSesion(s);
    c.mostrarPantalla("p-flujo");
    c.irPaso(paso, { sinGuardar: true });
    c.indicador("ok");
    if (despues) despues();
  }

  var ESCENARIOS = {
    "bienvenida": function (c) { c.mostrarPantalla("p-bienvenida"); },
    "correo-ingreso": function (c) {
      c.mostrarPantalla("p-bienvenida", { sinFoco: true });
      var i = c.$("#email-acceso"); i.value = EMAIL; i.focus(); i.scrollIntoView({ block: "center" });
    },
    "revisa-correo": function (c) { c.pedirEnlace(EMAIL, c.$("#form-acceso button[type=submit]"), c.$("#email-acceso-error")); },
    "acceso": function (c) { c.S.tokenAcceso = "ficticio"; c.mostrarPantalla("p-acceso"); },
    "enlace-vencido": function (c) { c.usarApi(ApiSimulada({ motivo: "vencido" })); c.S.tokenAcceso = "ficticio"; c.acceder(); },
    "enlace-usado": function (c) { c.usarApi(ApiSimulada({ motivo: "usado" })); c.S.tokenAcceso = "ficticio"; c.acceder(); },
    "sesion-vencida": function (c) {
      entrarAlPaso(c, sesion("en_progreso", DATOS.progreso, 2, ARCH_LOGO), 2);
      c.S.email = EMAIL; c.S.g.sucio = true; c.sesionVencida();
    },
    "recuperacion": function (c) { c.aplicarSesion(sesion("en_progreso", DATOS.progreso, 2, ARCH_LOGO)); c.mostrarRecuperacion(); },
    "paso1": function (c) { entrarAlPaso(c, sesion("en_progreso", DATOS.paso1, 1, ARCH_LOGO), 1); },
    "paso2-cero": function (c) { entrarAlPaso(c, sesion("en_progreso", DATOS.cero, 2, ARCH_LOGO), 2); },
    "paso2-importar": function (c) {
      entrarAlPaso(c, sesion("en_progreso", DATOS.importar, 2, Object.assign({}, ARCH_LOGO, ARCH_CLIENTES)), 2, function () {
        c.abrirAcordeon("clientes", true); c.abrirAcordeon("matafuegos", true);
      });
    },
    "paso2-usuarios": function (c) {
      entrarAlPaso(c, sesion("en_progreso", DATOS.usuarios, 2, ARCH_LOGO), 2, function () { c.$("#seccion-usuarios").scrollIntoView({ block: "start" }); });
    },
    "paso3-completo": function (c) { entrarAlPaso(c, sesion("en_progreso", DATOS.completo, 3, Object.assign({}, ARCH_LOGO, ARCH_CLIENTES)), 3); },
    "paso3-sin-archivos": function (c) { entrarAlPaso(c, sesion("en_progreso", DATOS.sinArchivos, 3, {}), 3); },
    "salida": function (c) { c.mostrarPantalla("p-salida"); },
    "exito": function (c) { c.$("#exito-referencia").textContent = "GEMA-000123"; c.mostrarPantalla("p-exito"); },
    "enviada": function (c) { c.S.solicitud = sesion("enviada", DATOS.completo, 3); c.mostrarEnviada(); }
  };

  window.BIENVENIDA_VISTAS = {
    escenarios: Object.keys(ESCENARIOS),
    mostrar: function (nombre, c) {
      c.usarApi(ApiSimulada());
      var aviso = c.$("#aviso-demo");
      aviso.hidden = false;
      aviso.querySelector(".bv-contenedor").innerHTML = '<strong>Vista previa con datos ficticios.</strong> Nada se guarda ni se envía. ' +
        '<a href="/dev/bienvenida/preview/">Volver al índice</a>';
      (ESCENARIOS[nombre] || ESCENARIOS.bienvenida)(c);
    }
  };
})();
