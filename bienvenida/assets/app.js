/* =========================================================
   Bienvenida · flujo de configuración inicial (JavaScript nativo, sin dependencias)
   - Los datos viven en memoria y se guardan en el servidor (borrador por solicitud).
     No se usa localStorage ni sessionStorage: al volver, todo se recupera del servidor.
   - «Cambios guardados» solo se muestra cuando el servidor confirma el guardado.
   ========================================================= */
(function () {
  "use strict";

  var P = window.BIENVENIDA_PRODUCTO;
  var E = window.BIENVENIDA_ENTORNO || {};
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  var ESPERA_AUTOGUARDADO = 2500;      // ms de inactividad antes de guardar
  var REINTENTOS = [4000, 8000, 15000, 30000];
  var NOMBRES_PASO = { 1: "Datos de tu empresa", 2: "Carga inicial", 3: "Confirmación" };
  // Plan del enlace fijo (/bienvenida/basico/ o /bienvenida/plus/). Con la solicitud creada, manda el plan del servidor.
  var PLAN_URL = (location.pathname.match(/\/bienvenida\/(basico|plus)\/?$/) || [])[1] || null;

  var S = {
    token: null, api: null, solicitud: null,
    version: 0, paso: 1, actualizado: null,
    datos: datosVacios(),
    archivos: {},        // campo -> { nombre, tamano, url? } confirmado por el servidor
    cargas: {},          // campo -> { estado: "cargando"|"error", archivo, progreso, error, peticion }
    g: { sucio: false, enVuelo: null, cambios: 0, timer: null, reintento: 0, error: null },
    reanudar: false,     // la sesión venció en medio del flujo
    editando: null,      // id del usuario en edición ("nuevo" para uno nuevo)
    tocados: {},
    enviando: false,
    email: null, tokenAcceso: null,
    plan: PLAN_URL || P.planPorDefecto, planPedido: null
  };
  function esPlus() { return S.plan === "plus"; }
  function enPlan(i) { return !i.planes || i.planes.indexOf(S.plan) >= 0; }

  function datosVacios() {
    var num = {};
    P.numeracion.tipos.forEach(function (t) { num[t.clave] = { prefijo: "", inicio: "", fin: "", actual: "" }; });
    var imp = {};
    P.importaciones.forEach(function (i) { imp[i.clave] = false; });
    return {
      empresa: { nombre: "", habilitacion: "", cuit: "", iva: "", iibb: "", domicilio_fiscal: "", inicio_actividades: "" },
      numeracion: num,
      admin: { usuario: "", email: "" },
      arca: { pv: "", puntos: [] },                 // Plan Plus
      inicio: { modo: "" },
      importar: imp,
      listas: { quiere: "", lista: [] },            // Plan Plus
      almacenes: { lista: [] },                     // Plan Plus
      usuarios: { quiere: "", lista: [] },
      observaciones: "",
      progreso: { pasoMax: 1 }   // paso más avanzado al que llegó (define qué pasos se muestran completos)
    };
  }

  function fusionar(base, extra) {
    if (!extra || typeof extra !== "object") return base;
    Object.keys(base).forEach(function (k) {
      if (!(k in extra)) return;
      if (base[k] && typeof base[k] === "object" && !Array.isArray(base[k])) fusionar(base[k], extra[k]);
      else base[k] = extra[k];
    });
    return base;
  }

  function leerRuta(obj, ruta) { return ruta.split(".").reduce(function (o, k) { return o == null ? o : o[k]; }, obj); }
  function escribirRuta(obj, ruta, valor) {
    var p = ruta.split("."), o = obj;
    for (var i = 0; i < p.length - 1; i++) { if (o[p[i]] == null) o[p[i]] = {}; o = o[p[i]]; }
    o[p[p.length - 1]] = valor;
  }
  function esc(t) { return String(t == null ? "" : t).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function ico(n) { return '<svg class="bv-ico" aria-hidden="true"><use href="#i-' + n + '"/></svg>'; }
  function tamano(b) { return b < 1024 * 1024 ? Math.max(1, Math.round(b / 1024)) + " KB" : (b / 1024 / 1024).toFixed(1).replace(".", ",") + " MB"; }
  function fechaLarga(iso) {
    if (!iso) return "";
    var d = new Date(iso);
    var dia = new Intl.DateTimeFormat("es-AR", { weekday: "long", day: "numeric", month: "long" }).format(d);
    var hora = new Intl.DateTimeFormat("es-AR", { hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(d);
    return dia + " a las " + hora;
  }
  function hora(iso) { return new Intl.DateTimeFormat("es-AR", { hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(iso ? new Date(iso) : new Date()); }
  function waLink(texto) { return "https://wa.me/" + P.whatsapp + "?text=" + encodeURIComponent(texto || P.whatsappTexto); }

  /* ---------------------------------------------------------
     Pantallas
     --------------------------------------------------------- */
  function mostrarPantalla(id, opciones) {
    $$("[data-pantalla]").forEach(function (s) { s.hidden = s.id !== id; });
    $("#indicador-guardado").hidden = id !== "p-flujo";
    if (!(opciones && opciones.sinScroll)) window.scrollTo(0, 0);
    var h = $("#" + id + " h1");
    if (h && !(opciones && opciones.sinFoco)) { if (!h.hasAttribute("tabindex")) h.setAttribute("tabindex", "-1"); h.focus({ preventScroll: true }); }
  }

  function pantallaEstado(icono, titulo, texto, acciones) {
    $("#estado-icono").innerHTML = ico(icono);
    $("#estado-titulo").textContent = titulo;
    $("#estado-texto").innerHTML = texto;
    var cont = $("#estado-acciones");
    cont.innerHTML = "";
    (acciones || []).forEach(function (a) {
      var el = document.createElement(a.href ? "a" : "button");
      el.className = "bv-btn " + (a.primario ? "bv-btn-primario" : "bv-btn-secundario");
      if (a.href) { el.href = a.href; el.target = "_blank"; el.rel = "noopener"; } else { el.type = "button"; el.addEventListener("click", a.accion); }
      el.innerHTML = (a.icono ? ico(a.icono) : "") + "<span>" + esc(a.texto) + "</span>";
      cont.appendChild(el);
    });
    mostrarPantalla("p-estado");
  }

  var accionWhatsApp = { texto: "Escribinos por WhatsApp", icono: "whatsapp", href: waLink(), primario: true };

  /* ---------------------------------------------------------
     Arranque
     --------------------------------------------------------- */
  function iniciar() {
    if (E.whatsapp) P.whatsapp = E.whatsapp;
    $$("[data-whatsapp]").forEach(function (a) {
      a.href = waLink(a.getAttribute("data-whatsapp") === "numeracion" ? P.whatsappNumeracion : P.whatsappTexto);
      a.target = "_blank"; a.rel = "noopener";
    });
    $("#enlace-ayuda").href = waLink();
    construirNumeracion();
    construirImportaciones();
    $("#empresa-iva").insertAdjacentHTML("beforeend", P.condicionesIva.map(function (c) { return '<option value="' + esc(c) + '">' + esc(c) + "</option>"; }).join(""));
    $("#btn-volver-inicio").href = location.pathname;
    aplicarPlan();
    $$("[data-carga]").forEach(iniciarCarga);
    enlazarEventos();

    if (!E.api) { noDisponible(); return; }
    S.api = window.BienvenidaApi.crear(E.api);
    var hash = location.hash.replace(/^#/, "");
    // Vista previa con datos ficticios (solo en desarrollo: /dev/bienvenida/preview/)
    if (E.demo && hash.indexOf("vista=") === 0) { cargarVista(decodeURIComponent(hash.slice(6))); return; }
    if (hash.indexOf("acceso=") === 0) {
      S.tokenAcceso = decodeURIComponent(hash.slice(7));
      history.replaceState(null, "", location.pathname + location.search);  // el token no queda en la barra ni en el historial
      mostrarPantalla("p-acceso");
      return;
    }
    if (hash === "demo") {
      history.replaceState(null, "", location.pathname);
      if (!E.demo) {
        pantallaEstado("enlace-off", "La demostración solo está disponible en desarrollo", "Ingresá con tu correo electrónico desde la página de bienvenida.",
          [{ texto: "Ir a la bienvenida", icono: "flecha", primario: true, accion: function () { mostrarPantalla("p-bienvenida"); } }]);
        return;
      }
      mostrarPantalla("p-cargando", { sinFoco: true });
      S.api.demo(S.plan).then(cargarSesion, errorDeConexion(function () { location.hash = "demo"; location.reload(); }));
      return;
    }
    cargarSesion();
  }

  // Sin servidor (por ejemplo, la web publicada en un hosting que solo entrega archivos fijos)
  function noDisponible() {
    pantallaEstado("nube-off", "La configuración en línea todavía no está disponible",
      "Escribinos por WhatsApp y te ayudamos a cargar los datos de tu taller.", [{ texto: "Escribinos por WhatsApp", icono: "whatsapp", href: waLink(), primario: true }]);
  }

  function cargarVista(nombre) {
    var sc = document.createElement("script");
    sc.src = "/bienvenida/demo/vistas.js?v=" + Date.now();
    sc.onload = function () {
      window.addEventListener("hashchange", function () { location.reload(); });
      window.BIENVENIDA_VISTAS.mostrar(nombre, {
        S: S, P: P, $: $, aplicarSesion: aplicarSesion, mostrarPantalla: mostrarPantalla, irPaso: irPaso, abrirAcordeon: abrirAcordeon,
        mostrarRecuperacion: mostrarRecuperacion, mostrarEnviada: mostrarEnviada, sesionVencida: sesionVencida, pedirEnlace: pedirEnlace,
        acceder: acceder, indicador: indicador, pintarPaso2: pintarPaso2, aplicarPlan: aplicarPlan,
        usarApi: function (api) { S.api = api; }
      });
    };
    document.body.appendChild(sc);
  }

  function errorDeConexion(reintentar) {
    return function () {
      pantallaEstado("nube-off", "No pudimos conectarnos",
        "Revisá tu conexión a internet e intentá de nuevo. Tu información guardada no se pierde.",
        [{ texto: "Reintentar", icono: "reemplazar", primario: true, accion: reintentar }, { texto: "Escribinos por WhatsApp", icono: "whatsapp", href: waLink() }]);
    };
  }

  // Con sesión: cliente nuevo → paso 1; con avance → recuperación; enviada → confirmación. Sin sesión → bienvenida con el correo.
  function cargarSesion() {
    mostrarPantalla("p-cargando", { sinFoco: true });
    S.api.sesion().then(function (d) {
      aplicarSesion(d);
      if (d.estado === "enviada") mostrarEnviada();
      else if (d.estado === "nueva") { mostrarPantalla("p-flujo"); irPaso(1, { sinGuardar: true }); }
      else mostrarRecuperacion();
    }, function (err) {
      if (err.tipo === "sesion") mostrarPantalla("p-bienvenida", { sinFoco: true });
      else if (err.tipo === "no_encontrada") noDisponible();
      else errorDeConexion(cargarSesion)();
    });
  }

  function aplicarSesion(d) {
    S.solicitud = d;
    S.email = d.email;
    $("#aviso-demo").hidden = d.entorno !== "demo";
    if (P.planes[d.plan]) S.plan = d.plan;
    if (d.limites) { P.archivos.logo.maxMB = d.limites.logo; P.archivos.planilla.maxMB = d.limites.planilla; actualizarFormatos(); }
    var b = d.borrador || {};
    S.datos = fusionar(datosVacios(), b.datos || {});
    ["usuarios", "listas", "almacenes"].forEach(function (k) { if (!Array.isArray(S.datos[k].lista)) S.datos[k].lista = []; });
    if (!Array.isArray(S.datos.arca.puntos)) S.datos.arca.puntos = [];
    // El correo verificado se sugiere para el administrador; se puede cambiar si es otra persona
    if (!S.datos.admin.email && d.email) S.datos.admin.email = d.email;
    S.version = b.version || 0;
    S.paso = Math.min(Math.max(parseInt(b.paso, 10) || 1, 1), 3);
    S.datos.progreso.pasoMax = Math.max(S.datos.progreso.pasoMax || 1, S.paso);
    S.actualizado = b.actualizado || null;
    S.archivos = d.archivos || {};
    if (d.planillas) { S.planillas = d.planillas; pintarPlanillas(); }
    S.cargas = {};
    S.g.sucio = false; S.g.error = null;
    aplicarPlan();
    pintarCampos();
    pintarSugerenciaAdmin();
  }

  // Muestra solo lo del plan de la solicitud y avisa si se entró desde el enlace del otro plan (la solicitud no cambia)
  function aplicarPlan() {
    var nombre = P.planes[S.plan] || P.planes[P.planPorDefecto];
    $$("[data-plan]").forEach(function (el) { el.textContent = nombre; });
    $$("[data-solo-plan]").forEach(function (el) { el.hidden = el.getAttribute("data-solo-plan") !== S.plan; });
    var pedido = S.planPedido || PLAN_URL;
    var distinto = !!(S.solicitud && pedido && P.planes[pedido] && pedido !== S.plan);
    var texto = "Tu solicitud corresponde al <strong>" + esc(nombre) + "</strong>. La seguimos con ese plan; si querés cambiarlo, " +
      '<a href="' + esc(waLink("Hola, empecé la configuración de GEMA con el " + nombre + " y quiero pasarme al " + (P.planes[pedido] || "otro plan") + ".")) + '" target="_blank" rel="noopener">escribinos por WhatsApp</a>.';
    ["#aviso-plan", "#rec-aviso-plan"].forEach(function (id) { $(id).hidden = !distinto; });
    if (distinto) { $("#aviso-plan-texto").innerHTML = texto; $("#rec-aviso-plan-texto").innerHTML = texto; }
  }

  function pintarSugerenciaAdmin() {
    $("#admin-email-sugerido").hidden = !(S.email && S.datos.admin.email.trim().toLowerCase() === S.email);
  }

  function mostrarEnviada() {
    var d = S.solicitud || {};
    pantallaEstado("nube-ok", "Ya recibimos tu información",
      "Nuestro equipo está trabajando en la configuración de tu sistema." + (d.referencia ? " Referencia: <strong>" + esc(d.referencia) + "</strong>." : "") +
      "<br>Si necesitás modificar algún dato o agregar información, comunicate con nosotros.",
      [{ texto: "Contactar por WhatsApp", icono: "whatsapp", href: waLink("Hola, ya envié la configuración inicial de GEMA" + (d.referencia ? " (" + d.referencia + ")" : "") + " y necesito modificar algo."), primario: true }]);
  }

  /* ---------------------------------------------------------
     Acceso por correo (magic link)
     --------------------------------------------------------- */
  var esperaTimer = null;

  function pedirEnlace(email, boton, errorEl) {
    ocultarError(errorEl);
    ocupado(boton, true, "Enviando…");
    return S.api.pedirAcceso(email, S.plan).then(function (d) {
      ocupado(boton, false);
      S.email = d.email;
      $("#correo-email").textContent = d.email;
      $("#correo-minutos").textContent = d.minutos;
      ocultarError($("#correo-error"));
      mostrarPantalla("p-correo");
      esperarReenvio(d.reenviar_en || 60);
    }, function (err) {
      ocupado(boton, false);
      if (err.tipo === "validacion" && err.datos.reenviar_en && $("#p-correo").hidden === false) esperarReenvio(err.datos.reenviar_en);
      mostrarError(errorEl, err.tipo === "red" ? "No pudimos conectarnos. Revisá tu conexión e intentá de nuevo." : (err.datos.mensaje || "No pudimos enviar el enlace. Intentá de nuevo en unos minutos."));
    });
  }

  function alPedirAcceso(e) {
    e.preventDefault();
    var form = e.target, input = form.querySelector("input[type=email]"), er = form.querySelector(".bv-error");
    var email = input.value.trim().toLowerCase();
    if (!RE_EMAIL.test(email)) { mostrarErrorCampo(input, er, "Revisá el correo: debería tener el formato nombre@empresa.com.ar."); input.focus(); return; }
    ocultarErrorCampo(input, er);
    pedirEnlace(email, form.querySelector("button[type=submit]"), er);
  }

  function esperarReenvio(seg) {
    var btn = $("#btn-reenviar-enlace"), txt = $("#correo-espera");
    clearInterval(esperaTimer);
    btn.disabled = true;
    function tic() {
      if (seg <= 0) { clearInterval(esperaTimer); btn.disabled = false; txt.textContent = ""; return; }
      txt.textContent = "Podés pedir otro enlace en " + seg + " s.";
      seg--;
    }
    tic();
    esperaTimer = setInterval(tic, 1000);
  }

  function acceder() {
    var btn = $("#btn-acceder");
    ocupado(btn, true, "Ingresando…");
    S.api.validarAcceso(S.tokenAcceso || "").then(function (r) {
      S.tokenAcceso = null;
      S.planPedido = r && r.plan_pedido || null;
      ocupado(btn, false);
      cargarSesion();
    }, function (err) {
      ocupado(btn, false);
      if (err.tipo === "red") { errorDeConexion(acceder)(); return; }
      var m = err.datos.motivo;
      var titulo = m === "vencido" ? "Este enlace venció" : m === "usado" ? "Este enlace ya se usó" : "El enlace no es válido";
      var texto = m === "vencido" ? "Los enlaces de acceso duran " + 30 + " minutos. Pedí uno nuevo: tu información guardada se conserva."
        : m === "usado" ? "Cada enlace sirve una sola vez. Pedí uno nuevo para volver a entrar: tu información guardada se conserva."
        : "Revisá que hayas abierto el enlace completo del último correo que te enviamos, o pedí uno nuevo.";
      pantallaEstado("enlace-off", titulo, texto, [{ texto: "Pedir un nuevo enlace", icono: "mail", primario: true, accion: function () { mostrarPantalla("p-bienvenida"); $("#email-acceso").focus(); } }]);
    });
  }

  /* ---------------------------------------------------------
     Recuperación de progreso
     --------------------------------------------------------- */
  function fechaCorta(iso) {
    var d = new Date(iso);
    return new Intl.DateTimeFormat("es-AR", { day: "2-digit", month: "2-digit", year: "numeric" }).format(d) + " · " + hora(iso) + " h";
  }

  function mostrarRecuperacion() {
    var nombre = S.datos.empresa.nombre.trim();
    var completoEmpresa = nombre && pasoValido(1);
    $("#rec-empresa").textContent = nombre;
    $("#rec-empresa").hidden = !completoEmpresa;
    $("#rec-reabierta").hidden = !(S.solicitud && S.solicitud.estado === "reabierta");
    var filas = "";
    [1, 2, 3].forEach(function (n) {
      var completo = n < 3 && pasoValido(n) && (n < (S.datos.progreso.pasoMax || 1));
      var enCurso = !completo && n <= (S.datos.progreso.pasoMax || 1) && (n === S.paso || n < 3);
      var estado = completo ? "completo" : enCurso ? "curso" : "pendiente";
      var texto = { completo: "Completado", curso: "En progreso", pendiente: "Pendiente" }[estado];
      filas += '<div class="bv-rec-fila" role="row"><span role="cell">' + NOMBRES_PASO[n] + '</span><span role="cell" class="bv-rec-estado bv-rec-' + estado + '">' +
        (estado === "completo" ? ico("check") : "") + texto + "</span></div>";
    });
    $("#rec-pasos").innerHTML = filas;
    $("#rec-fecha").textContent = S.actualizado ? "Última modificación: " + fechaCorta(S.actualizado) + "." : "";
    mostrarPantalla("p-recuperacion");
  }

  /* ---------------------------------------------------------
     Navegación entre pasos
     --------------------------------------------------------- */
  // Completo: ya lo dejó atrás alguna vez (pasoMax) y sus datos siguen siendo válidos. El paso actual nunca es «completo».
  function pasoCompleto(n) { return n < 3 && n !== S.paso && n < (S.datos.progreso.pasoMax || 1) && pasoValido(n); }
  function estadoPaso(n) { return n === S.paso ? "activo" : pasoCompleto(n) ? "completo" : "pendiente"; }

  function pasoAlcanzable(n) {
    for (var i = 1; i < n; i++) if (!pasoValido(i)) return false;
    return true;
  }

  function irPaso(n, op) {
    op = op || {};
    while (n > 1 && !pasoAlcanzable(n)) n--;
    var cambio = n !== S.paso;
    S.paso = n;
    if (n > (S.datos.progreso.pasoMax || 1)) { S.datos.progreso.pasoMax = n; S.g.sucio = true; S.g.cambios++; }
    if (n === 3 || op.desdeResumen === false) S.desdeResumen = false;
    if (op.desdeResumen) S.desdeResumen = true;
    pintarBotonesContinuar();
    $$(".bv-paso").forEach(function (f) { f.hidden = +f.getAttribute("data-paso") !== n; });
    pintarStepper();
    if (n === 2) pintarPaso2();
    if (n === 3) pintarResumen();
    window.scrollTo(0, 0);
    var destino = op.foco ? $(op.foco) : $("#paso-" + n + " h1");
    if (destino) {
      if (op.foco) { destino.scrollIntoView({ block: "start" }); var f = destino.querySelector("input:not([type=file]):not([type=checkbox]), textarea, select") || destino.querySelector("input, button"); (f || destino).focus({ preventScroll: true }); }
      else destino.focus({ preventScroll: true });
    }
    if (!op.sinGuardar && (cambio || S.g.sucio)) guardar();
  }

  function pintarBotonesContinuar() {
    $$("[data-continuar]").forEach(function (b) {
      b.querySelector("span").textContent = S.desdeResumen ? "Volver al resumen" : "Continuar";
    });
  }

  function pintarStepper() {
    $$("#stepper li").forEach(function (li, i) {
      var n = i + 1, btn = li.querySelector("button");
      var estado = estadoPaso(n), completo = estado === "completo", activo = estado === "activo";
      // La línea que llega a este paso se marca cuando ninguno de sus dos extremos está pendiente
      var linea = n > 1 && estadoPaso(n - 1) !== "pendiente" && estado !== "pendiente";
      li.className = "is-" + estado + (linea ? " is-linea" : "");
      btn.disabled = activo || n > (S.datos.progreso.pasoMax || 1) || !pasoAlcanzable(n);
      if (activo) btn.setAttribute("aria-current", "step"); else btn.removeAttribute("aria-current");
      btn.querySelector(".bv-step-num").innerHTML = completo ? ico("check") : String(n);
      btn.setAttribute("aria-label", "Paso " + n + ": " + NOMBRES_PASO[n] + (completo ? " (completo)" : activo ? " (actual)" : " (pendiente)"));
    });
    $("#stepper-mobile-texto").textContent = "Paso " + S.paso + " de 3 · " + NOMBRES_PASO[S.paso];
    $("#stepper-mobile-barra").style.width = (S.paso / 3 * 100) + "%";
  }

  /* ---------------------------------------------------------
     Campos: pintar y leer
     --------------------------------------------------------- */
  function pintarCampos() {
    $$("[data-campo]").forEach(function (el) {
      var v = leerRuta(S.datos, el.getAttribute("data-campo"));
      if (el.type === "radio") el.checked = v === el.value;
      else if (el.type === "checkbox") el.checked = !!v;
      else el.value = v == null ? "" : v;
    });
    $$("[data-carga]").forEach(function (c) { pintarCarga(c.getAttribute("data-carga")); });
    Object.keys(FILAS).forEach(pintarFilas);
    pintarArca();
    pintarPaso2();
  }

  function pintarArca() {
    $("#arca-si").hidden = S.datos.arca.pv !== "si";
    $("#arca-no").hidden = S.datos.arca.pv !== "no";
  }

  function alCambiarCampo(e) {
    var el = e.target;
    if (el.hasAttribute && el.hasAttribute("data-fila")) { alCambiarFila(el); return; }
    if (!el.hasAttribute || !el.hasAttribute("data-campo")) return;
    var ruta = el.getAttribute("data-campo");
    if (el.type === "radio") { if (!el.checked) return; escribirRuta(S.datos, ruta, el.value); }
    else if (el.type === "checkbox") {
      var clave = ruta.split(".")[1];
      if (!el.checked && ruta.indexOf("importar.") === 0 && (S.archivos["importacion_" + clave] || S.cargas["importacion_" + clave])) {
        el.checked = true;
        toast("Para quitar esta opción, primero eliminá el archivo que subiste.");
        return;
      }
      escribirRuta(S.datos, ruta, el.checked);
      if (el.checked && ruta.indexOf("importar.") === 0) abrirAcordeon(clave, true);
    }
    else escribirRuta(S.datos, ruta, el.value);
    if (S.tocados[ruta]) validarCampo(ruta);
    if (ruta.indexOf("inicio.") === 0 || ruta.indexOf("importar.") === 0 || ruta.indexOf("usuarios.") === 0 || ruta.indexOf("listas.") === 0) pintarPaso2();
    if (ruta === "inicio.modo") ocultarError($("#modo-error"));
    if (ruta === "admin.email") pintarSugerenciaAdmin();
    if (ruta === "usuarios.quiere") { ocultarError($("#usuarios-error")); if (el.value === "si" && !S.datos.usuarios.lista.length && !S.editando) abrirEditor("nuevo"); }
    if (ruta === "arca.pv") { ocultarError($("#arca-pv-error")); pintarArca(); if (el.value === "si" && !S.datos.arca.puntos.length) agregarFila("arca.puntos", true); }
    if (ruta === "listas.quiere") { ocultarError($("#listas-error")); pintarPaso2(); if (el.value === "si" && !S.datos.listas.lista.length) agregarFila("listas.lista", true); }
    marcarCambio();
  }

  /* ---------------------------------------------------------
     Validaciones
     --------------------------------------------------------- */
  var RE_EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
  var RE_USUARIO = /^[a-z0-9][a-z0-9._-]{2,39}$/;

  var VALIDADORES = {
    "empresa.nombre": function (v) { return v.trim().length < 2 ? "Ingresá el nombre o la razón social de tu empresa." : ""; },
    "empresa.habilitacion": function (v) { return !v.trim() ? "Ingresá tu número de recargador o habilitación." : ""; },
    "admin.usuario": function (v) {
      v = v.trim();
      if (!v) return "Elegí un nombre de usuario para el administrador.";
      if (!RE_USUARIO.test(v)) return "Usá entre 3 y 40 caracteres: letras minúsculas, números, punto o guion, sin espacios.";
      return "";
    },
    "admin.email": function (v) { v = v.trim(); return !v ? "Ingresá el correo electrónico principal." : !RE_EMAIL.test(v) ? "Revisá el correo: debería tener el formato nombre@empresa.com.ar." : ""; }
  };

  // Plan Plus: información fiscal
  var VALIDADORES_PLUS = {
    "empresa.cuit": function (v) { return !v.trim() ? "Ingresá el CUIT de la empresa." : !cuitValido(v) ? "Revisá el CUIT: son 11 números (podés escribirlo con guiones)." : ""; },
    "empresa.iva": function (v) { return !v ? "Elegí la condición frente al IVA." : ""; },
    "empresa.iibb": function (v) { return !v.trim() ? "Ingresá el número de Ingresos Brutos." : ""; },
    "empresa.inicio_actividades": function (v) {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(v)) return "Ingresá la fecha de inicio de actividades.";
      return v > new Date().toISOString().slice(0, 10) ? "La fecha no puede ser posterior a hoy." : "";
    },
    "empresa.domicilio_fiscal": function (v) { return !v.trim() ? "Ingresá el domicilio fiscal." : ""; }
  };

  function validadores() {
    if (!esPlus()) return VALIDADORES;
    var todos = {};
    [VALIDADORES, VALIDADORES_PLUS].forEach(function (m) { Object.keys(m).forEach(function (k) { todos[k] = m[k]; }); });
    return todos;
  }

  function cuitValido(v) {
    var n = String(v || "").replace(/[\s-]/g, "");
    if (!/^\d{11}$/.test(n)) return false;
    var pesos = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2], suma = 0;
    for (var i = 0; i < 10; i++) suma += +n[i] * pesos[i];
    var dv = 11 - suma % 11;
    if (dv === 11) dv = 0;
    return dv !== 10 && dv === +n[10];
  }

  function inputDe(ruta) { return $('[data-campo="' + ruta + '"]'); }

  function validarCampo(ruta, mostrar) {
    if (ruta.indexOf("numeracion.") === 0) { return validarNumeracionTipo(ruta.split(".")[1], mostrar !== false); }
    var fn = validadores()[ruta]; if (!fn) return true;
    var msg = fn(String(leerRuta(S.datos, ruta) || ""));
    var el = inputDe(ruta);
    if (mostrar !== false && el) { var er = document.getElementById(el.id + "-error"); if (msg) mostrarErrorCampo(el, er, msg); else ocultarErrorCampo(el, er); }
    return !msg;
  }

  function digitos(v) { return /^\d+$/.test(v); }

  function erroresNumeracion(clave) {
    var n = S.datos.numeracion[clave], e = {};
    ["inicio", "fin", "actual"].forEach(function (c) {
      var v = String(n[c] || "").trim();
      if (!v) e[c] = "Obligatorio";
      else if (!digitos(v)) e[c] = "Solo números";
    });
    if (n.prefijo && !/^[A-Za-z0-9-]{1,10}$/.test(n.prefijo.trim())) e.prefijo = "Letras, números o guion";
    if (!e.inicio && !e.fin && BigInt(n.inicio) > BigInt(n.fin)) e.fin = "Debe ser mayor o igual que el inicio";
    if (!e.inicio && !e.fin && !e.actual && (BigInt(n.actual) < BigInt(n.inicio) || BigInt(n.actual) > BigInt(n.fin))) e.actual = "Tiene que estar entre el inicio y el fin";
    return e;
  }

  function validarNumeracionTipo(clave, mostrar) {
    var e = erroresNumeracion(clave);
    if (mostrar) ["prefijo", "inicio", "fin", "actual"].forEach(function (c) {
      var ruta = "numeracion." + clave + "." + c;
      if (!S.tocados[ruta] && !S.tocados["*"]) return;
      var el = inputDe(ruta), er = document.getElementById(el.id + "-error");
      if (e[c]) mostrarErrorCampo(el, er, e[c]); else ocultarErrorCampo(el, er);
    });
    return !Object.keys(e).length;
  }

  function pasoValido(n) {
    if (n === 1) {
      var v = validadores();
      return Object.keys(v).every(function (r) { return !v[r](String(leerRuta(S.datos, r) || "")); })
        && P.numeracion.tipos.every(function (t) { return !Object.keys(erroresNumeracion(t.clave)).length; })
        && (!esPlus() || !erroresArca().length);
    }
    if (n === 2) {
      var d = S.datos;
      if (!d.inicio.modo || !d.usuarios.quiere) return false;
      if (d.usuarios.quiere === "si" && !hayUsuarios()) return false;
      if (esPlus() && (erroresListas().length || erroresFilas("almacenes.lista").length || faltaClientes().length)) return false;
      return true;
    }
    return true;
  }

  function validarPaso1() {
    S.tocados["*"] = true;
    var primero = null;
    Object.keys(validadores()).forEach(function (r) { if (!validarCampo(r) && !primero) primero = inputDe(r); });
    P.numeracion.tipos.forEach(function (t) {
      if (!validarNumeracionTipo(t.clave, true) && !primero) {
        var e = erroresNumeracion(t.clave);
        primero = inputDe("numeracion." + t.clave + "." + ["prefijo", "inicio", "fin", "actual"].filter(function (c) { return e[c]; })[0]);
      }
    });
    if (esPlus()) {
      var ea = erroresArca();
      if (S.datos.arca.pv !== "si" && S.datos.arca.pv !== "no") mostrarError($("#arca-pv-error"), "Indicá si ya tenés un punto de venta para facturación electrónica.");
      else ocultarError($("#arca-pv-error"));
      var pf = marcarErroresFilas("arca.puntos");
      primero = primero || (ea.length && (pf || $('[name="arca-pv"]'))) || null;
    }
    if (primero) { primero.focus(); return false; }
    return true;
  }

  function validarPaso2() {
    var d = S.datos, primero = null;
    if (hayCargasActivas()) { toast("Esperá a que termine de subirse el archivo."); return false; }
    if (!d.inicio.modo) { mostrarError($("#modo-error"), "Elegí cómo querés empezar."); primero = primero || $('[name="modo"]'); }
    if (S.editando) { mostrarError($("#usuarios-error"), "Guardá o cancelá el usuario que estás editando."); primero = primero || $("#editor-usuario input"); }
    else if (!d.usuarios.quiere) { mostrarError($("#usuarios-error"), "Indicá si querés agregar más usuarios."); primero = primero || $('[name="usuarios-quiere"]'); }
    else if (d.usuarios.quiere === "si" && !hayUsuarios()) { mostrarError($("#usuarios-error"), "Agregá al menos un usuario, adjuntá la planilla de usuarios o elegí «Utilizar únicamente la cuenta principal»."); primero = primero || $("#btn-agregar-usuario"); }
    if (esPlus()) {
      var fc = faltaClientes();
      if (fc.length) { toast("La planilla de " + fc[0].toLowerCase() + " necesita también la planilla de clientes."); primero = primero || $('[data-importacion="clientes"] .bv-acordeon-btn'); }
      var el = erroresListas();
      if (d.listas.quiere === "si" && !d.listas.lista.length) mostrarError($("#listas-error"), "Agregá al menos una lista de precios o elegí «No, uso solo la lista general».");
      else ocultarError($("#listas-error"));
      var pl = marcarErroresFilas("listas.lista");
      if (el.length) primero = primero || pl || $("#listas-panel [data-agregar-fila]");
      var pa = marcarErroresFilas("almacenes.lista");
      primero = primero || pa;
    }
    if (primero) { primero.focus(); return false; }
    return true;
  }

  function mostrarErrorCampo(el, er, msg) { if (el) el.setAttribute("aria-invalid", "true"); if (er) { er.textContent = msg; er.hidden = false; } }
  function ocultarErrorCampo(el, er) { if (el) el.removeAttribute("aria-invalid"); if (er) { er.textContent = ""; er.hidden = true; } }
  function mostrarError(er, msg) { er.innerHTML = ico("alerta") + "<span>" + esc(msg) + "</span>"; er.hidden = false; }
  function ocultarError(er) { er.hidden = true; er.textContent = ""; }

  /* ---------------------------------------------------------
     Numeración (filas en desktop, tarjetas en mobile)
     --------------------------------------------------------- */
  var ACTUAL = P.numeracion.actual[P.numeracion.significadoActual] || P.numeracion.actual.pendiente;
  P.numeracion.ayudas.actual = ACTUAL.ayuda;
  var COLUMNAS = [
    { c: "prefijo", t: "Prefijo", ph: "Opcional", max: 10, modo: "text" },
    { c: "inicio", t: "Número de inicio", ph: "000001", max: 20, modo: "numeric" },
    { c: "fin", t: "Número de fin", ph: "005000", max: 20, modo: "numeric" },
    { c: "actual", t: ACTUAL.etiqueta, ph: "000125", max: 20, modo: "numeric" }
  ];

  function tip(id, texto) {
    return '<button type="button" class="bv-tip" aria-expanded="false" aria-controls="' + id + '" aria-label="Ayuda">' + ico("ayuda") + '</button>' +
      '<span class="bv-tip-texto" id="' + id + '" role="tooltip" hidden>' + esc(texto) + "</span>";
  }

  function construirNumeracion() {
    var h = '<div class="bv-num-cab" aria-hidden="true"><span>Tipo</span>';
    COLUMNAS.forEach(function (col) { h += "<span>" + col.t + (col.c === "prefijo" ? "" : ' <span class="bv-req">*</span>') + tip("tip-cab-" + col.c, P.numeracion.ayudas[col.c]) + "</span>"; });
    h += "</div>";
    P.numeracion.tipos.forEach(function (t) {
      h += '<div class="bv-num-fila" role="group" aria-labelledby="num-' + t.clave + '-tit"><span class="bv-num-tipo" id="num-' + t.clave + '-tit"><strong>' + esc(t.nombre) + "</strong></span>";
      COLUMNAS.forEach(function (col) {
        var id = "num-" + t.clave + "-" + col.c;
        h += '<div class="bv-campo bv-num-campo"><span class="bv-num-label"><label for="' + id + '">' + col.t + (col.c === "prefijo" ? ' <span class="bv-opcional-txt">(opcional)</span>' : ' <span class="bv-req" aria-hidden="true">*</span>') + "</label>" + tip("tip-" + id, P.numeracion.ayudas[col.c]) + "</span>" +
          '<input class="bv-input bv-input-num" id="' + id + '" data-campo="numeracion.' + t.clave + "." + col.c + '" type="text" inputmode="' + col.modo + '" autocomplete="off" spellcheck="false" maxlength="' + col.max + '" placeholder="' + col.ph + '" aria-describedby="' + id + '-error"' + (col.c !== "prefijo" ? " required" : "") + ">" +
          '<p class="bv-error" id="' + id + '-error" hidden></p></div>';
      });
      h += "</div>";
    });
    $("#numeracion").innerHTML = h;
    var nota = document.createElement("p");
    nota.className = "bv-nota bv-nota-num";
    nota.innerHTML = ico("info") + "<span>" + ACTUAL.aclaracion + "</span>";
    $("#numeracion").after(nota);
  }

  /* ---------------------------------------------------------
     Paso 2: importaciones y usuarios
     --------------------------------------------------------- */
  function construirImportaciones() {
    var h = "", grupos = [];
    P.importaciones.forEach(function (i) { if (grupos.indexOf(i.grupo) < 0) grupos.push(i.grupo); });
    grupos.forEach(function (g) {
      h += '<div class="bv-imp-grupo" data-grupo="' + esc(g || "") + '">' +
        (g ? '<h3 class="bv-imp-grupo-tit" data-solo-plan="plus" hidden>' + esc(P.gruposImportacion[g] || g) + "</h3>" : "");
      P.importaciones.filter(function (i) { return i.grupo === g; }).forEach(function (i) { h += acordeonImportacion(i); });
      h += "</div>";
    });
    $("#importaciones").innerHTML = h;
    // Planilla opcional de usuarios (paso 2, «Agregar más usuarios»)
    $("#planilla-usuarios").hidden = !P.planillaUsuarios;
    $("#planilla-usuarios-descarga").setAttribute("data-planilla", P.planillaUsuarios || "");
    pintarPlanillas();
  }

  function acordeonImportacion(i) {
      var cid = "acc-" + i.clave;
      return '<div class="bv-acordeon" data-importacion="' + i.clave + '"' + (i.planes ? ' data-planes="' + i.planes.join(" ") + '"' : "") + '>' +
        '<div class="bv-acordeon-cab">' +
        '<label class="bv-check"><input type="checkbox" data-campo="importar.' + i.clave + '"><span class="bv-check-caja" aria-hidden="true">' + ico("check") + '</span><span class="bv-sr">Importar ' + esc(i.titulo) + "</span></label>" +
        '<button type="button" class="bv-acordeon-btn" aria-expanded="false" aria-controls="' + cid + '">' +
        '<span class="bv-ico-caja">' + ico(i.icono) + "</span>" +
        '<span class="bv-acordeon-tit"><strong>' + esc(i.titulo) + "</strong><small>" + esc(i.descripcion) + "</small></span>" +
        '<span class="bv-estado" data-estado-importacion></span>' +
        '<span class="bv-acordeon-chevron">' + ico("chevron") + "</span></button></div>" +
        '<div class="bv-acordeon-cuerpo" id="' + cid + '" hidden>' +
        (i.ayuda ? '<p class="bv-ayuda-campo">' + esc(i.ayuda) + "</p>" : "") +
        (i.requiere ? '<p class="bv-aviso bv-aviso-dep" data-aviso-requiere hidden>' + ico("info") + "<span>" + esc(i.avisoRequiere) + ' <button type="button" class="bv-link" data-seleccionar="' + i.requiere + '">Seleccionar también ' + esc(tituloImportacion(i.requiere)) + "</button></span></p>" : "") +
        '<div class="bv-acordeon-acciones" data-planilla="' + esc(i.planilla || "") + '"></div>' +
        '<span class="bv-label">' + esc(i.subir) + "</span>" +
        '<div class="bv-carga" data-carga="importacion_' + i.clave + '" data-tipo="planilla" data-importacion-carga="' + i.clave + '"></div>' +
        "</div></div>";
  }

  // Las planillas modelo disponibles las informa el servidor (archivos presentes en /bienvenida/planillas/)
  function planillaDisponible(nombre) { return !!nombre && (S.planillas || E.planillas || []).indexOf(nombre) >= 0; }

  function pintarPlanillas() {
    $$("[data-planilla]").forEach(function (el) {
      var n = el.getAttribute("data-planilla");
      el.innerHTML = planillaDisponible(n)
        ? '<a class="bv-btn bv-btn-secundario bv-btn-chico" href="/bienvenida/planillas/' + encodeURIComponent(n) + '" download>' + ico("descargar") + "<span>Descargar planilla modelo</span></a>"
        : '<button class="bv-btn bv-btn-secundario bv-btn-chico" type="button" disabled title="Las planillas modelo se publicarán en breve">' + ico("descargar") + "<span>Planilla modelo en preparación</span></button>";
    });
  }

  function tituloImportacion(clave) { var i = P.importaciones.filter(function (x) { return x.clave === clave; })[0]; return i ? i.titulo : clave; }

  function abrirAcordeon(clave, abrir) {
    var a = $('[data-importacion="' + clave + '"]');
    var b = a.querySelector(".bv-acordeon-btn");
    var abierto = abrir === undefined ? b.getAttribute("aria-expanded") !== "true" : abrir;
    b.setAttribute("aria-expanded", String(abierto));
    a.querySelector(".bv-acordeon-cuerpo").hidden = !abierto;
    a.classList.toggle("is-abierto", abierto);
  }

  function estadoImportacion(clave) {
    var campo = "importacion_" + clave, c = S.cargas[campo];
    if (c && c.estado === "cargando") return ["cargando", "Cargando"];
    if (c && c.estado === "error") return ["error", "Error"];
    if (S.archivos[campo]) return ["adjunto", "Archivo adjunto"];
    if (S.datos.importar[clave]) return ["pendiente", "Pendiente de carga"];
    return ["vacio", "Sin seleccionar"];
  }

  function pintarPaso2() {
    var d = S.datos;
    $("#seccion-importar").hidden = d.inicio.modo !== "importar";
    P.importaciones.forEach(function (i) {
      var a = $('[data-importacion="' + i.clave + '"]'), e = estadoImportacion(i.clave);
      a.hidden = !enPlan(i);
      var badge = a.querySelector("[data-estado-importacion]");
      badge.className = "bv-estado bv-estado-" + e[0];
      badge.textContent = e[1];
      a.classList.toggle("is-seleccionado", !!d.importar[i.clave]);
      var av = a.querySelector("[data-aviso-requiere]");
      if (av) av.hidden = !(d.importar[i.clave] && !d.importar[i.requiere]);
    });
    $("#usuarios-panel").hidden = d.usuarios.quiere !== "si";
    if (esPlus()) {
      $("#listas-panel").hidden = d.listas.quiere !== "si";
      // Si manda la planilla de almacenes y stock, no se le piden los almacenes dos veces
      var conPlanilla = d.inicio.modo === "importar" && (d.importar.almacenes || !!S.archivos.importacion_almacenes);
      $("#almacenes-planilla").hidden = !conPlanilla;
      $("#almacenes-ayuda").hidden = conPlanilla;
      $('[data-agregar-fila="almacenes.lista"]').hidden = conPlanilla;
    }
    pintarUsuarios();
    if (S.paso) pintarStepper();
  }

  function hayUsuarios() { return S.datos.usuarios.lista.length > 0 || !!S.archivos.planilla_usuarios; }

  function clientesImportados() { return S.datos.inicio.modo === "importar" && !!S.datos.importar[P.importacionClientes]; }

  function iniciales(u) { return ((u.nombre || "").charAt(0) + (u.apellido || "").charAt(0)).toUpperCase() || "?"; }

  function pintarUsuarios() {
    var lista = S.datos.usuarios.lista, h = "";
    lista.forEach(function (u) {
      if (S.editando === u.id) { h += '<li class="bv-usuario-editando" data-id="' + esc(u.id) + '"></li>'; return; }
      var externo = u.tipo === "externo";
      var chips = '<span class="bv-chip">' + (externo ? "Externo" : "Interno") + "</span>" +
        (u.rol ? '<span class="bv-chip">' + esc(u.rol) + "</span>" : "") +
        "";
      if (externo) chips += u.cliente && clientesImportados() ? '<span class="bv-chip">Código de cliente: ' + esc(u.cliente) + "</span>" : '<span class="bv-chip bv-chip-ambar">Alta pendiente del cliente</span>';
      h += '<li class="bv-usuario" data-id="' + esc(u.id) + '"><span class="bv-avatar" aria-hidden="true">' + esc(iniciales(u)) + "</span>" +
        '<span class="bv-usuario-info"><strong>' + esc(u.nombre + " " + u.apellido) + "</strong><small>" + esc(u.usuario) + " · " + esc(u.email) + '</small><span class="bv-chips">' + chips + "</span></span>" +
        '<span class="bv-usuario-acciones"><button type="button" class="bv-btn-icono" data-editar-usuario="' + esc(u.id) + '" title="Editar">' + ico("lapiz") + '<span class="bv-sr">Editar a ' + esc(u.nombre) + "</span></button>" +
        '<button type="button" class="bv-btn-icono bv-btn-icono-peligro" data-eliminar-usuario="' + esc(u.id) + '" title="Eliminar">' + ico("basura") + '<span class="bv-sr">Eliminar a ' + esc(u.nombre) + "</span></button></span></li>";
    });
    $("#lista-usuarios").innerHTML = h;
    $("#btn-agregar-usuario").hidden = !!S.editando;
    var lugar = S.editando && S.editando !== "nuevo" ? $('.bv-usuario-editando[data-id="' + S.editando + '"]') : $("#editor-usuario-lugar");
    var ed = $("#editor-usuario");
    if (S.editando && lugar && ed) lugar.appendChild(ed);
    if (!S.editando) $("#editor-usuario-lugar").innerHTML = "";
  }

  function abrirEditor(id) {
    var u = id === "nuevo" ? { id: "nuevo", tipo: "interno", usuario: "", nombre: "", apellido: "", email: "", rol: "", admin: "no", cliente: "" }
      : JSON.parse(JSON.stringify(S.datos.usuarios.lista.filter(function (x) { return x.id === id; })[0]));
    S.editando = id;
    ocultarError($("#usuarios-error"));
    var opciones = '<option value="">Elegí un rol</option>' + P.rolesInternos.map(function (r) { return '<option' + (u.rol === r ? " selected" : "") + ">" + esc(r) + "</option>"; }).join("");
    var f = document.createElement("div");
    f.className = "bv-editor";
    f.id = "editor-usuario";
    f.setAttribute("role", "group");
    f.setAttribute("aria-label", id === "nuevo" ? "Nuevo usuario" : "Editar usuario");
    f.innerHTML =
      '<p class="bv-editor-tit">' + (id === "nuevo" ? "Nuevo usuario" : "Editar usuario") + "</p>" +
      '<div class="bv-campo"><span class="bv-label" id="ed-tipo-l">Tipo de usuario <span class="bv-req" aria-hidden="true">*</span></span>' +
      '<div class="bv-segmentado" role="radiogroup" aria-labelledby="ed-tipo-l">' +
      '<label><input type="radio" name="ed-tipo" value="interno"' + (u.tipo !== "externo" ? " checked" : "") + "><span>Interno</span></label>" +
      '<label><input type="radio" name="ed-tipo" value="externo"' + (u.tipo === "externo" ? " checked" : "") + "><span>Externo</span></label></div>" +
      '<p class="bv-ayuda-campo" id="ed-tipo-ayuda"></p></div>' +
      '<div class="bv-grid-2">' +
      campoEd("ed-nombre", "Nombre", u.nombre, "text", "given-name") +
      campoEd("ed-apellido", "Apellido", u.apellido, "text", "family-name") +
      campoEd("ed-usuario", "Nombre de usuario", u.usuario, "text", "off", "nombre.apellido") +
      campoEd("ed-email", "Correo electrónico", u.email, "email", "email", "nombre@empresa.com.ar") +
      '<div class="bv-campo" data-solo="interno"><label for="ed-rol">Rol <span class="bv-req" aria-hidden="true">*</span></label><select class="bv-input" id="ed-rol" aria-describedby="ed-rol-error">' + opciones + '</select><p class="bv-error" id="ed-rol-error" hidden></p></div>' +
      "</div>" +
      '<div data-solo="externo">' +
      '<p class="bv-chico bv-muted">Rol: ' + esc(P.rolExterno) + ". Los usuarios externos no pueden ser administradores de la empresa.</p>" +
      '<div class="bv-campo" id="ed-cliente-campo"><label for="ed-cliente">Código de cliente <span class="bv-req" aria-hidden="true">*</span></label>' +
      '<input class="bv-input" id="ed-cliente" type="text" maxlength="40" value="' + esc(u.cliente) + '" autocomplete="off" spellcheck="false" aria-describedby="ed-cliente-ayuda ed-cliente-error">' +
      '<p class="bv-ayuda-campo" id="ed-cliente-ayuda">El código del cliente tal como figura en la planilla de clientes (por ejemplo, C001).</p><p class="bv-error" id="ed-cliente-error" hidden></p></div>' +
      '<p class="bv-aviso" id="ed-cliente-dep">' + ico("info") + "<span>Para dar acceso a un cliente, primero tiene que estar cargado en GEMA. Como no vas a importar la planilla de clientes, guardamos este usuario y completamos su alta más adelante, cuando el cliente esté registrado.</span></p>" +
      "</div>" +
      '<div class="bv-editor-acciones"><button type="button" class="bv-btn bv-btn-texto" data-editor="cancelar">Cancelar</button><button type="button" class="bv-btn bv-btn-primario" data-editor="guardar">' + ico("check") + "<span>Guardar usuario</span></button></div>";
    $("#editor-usuario") && $("#editor-usuario").remove();
    $("#editor-usuario-lugar").appendChild(f);
    pintarUsuarios();
    actualizarEditorTipo();
    $("#ed-nombre").focus();
  }

  function campoEd(id, label, valor, tipo, auto, ph) {
    return '<div class="bv-campo"><label for="' + id + '">' + label + ' <span class="bv-req" aria-hidden="true">*</span></label>' +
      '<input class="bv-input" id="' + id + '" type="' + tipo + '" value="' + esc(valor) + '" autocomplete="' + auto + '"' + (ph ? ' placeholder="' + ph + '"' : "") +
      (id === "ed-usuario" ? ' autocapitalize="none" spellcheck="false"' : "") + ' maxlength="150" aria-describedby="' + id + '-error"><p class="bv-error" id="' + id + '-error" hidden></p></div>';
  }

  function tipoEditor() { var r = $('[name="ed-tipo"]:checked'); return r ? r.value : "interno"; }

  function actualizarEditorTipo() {
    var t = tipoEditor();
    $$("#editor-usuario [data-solo]").forEach(function (el) { el.hidden = el.getAttribute("data-solo") !== t; });
    $("#ed-tipo-ayuda").textContent = t === "externo" ? P.textoExterno : P.textoInterno;
    var importa = clientesImportados();
    $("#ed-cliente-campo").hidden = !importa;
    $("#ed-cliente-dep").hidden = importa;
  }

  function guardarEditor() {
    var t = tipoEditor(), errores = 0, primero = null;
    function chequear(id, msg) {
      var el = $("#" + id), er = $("#" + id + "-error");
      if (msg) { mostrarErrorCampo(el, er, msg); errores++; primero = primero || el; } else ocultarErrorCampo(el, er);
    }
    var v = function (id) { return $("#" + id).value.trim(); };
    var usuario = v("ed-usuario").toLowerCase();
    var repetido = usuario && (usuario === S.datos.admin.usuario.trim() || S.datos.usuarios.lista.some(function (u) { return u.id !== S.editando && u.usuario === usuario; }));
    chequear("ed-nombre", v("ed-nombre") ? "" : "Ingresá el nombre.");
    chequear("ed-apellido", v("ed-apellido") ? "" : "Ingresá el apellido.");
    chequear("ed-usuario", !usuario ? "Elegí un nombre de usuario." : !RE_USUARIO.test(usuario) ? "Letras minúsculas, números, punto o guion, sin espacios (3 a 40 caracteres)." : repetido ? "Ese nombre de usuario ya está en uso." : "");
    chequear("ed-email", !v("ed-email") ? "Ingresá el correo electrónico." : !RE_EMAIL.test(v("ed-email")) ? "Revisá el formato del correo." : "");
    if (t === "interno") chequear("ed-rol", v("ed-rol") ? "" : "Elegí un rol.");
    if (t === "externo" && clientesImportados()) chequear("ed-cliente", v("ed-cliente") ? "" : "Indicá el código del cliente.");
    if (errores) { primero.focus(); return; }
    var u = {
      id: S.editando === "nuevo" ? "u" + Date.now().toString(36) : S.editando,
      tipo: t, usuario: usuario, nombre: v("ed-nombre"), apellido: v("ed-apellido"), email: v("ed-email"),
      rol: t === "externo" ? P.rolExterno : v("ed-rol"),
      admin: t === "interno" && v("ed-rol") === P.rolAdmin ? "si" : "no",
      cliente: t === "externo" && clientesImportados() ? v("ed-cliente") : "",
      clientePendiente: t === "externo" && !clientesImportados()
    };
    var lista = S.datos.usuarios.lista, i = lista.map(function (x) { return x.id; }).indexOf(u.id);
    if (i >= 0) lista[i] = u; else lista.push(u);
    cerrarEditor();
    marcarCambio(); guardar();
    var card = $('.bv-usuario[data-id="' + u.id + '"] [data-editar-usuario]');
    if (card) card.focus();
  }

  function cerrarEditor() {
    S.editando = null;
    var ed = $("#editor-usuario"); if (ed) ed.remove();
    ocultarError($("#usuarios-error"));
    pintarPaso2();
  }

  function eliminarUsuario(id) {
    var lista = S.datos.usuarios.lista, i = lista.map(function (x) { return x.id; }).indexOf(id);
    if (i < 0) return;
    var quitado = lista.splice(i, 1)[0];
    pintarPaso2(); marcarCambio(); guardar();
    $("#btn-agregar-usuario").focus();
    toast("Eliminaste a " + quitado.nombre + " " + quitado.apellido + ".", "Deshacer", function () { lista.splice(i, 0, quitado); pintarPaso2(); marcarCambio(); guardar(); });
  }

  /* ---------------------------------------------------------
     Plan Plus · filas editables: puntos de venta, listas de precios y almacenes
     (en desktop, una fila por registro con encabezado; en mobile, tarjetas)
     --------------------------------------------------------- */
  var SINO = [["si", "Sí"], ["no", "No"]];
  var FILAS = {
    "arca.puntos": { nombre: "punto de venta", un: "un", columnas: [
      { k: "numero", t: "Número de punto de venta", ph: "0002", max: 5, modo: "numeric", req: true },
      { k: "nombre", t: "Nombre o uso", ph: "Taller, Mostrador…", max: 60, req: true },
      { k: "factura_ot", t: "¿Factura órdenes de trabajo?", opciones: SINO, req: true }] },
    "listas.lista": { nombre: "lista de precios", un: "una", columnas: [
      { k: "nombre", t: "Nombre de la lista", ph: "Mayorista", max: 60, req: true },
      { k: "tipo", t: "Tipo de ajuste", opciones: [["recargo", "Recargo"], ["descuento", "Descuento"]], req: true },
      { k: "porcentaje", t: "Porcentaje sobre la lista general", ph: "10", max: 7, modo: "decimal", sufijo: "%", req: true }] },
    "almacenes.lista": { nombre: "almacén", un: "un", columnas: [
      { k: "nombre", t: "Almacén o depósito", ph: "Depósito central", max: 80, req: true },
      { k: "ubicacion", t: "Ubicación", ph: "Dirección o referencia", max: 150 },
      { k: "principal", t: "¿Es el principal?", opciones: SINO, req: true }] }
  };
  S.filasTocadas = {};

  function filasDe(ruta) { return leerRuta(S.datos, ruta) || []; }

  function erroresFila(ruta, f, lista) {
    var e = {}, def = FILAS[ruta];
    def.columnas.forEach(function (c) { if (c.req && !String(f[c.k] || "").trim()) e[c.k] = c.opciones ? "Elegí una opción" : "Obligatorio"; });
    if (ruta === "arca.puntos" && !e.numero) {
      var n = String(f.numero).trim();
      if (!/^\d{1,5}$/.test(n) || +n === 0) e.numero = "Hasta 5 números";
      else if (lista.some(function (o) { return o !== f && +String(o.numero).trim() === +n; })) e.numero = "Está repetido";
    }
    if (ruta === "listas.lista" && !e.porcentaje) {
      var p = String(f.porcentaje).trim();
      if (!/^\d{1,4}([.,]\d{1,2})?$/.test(p) || parseFloat(p.replace(",", ".")) <= 0) e.porcentaje = "Un número mayor que 0";
    }
    return e;
  }

  function erroresFilas(ruta) {
    var lista = filasDe(ruta), out = [];
    lista.forEach(function (f, i) { var e = erroresFila(ruta, f, lista); if (Object.keys(e).length) out.push({ i: i, e: e }); });
    return out;
  }

  function erroresArca() {
    var a = S.datos.arca;
    if (a.pv !== "si" && a.pv !== "no") return ["pv"];
    if (a.pv === "si") return a.puntos.length ? erroresFilas("arca.puntos") : ["sin puntos"];
    return [];
  }

  function erroresListas() {
    var l = S.datos.listas;
    if (l.quiere !== "si") return [];
    return l.lista.length ? erroresFilas("listas.lista") : ["sin listas"];
  }

  // Saldos iniciales y matafuegos necesitan la planilla de clientes (Plan Plus)
  function faltaClientes() {
    if (S.datos.inicio.modo !== "importar" || S.archivos["importacion_" + P.importacionClientes]) return [];
    return P.importaciones.filter(function (i) { return enPlan(i) && i.requiere === P.importacionClientes && S.archivos["importacion_" + i.clave]; })
      .map(function (i) { return i.titulo; });
  }

  function idFila(ruta, i, k) { return "f-" + ruta.replace(/\./g, "-") + "-" + i + "-" + k; }

  function pintarFilas(ruta) {
    var cont = $('[data-filas="' + ruta + '"]'); if (!cont) return;
    var def = FILAS[ruta], lista = filasDe(ruta), h = "";
    if (lista.length) {
      h += '<div class="bv-fila bv-fila-cab" aria-hidden="true">' + def.columnas.map(function (c) {
        return "<span>" + esc(c.t) + (c.req ? ' <span class="bv-req">*</span>' : "") + "</span>";
      }).join("") + "<span></span></div>";
    }
    lista.forEach(function (f, i) {
      h += '<div class="bv-fila" role="group" aria-label="' + esc(def.nombre.charAt(0).toUpperCase() + def.nombre.slice(1)) + " " + (i + 1) + '">';
      def.columnas.forEach(function (c) {
        var id = idFila(ruta, i, c.k), v = f[c.k] == null ? "" : String(f[c.k]);
        h += '<div class="bv-campo bv-fila-campo"><label class="bv-fila-label" for="' + id + '">' + esc(c.t) + (c.req ? ' <span class="bv-req" aria-hidden="true">*</span>' : ' <span class="bv-opcional-txt">(opcional)</span>') + "</label>";
        var attrs = ' id="' + id + '" data-fila="' + ruta + '" data-i="' + i + '" data-k="' + c.k + '" aria-describedby="' + id + '-error"';
        if (c.opciones) {
          h += '<select class="bv-input"' + attrs + '><option value="">Elegí</option>' + c.opciones.map(function (o) {
            return '<option value="' + o[0] + '"' + (v === o[0] ? " selected" : "") + ">" + esc(o[1]) + "</option>";
          }).join("") + "</select>";
        } else {
          var input = '<input class="bv-input' + (c.modo === "numeric" ? " bv-input-num" : "") + '" type="text"' + attrs + ' value="' + esc(v) + '" maxlength="' + c.max + '"' +
            (c.ph ? ' placeholder="' + esc(c.ph) + '"' : "") + (c.modo ? ' inputmode="' + c.modo + '"' : "") + ' autocomplete="off">';
          h += c.sufijo ? '<span class="bv-input-sufijo">' + input + '<span aria-hidden="true">' + esc(c.sufijo) + "</span></span>" : input;
        }
        h += '<p class="bv-error" id="' + id + '-error" hidden></p></div>';
      });
      h += '<button type="button" class="bv-btn-icono bv-btn-icono-peligro bv-fila-quitar" data-quitar-fila="' + ruta + '" data-i="' + i + '" title="Quitar">' + ico("basura") +
        '<span class="bv-sr">Quitar ' + esc(def.nombre) + " " + (i + 1) + "</span></button></div>";
    });
    cont.innerHTML = h;
    if (S.filasTocadas[ruta]) marcarErroresFilas(ruta, true);
  }

  // Muestra los errores de las filas; devuelve el primer campo con error
  function marcarErroresFilas(ruta, sinTocar) {
    if (!sinTocar) S.filasTocadas[ruta] = true;
    var lista = filasDe(ruta), primero = null;
    lista.forEach(function (f, i) {
      var e = erroresFila(ruta, f, lista);
      FILAS[ruta].columnas.forEach(function (c) {
        var el = document.getElementById(idFila(ruta, i, c.k)), er = document.getElementById(idFila(ruta, i, c.k) + "-error");
        if (!el) return;
        if (e[c.k]) { mostrarErrorCampo(el, er, e[c.k]); primero = primero || el; } else ocultarErrorCampo(el, er);
      });
    });
    return primero;
  }

  function agregarFila(ruta, sinFoco) {
    var nueva = { id: "f" + Date.now().toString(36) };
    FILAS[ruta].columnas.forEach(function (c) { nueva[c.k] = ""; });
    filasDe(ruta).push(nueva);
    pintarFilas(ruta);
    marcarCambio();
    if (!sinFoco) { var el = document.getElementById(idFila(ruta, filasDe(ruta).length - 1, FILAS[ruta].columnas[0].k)); if (el) el.focus(); }
  }

  function quitarFila(ruta, i) {
    var lista = filasDe(ruta), quitada = lista.splice(i, 1)[0];
    pintarFilas(ruta); pintarPaso2(); marcarCambio(); guardar();
    var btn = $('[data-agregar-fila="' + ruta + '"]'); if (btn && !btn.hidden) btn.focus();
    toast("Quitaste " + FILAS[ruta].un + " " + FILAS[ruta].nombre + ".", "Deshacer", function () { lista.splice(i, 0, quitada); pintarFilas(ruta); pintarPaso2(); marcarCambio(); guardar(); });
  }

  function alCambiarFila(el) {
    var ruta = el.getAttribute("data-fila"), f = filasDe(ruta)[+el.getAttribute("data-i")];
    if (!f) return;
    f[el.getAttribute("data-k")] = el.value;
    if (S.filasTocadas[ruta]) marcarErroresFilas(ruta, true);
    marcarCambio();
  }

  /* ---------------------------------------------------------
     Carga de archivos (logo y planillas)
     --------------------------------------------------------- */
  function iniciarCarga(cont) {
    var campo = cont.getAttribute("data-carga"), tipo = cont.getAttribute("data-tipo");
    var reglas = P.archivos[tipo];
    cont.appendChild(document.getElementById("tpl-carga").content.cloneNode(true));
    var input = cont.querySelector("input[type=file]");
    input.accept = reglas.extensiones.map(function (e) { return "." + e; }).join(",");
    input.id = "archivo-" + campo;
    cont.querySelector(".bv-carga-formatos").textContent = reglas.extensiones.map(function (e) { return e.toUpperCase(); }).join(", ") + " · hasta " + reglas.maxMB + " MB";
    var zona = cont.querySelector(".bv-carga-vacio");
    zona.setAttribute("aria-label", "Seleccionar archivo" + (tipo === "logo" ? " del logo" : " de " + tituloImportacion(campo.replace("importacion_", ""))));
    zona.addEventListener("click", function () { input.click(); });
    zona.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); input.click(); } });
    input.addEventListener("change", function () { if (input.files[0]) elegirArchivo(campo, input.files[0]); input.value = ""; });
    var caja = cont.querySelector(".bv-carga-caja");
    ["dragenter", "dragover"].forEach(function (ev) { caja.addEventListener(ev, function (e) { e.preventDefault(); caja.classList.add("is-arrastrando"); }); });
    ["dragleave", "drop"].forEach(function (ev) { caja.addEventListener(ev, function (e) { e.preventDefault(); if (ev === "dragleave" && caja.contains(e.relatedTarget)) return; caja.classList.remove("is-arrastrando"); }); });
    caja.addEventListener("drop", function (e) { var f = e.dataTransfer.files[0]; if (f) elegirArchivo(campo, f); });
    cont.addEventListener("click", function (e) {
      var b = e.target.closest("[data-carga-accion]"); if (!b) return;
      var a = b.getAttribute("data-carga-accion");
      if (a === "reemplazar") input.click();
      if (a === "eliminar") eliminarArchivo(campo);
      if (a === "reintentar" && S.cargas[campo] && S.cargas[campo].archivo) subir(campo, S.cargas[campo].archivo);
    });
    pintarCarga(campo);
  }

  function elegirArchivo(campo, archivo) {
    var cont = $('[data-carga="' + campo + '"]'), reglas = P.archivos[cont.getAttribute("data-tipo")];
    var ext = (archivo.name.split(".").pop() || "").toLowerCase();
    var error = reglas.extensiones.indexOf(ext) < 0 ? "Ese formato no es válido. Subí un archivo " + reglas.extensiones.map(function (e) { return e.toUpperCase(); }).join(", ") + "."
      : archivo.size > reglas.maxMB * 1024 * 1024 ? "El archivo pesa " + tamano(archivo.size) + ". El máximo permitido es " + reglas.maxMB + " MB."
      : archivo.size === 0 ? "El archivo está vacío." : "";
    if (error) { S.cargas[campo] = { estado: "error", archivo: null, nombre: archivo.name, tamano: archivo.size, error: error }; pintarCarga(campo); return; }
    var imp = cont.getAttribute("data-importacion-carga");
    if (imp && !S.datos.importar[imp]) { S.datos.importar[imp] = true; pintarCampos(); marcarCambio(); }
    subir(campo, archivo);
  }

  function subir(campo, archivo) {
    var previo = S.cargas[campo];
    if (previo && previo.peticion) previo.peticion.cancelar();
    var c = S.cargas[campo] = { estado: "cargando", archivo: archivo, nombre: archivo.name, tamano: archivo.size, progreso: 0 };
    if (/^image\//.test(archivo.type)) c.vista = URL.createObjectURL(archivo);
    pintarCarga(campo);
    c.peticion = S.api.subirArchivo(campo, archivo, function (p) { c.progreso = p; pintarProgreso(campo); });
    c.peticion.then(function (r) {
      if (S.cargas[campo] !== c) return;
      S.archivos[campo] = r.archivo;
      if (c.vista) S.archivos[campo].vistaLocal = c.vista;
      delete S.cargas[campo];
      pintarCarga(campo);
      if (campo === "planilla_usuarios") ocultarError($("#usuarios-error"));
      S.actualizado = r.actualizado || S.actualizado;
      if (!S.g.sucio && !S.g.enVuelo) indicador("ok");
    }, function (err) {
      if (S.cargas[campo] !== c || err.tipo === "cancelada") return;
      c.estado = "error"; c.peticion = null;
      c.error = err.tipo === "red" ? "Se cortó la conexión durante la carga. Revisá tu conexión y reintentá."
        : err.tipo === "sesion" ? "Tu sesión venció. Volvé a ingresar con tu correo y subilo de nuevo."
        : (err.datos.mensaje || "No pudimos subir el archivo. Intentá de nuevo.");
      pintarCarga(campo);
      if (err.tipo === "sesion") sesionVencida();
      if (err.tipo === "conflicto" && err.datos.estado === "enviada") mostrarEnviada();
    });
  }

  function eliminarArchivo(campo) {
    var c = S.cargas[campo];
    if (c && c.estado === "cargando") { c.peticion && c.peticion.cancelar(); delete S.cargas[campo]; pintarCarga(campo); return; }
    if (c && c.estado === "error") { delete S.cargas[campo]; pintarCarga(campo); if (!S.archivos[campo]) return; }
    if (!S.archivos[campo]) return;
    var cont = $('[data-carga="' + campo + '"]');
    cont.querySelector(".bv-carga-caja").classList.add("is-ocupado");
    S.api.eliminarArchivo(campo).then(function () {
      delete S.archivos[campo];
      cont.querySelector(".bv-carga-caja").classList.remove("is-ocupado");
      pintarCarga(campo);
      cont.querySelector(".bv-carga-vacio").focus();
    }, function (err) {
      cont.querySelector(".bv-carga-caja").classList.remove("is-ocupado");
      if (err.tipo === "sesion") { sesionVencida(); return; }
      toast(err.tipo === "red" ? "No pudimos eliminar el archivo: revisá tu conexión." : "No pudimos eliminar el archivo. Intentá de nuevo.");
    });
  }

  function actualizarFormatos() {
    $$("[data-carga]").forEach(function (cont) {
      var reglas = P.archivos[cont.getAttribute("data-tipo")], f = cont.querySelector(".bv-carga-formatos");
      if (f) f.textContent = reglas.extensiones.map(function (e) { return e.toUpperCase(); }).join(", ") + " · hasta " + reglas.maxMB + " MB";
    });
  }

  function pintarCarga(campo) {
    var cont = $('[data-carga="' + campo + '"]'); if (!cont) return;
    var caja = cont.querySelector(".bv-carga-caja"), c = S.cargas[campo], a = S.archivos[campo];
    var estado = c ? c.estado : a ? "adjunto" : "vacio";
    caja.setAttribute("data-estado", estado);
    var nombre = c ? c.nombre : a ? a.nombre : "", tam = c ? c.tamano : a ? a.tamano : 0;
    cont.querySelector(".bv-carga-nombre").textContent = nombre;
    var det = cont.querySelector(".bv-carga-detalle");
    det.innerHTML = estado === "cargando" ? tamano(tam) + " · Subiendo… 0%" : estado === "adjunto" ? tamano(tam) + ' · <span class="bv-ok-txt">' + ico("check") + "Archivo adjunto</span>" : estado === "error" && tam ? tamano(tam) : "";
    var err = cont.querySelector(".bv-error");
    if (estado === "error") { err.innerHTML = ico("alerta") + "<span>" + esc(c.error) + "</span>"; err.hidden = false; } else { err.hidden = true; err.textContent = ""; }
    cont.querySelector('[data-carga-accion="reintentar"]').hidden = !(estado === "error" && c.archivo);
    var reemplazar = cont.querySelector('[data-carga-accion="reemplazar"]');
    reemplazar.hidden = estado !== "adjunto";
    reemplazar.title = "Reemplazar (" + cont.querySelector(".bv-carga-formatos").textContent + ")";
    var ayuda = $('[data-ayuda-carga="' + campo + '"]');
    if (ayuda) ayuda.hidden = estado === "adjunto" || estado === "cargando";
    var elim = cont.querySelector('[data-carga-accion="eliminar"]');
    elim.querySelector(".bv-sr").textContent = estado === "cargando" ? "Cancelar carga" : "Eliminar archivo";
    elim.title = estado === "cargando" ? "Cancelar" : "Eliminar";
    var prev = cont.querySelector(".bv-carga-preview");
    var src = (c && c.vista) || (a && (a.vistaLocal || a.url));
    prev.innerHTML = cont.getAttribute("data-tipo") === "logo" && src && estado !== "error" ? '<img src="' + esc(src) + '" alt="Vista previa del logo">' : ico(cont.getAttribute("data-tipo") === "logo" ? "imagen" : "planilla");
    if (estado === "error" && !nombre) caja.setAttribute("data-estado", "vacio-error");
    pintarProgreso(campo);
    if (cont.hasAttribute("data-importacion-carga")) pintarPaso2();
  }

  function pintarProgreso(campo) {
    var cont = $('[data-carga="' + campo + '"]'), c = S.cargas[campo];
    if (!cont || !c || c.estado !== "cargando") return;
    var pct = Math.round((c.progreso || 0) * 100);
    cont.querySelector(".bv-carga-progreso span").style.width = pct + "%";
    cont.querySelector(".bv-carga-detalle").textContent = tamano(c.tamano) + " · Subiendo… " + pct + "%";
  }

  function hayCargasActivas() { return Object.keys(S.cargas).some(function (k) { return S.cargas[k].estado === "cargando"; }); }

  /* ---------------------------------------------------------
     Guardado automático
     --------------------------------------------------------- */
  function marcarCambio() {
    S.g.sucio = true;
    S.g.cambios++;
    if (!S.g.enVuelo && S.g.error !== "red") indicador("pendiente");
    clearTimeout(S.g.timer);
    S.g.timer = setTimeout(guardar, ESPERA_AUTOGUARDADO);
  }

  function guardar(forzar) {
    clearTimeout(S.g.timer);
    if (S.g.enVuelo) { S.g.repetir = true; return S.g.enVuelo; }
    if (!S.g.sucio && !forzar) return Promise.resolve(true);
    var marca = S.g.cambios;
    indicador("guardando");
    var p = S.api.guardar(S.datos, S.paso, S.version, forzar === "forzar").then(function (r) {
      S.g.enVuelo = null;
      S.version = r.version; S.actualizado = r.actualizado; S.g.error = null; S.g.reintento = 0;
      if (S.g.cambios === marca) { S.g.sucio = false; indicador("ok"); }
      else { S.g.timer = setTimeout(guardar, ESPERA_AUTOGUARDADO); indicador("pendiente"); }
      if (S.g.repetir) { S.g.repetir = false; if (S.g.sucio) return guardar(); }
      return true;
    }, function (err) {
      S.g.enVuelo = null; S.g.repetir = false;
      S.g.error = err.tipo;
      if (err.tipo === "red") {
        var espera = REINTENTOS[Math.min(S.g.reintento++, REINTENTOS.length - 1)];
        indicador("red");
        S.g.timer = setTimeout(guardar, espera);
      } else if (err.tipo === "sesion") {
        indicador("error"); sesionVencida();
      } else if (err.tipo === "conflicto" && err.datos.estado === "enviada") {
        S.g.sucio = false; S.solicitud = Object.assign(S.solicitud || {}, { estado: "enviada" }); mostrarEnviada();
      } else if (err.tipo === "conflicto") {
        indicador("error"); mostrarConflicto(err.datos);
      } else {
        indicador("error");
      }
      return false;
    });
    S.g.enVuelo = p;
    return p;
  }

  function indicador(estado) {
    var el = $("#indicador-guardado");
    var t = {
      pendiente: [ "", "Cambios sin guardar", "" ],
      guardando: [ "guardando", "Guardando cambios…", "" ],
      ok: [ "ok", "Cambios guardados", S.actualizado ? " · " + hora(S.actualizado) : "" ],
      red: [ "red", "Sin conexión. Hay cambios pendientes.", "" ],
      error: [ "error", "No pudimos guardar los cambios.", "" ]
    }[estado];
    var icono = { guardando: '<span class="bv-mini-spinner" aria-hidden="true"></span>', ok: ico("nube-ok"), red: ico("nube-off"), error: ico("alerta"), pendiente: ico("reloj") }[estado];
    el.className = "bv-guardado bv-guardado-" + (t[0] || "pendiente");
    el.innerHTML = icono + '<span class="bv-guardado-texto">' + t[1] + '<span class="bv-solo-desktop">' + t[2] + "</span></span>" +
      (estado === "error" || estado === "red" ? ' <button type="button" class="bv-link" data-reintentar-guardado>Reintentar</button>' : "");
  }

  function sesionVencida() {
    if (S.reanudar) return;
    S.reanudar = true;
    clearTimeout(S.g.timer);
    $("#sesion-pendientes").hidden = !(S.g.sucio || hayCargasActivas());
    $("#email-sesion").value = S.email || "";
    mostrarPantalla("p-sesion");
  }

  function mostrarConflicto(datos) {
    var cont = $("#alerta-flujo");
    cont.innerHTML = '<p class="bv-aviso bv-aviso-conflicto">' + ico("alerta") + "<span><strong>Hay cambios guardados desde otro dispositivo" +
      (datos.actualizado ? " (" + esc(fechaLarga(datos.actualizado)) + ")" : "") + ".</strong> Elegí con qué versión querés seguir.</span></p>" +
      '<div class="bv-acciones-centro"><button type="button" class="bv-btn bv-btn-secundario" data-conflicto="servidor">Usar la versión guardada</button>' +
      '<button type="button" class="bv-btn bv-btn-primario" data-conflicto="mia">Conservar mis cambios</button></div>';
    cont.hidden = false;
    cont.scrollIntoView({ block: "center" });
  }

  function resolverConflicto(opcion) {
    var cont = $("#alerta-flujo");
    if (opcion === "mia") { cont.hidden = true; S.g.sucio = true; guardar("forzar"); return; }
    S.api.sesion().then(function (d) {
      cont.hidden = true;
      aplicarSesion(d);
      indicador("ok");
      irPaso(S.paso, { sinGuardar: true });
    }, function () { toast("No pudimos traer la versión guardada. Revisá tu conexión."); });
  }

  function guardarYSalir(btn) {
    if (hayCargasActivas()) { toast("Esperá a que termine de subirse el archivo antes de salir."); return; }
    ocupado(btn, true, "Guardando…");
    S.g.sucio = true;
    guardar().then(function (ok) {
      ocupado(btn, false);
      if (!ok) { toast(S.g.error === "red" ? "No pudimos guardar: revisá tu conexión. Tus datos siguen en esta pantalla." : "No pudimos guardar. Intentá de nuevo."); return; }
      S.api.cerrarSesion().catch(function () {});
      S.g.sucio = false;
      document.body.classList.add("is-enviado");  // nada pendiente: no avisar al salir de la página
      mostrarPantalla("p-salida");
    });
  }

  /* ---------------------------------------------------------
     Paso 3: resumen y envío
     --------------------------------------------------------- */
  /* Resumen de revisión: un único contenedor con secciones (lectura de arriba hacia abajo).
     Solo se destacan los estados que piden una acción (planillas pendientes de carga). */
  function seccionResumen(titulo, icono, paso, foco, cuerpo, extraClase) {
    return '<section class="bv-rs' + (extraClase ? " " + extraClase : "") + '"><header class="bv-rs-cab"><h2>' + ico(icono) + "<span>" + esc(titulo) + "</span></h2>" +
      '<button type="button" class="bv-btn-editar" data-editar-paso="' + paso + '" data-editar-foco="' + foco + '">' + ico("lapiz") + '<span>Editar</span><span class="bv-sr"> ' + esc(titulo) + "</span></button></header>" + cuerpo + "</section>";
  }

  function filas(lista) {
    return '<dl class="bv-rs-dl">' + lista.map(function (f) {
      return "<div><dt>" + esc(f[0]) + "</dt><dd>" + (f[2] ? f[1] : esc(f[1] || "—")) + "</dd></div>";
    }).join("") + "</dl>";
  }

  function pintarResumen() {
    var d = S.datos, h = "";
    var logo = S.archivos.logo, src = logo && (logo.vistaLocal || logo.url);
    var logoHtml = logo
      ? '<span class="bv-rs-logo">' + (src ? '<img src="' + esc(src) + '" alt="">' : ico("imagen")) + "<span>" + esc(logo.nombre) + "</span></span>"
      : '<span class="bv-rs-muted">Sin logo</span>';
    h += seccionResumen("Datos de la empresa", "empresa", 1, "#bloque-empresa",
      filas([["Razón social", d.empresa.nombre], ["N.º de recargador", d.empresa.habilitacion], ["Logo", logoHtml, true]]));
    if (esPlus()) {
      var fi = d.empresa.inicio_actividades.split("-");
      h += seccionResumen("Información fiscal", "fiscal", 1, "#bloque-fiscal",
        filas([["CUIT", d.empresa.cuit], ["Condición frente al IVA", d.empresa.iva], ["Ingresos Brutos", d.empresa.iibb],
          ["Domicilio fiscal", d.empresa.domicilio_fiscal], ["Inicio de actividades", fi.length === 3 ? fi[2] + "/" + fi[1] + "/" + fi[0] : ""]]));
    }

    var tabla = '<div class="bv-rs-tabla" role="table" aria-label="Numeración de obleas y tarjetas">' +
      '<div class="bv-rs-tr bv-rs-th" role="row"><span role="columnheader">Tipo</span><span role="columnheader">Prefijo</span><span role="columnheader">Inicio</span><span role="columnheader">Fin</span><span role="columnheader">' + esc(ACTUAL.corta || ACTUAL.etiqueta) + "</span></div>" +
      P.numeracion.tipos.map(function (t) {
        var n = d.numeracion[t.clave];
        return '<div class="bv-rs-tr" role="row"><span role="rowheader" class="bv-rs-tipo">' + esc(t.nombre) + "</span>" +
          '<span role="cell" data-col="Prefijo">' + esc(n.prefijo || "—") + "</span>" +
          '<span role="cell" data-col="Inicio" class="bv-num">' + esc(n.inicio) + "</span>" +
          '<span role="cell" data-col="Fin" class="bv-num">' + esc(n.fin) + "</span>" +
          '<span role="cell" data-col="' + esc(ACTUAL.corta || ACTUAL.etiqueta) + '" class="bv-num bv-rs-actual">' + esc(n.actual) + "</span></div>";
      }).join("") + "</div>";
    h += seccionResumen("Numeración de obleas y tarjetas", "ticket", 1, "#bloque-numeracion", tabla);

    h += seccionResumen("Administrador principal", "admin", 1, "#bloque-admin",
      filas([["Usuario", d.admin.usuario], ["Correo electrónico", d.admin.email]]));
    if (esPlus()) h += seccionResumen("Facturación electrónica", "factura", 1, "#bloque-arca", resumenArca());

    var modalidad = d.inicio.modo === "importar" ? "Importar mis datos" : "Empezar desde cero";
    var filasCarga = [["Modalidad", modalidad]];
    if (d.inicio.modo === "importar") {
      var sel = P.importaciones.filter(function (i) { return enPlan(i) && d.importar[i.clave]; });
      var lista = !sel.length ? '<span class="bv-rs-atencion">' + ico("alerta") + "Ninguna planilla seleccionada</span>"
        : '<ul class="bv-rs-lista">' + sel.map(function (i) {
          var a = S.archivos["importacion_" + i.clave];
          return "<li><span>" + (esPlus() && i.grupo ? '<small class="bv-rs-muted">' + esc(P.gruposImportacion[i.grupo]) + " › </small>" : "") + esc(i.titulo) + "</span>" + (a
            ? '<span class="bv-rs-archivo">' + ico("check") + esc(a.nombre) + "</span>"
            : '<span class="bv-rs-atencion">' + ico("alerta") + "Pendiente de carga</span>") + "</li>";
        }).join("") + "</ul>";
      filasCarga.push(["Planillas", lista, true]);
    }
    var pu = d.usuarios.quiere === "si" ? S.archivos.planilla_usuarios : null;
    var conLista = d.usuarios.quiere === "si" && d.usuarios.lista.length;
    var usuarios = !conLista && !pu ? "Solo administrador principal"
      : '<ul class="bv-rs-lista">' + (conLista ? d.usuarios.lista.map(function (u) {
        var det = u.tipo === "externo" ? "Externo · " + esc(P.rolExterno) + (u.clientePendiente ? " · alta del cliente pendiente" : " · código " + esc(u.cliente))
          : "Interno · " + esc(u.rol);
        return "<li><span>" + esc(u.nombre + " " + u.apellido) + ' <small class="bv-rs-muted">' + esc(u.usuario) + '</small></span><small class="bv-rs-muted">' + det + "</small></li>";
      }).join("") : "") +
      (pu ? '<li><span>Planilla de usuarios</span><span class="bv-rs-archivo">' + ico("check") + esc(pu.nombre) + "</span></li>" : "") + "</ul>";
    if (!esPlus()) {
      filasCarga.push(["Usuarios adicionales", usuarios, conLista || !!pu]);
      h += seccionResumen("Carga inicial", "importar", 2, "#grupo-modo", filas(filasCarga));
    } else {
      h += seccionResumen("Carga inicial", "importar", 2, "#grupo-modo", filas(filasCarga));
      h += seccionResumen("Listas de precios adicionales", "precio", 2, "#bloque-listas", resumenTabla("listas.lista",
        d.listas.quiere === "si" ? d.listas.lista.map(function (l) { return [l.nombre, l.tipo === "descuento" ? "Descuento" : "Recargo", String(l.porcentaje).replace(".", ",") + " %"]; }) : null,
        ["Lista", "Ajuste", "Porcentaje"], d.listas.quiere === "no" ? "No, solo la lista general" : "Sin listas adicionales"));
      var conPlanilla = d.inicio.modo === "importar" && (d.importar.almacenes || !!S.archivos.importacion_almacenes);
      h += seccionResumen("Almacenes y depósitos", "deposito", 2, "#bloque-almacenes", resumenTabla("almacenes.lista",
        d.almacenes.lista.map(function (a) { return [a.nombre, a.ubicacion || "—", a.principal === "si" ? "Sí" : "No"]; }),
        ["Almacén", "Ubicación", "Principal"], conPlanilla ? "Incluidos en la planilla Almacenes y stock inicial" : "Sin almacenes cargados"));
      h += seccionResumen("Usuarios adicionales", "usuarios", 2, "#seccion-usuarios", conLista || pu ? usuarios : '<p class="bv-rs-muted bv-rs-vacio">Solo administrador principal</p>');
    }

    $("#resumen").innerHTML = h;
    abrirObservaciones(!!String(d.observaciones || "").trim(), true);
  }

  function resumenArca() {
    var a = S.datos.arca, h = filas([["Punto de venta por web service", a.pv === "si" ? "Sí, ya tengo" : a.pv === "no" ? "No, necesito ayuda para configurarlo" : ""]]);
    if (a.pv === "si" && a.puntos.length) {
      h += '<div class="bv-rs-tabla bv-rs-tabla-3" role="table" aria-label="Puntos de venta">' +
        '<div class="bv-rs-tr bv-rs-th" role="row"><span role="columnheader">Punto de venta</span><span role="columnheader">Nombre o uso</span><span role="columnheader">¿Factura órdenes de trabajo?</span></div>' +
        a.puntos.map(function (p) {
          return '<div class="bv-rs-tr" role="row"><span role="rowheader" class="bv-num bv-rs-tipo">' + esc(p.numero) + '</span><span role="cell" data-col="Nombre o uso">' + esc(p.nombre) +
            '</span><span role="cell" data-col="¿Factura OT?">' + (p.factura_ot === "si" ? "Sí" : "No") + "</span></div>";
        }).join("") + "</div>";
    }
    h += '<p class="bv-rs-pendiente">' + ico("reloj") + "<span><strong>Certificado digital:</strong> pendiente. Lo coordinamos con vos después del envío; la facturación electrónica se habilita cuando esté autorizado.</span></p>";
    return h;
  }

  function resumenTabla(ruta, filasT, cab, vacio) {
    if (!filasT || !filasT.length) return '<p class="bv-rs-muted bv-rs-vacio">' + esc(vacio) + "</p>";
    return '<div class="bv-rs-tabla bv-rs-tabla-3" role="table">' +
      '<div class="bv-rs-tr bv-rs-th" role="row">' + cab.map(function (c) { return '<span role="columnheader">' + esc(c) + "</span>"; }).join("") + "</div>" +
      filasT.map(function (f) {
        return '<div class="bv-rs-tr" role="row"><span role="rowheader" class="bv-rs-tipo">' + esc(f[0]) + "</span>" +
          f.slice(1).map(function (v, i) { return '<span role="cell" data-col="' + esc(cab[i + 1]) + '">' + esc(v) + "</span>"; }).join("") + "</div>";
      }).join("") + "</div>";
  }

  function abrirObservaciones(abrir, sinFoco) {
    var btn = $("#btn-observaciones"), panel = $("#obs-panel");
    panel.hidden = !abrir;
    btn.hidden = abrir;
    btn.setAttribute("aria-expanded", String(abrir));
    if (abrir && !sinFoco) $("#observaciones").focus();
  }

  function enviar(e) {
    e.preventDefault();
    if (S.enviando) return;
    var er = $("#envio-error");
    ocultarError(er);
    if (!pasoValido(1) || !pasoValido(2)) { irPaso(!pasoValido(1) ? 1 : 2); return; }
    if (hayCargasActivas()) { mostrarError(er, "Esperá a que terminen de subirse los archivos."); return; }
    var btn = $("#btn-enviar");
    S.enviando = true;
    ocupado(btn, true, "Enviando…");
    S.g.sucio = true;
    guardar().then(function (ok) {
      if (!ok) throw { tipo: S.g.error || "servidor", datos: {} };
      return S.api.enviar(S.version);
    }).then(function (r) {
      // Se muestra recién con la confirmación del servidor (y una sola vez: el servidor no duplica envíos)
      S.enviando = false;
      S.g.sucio = false; clearTimeout(S.g.timer);
      ocupado(btn, false);
      S.solicitud = Object.assign(S.solicitud || {}, { estado: "enviada", referencia: r.referencia });
      $("#exito-referencia").textContent = r.referencia || "";
      mostrarPantalla("p-exito");
      document.body.classList.add("is-enviado");
    }).catch(function (err) {
      S.enviando = false;
      ocupado(btn, false);
      if (err.tipo === "sesion") { sesionVencida(); return; }
      if (err.tipo === "conflicto" && err.status) { mostrarConflicto(err.datos || {}); return; }
      if (err.tipo === "conflicto") return;
      var lista = err.datos && err.datos.errores;
      if (lista && lista.length) {
        er.innerHTML = ico("alerta") + "<span>" + esc(err.datos.mensaje) + "<br>" + lista.map(esc).join("<br>") + "</span>";
        er.hidden = false;
        return;
      }
      mostrarError(er, err.tipo === "red" ? "No pudimos enviar la información porque se cortó la conexión. Tus datos siguen guardados: intentá de nuevo en unos segundos."
        : (err.datos && err.datos.mensaje) || "No pudimos enviar la información. Intentá de nuevo o escribinos por WhatsApp.");
    });
  }

  /* ---------------------------------------------------------
     Utilidades de interfaz
     --------------------------------------------------------- */
  function ocupado(btn, si, texto) {
    if (si) {
      btn.disabled = true; btn.setAttribute("aria-busy", "true");
      if (texto) { btn.dataset.html = btn.innerHTML; btn.innerHTML = '<span class="bv-mini-spinner" aria-hidden="true"></span><span>' + esc(texto) + "</span>"; }
    } else {
      btn.disabled = false; btn.removeAttribute("aria-busy");
      if (btn.dataset.html) { btn.innerHTML = btn.dataset.html; delete btn.dataset.html; }
    }
  }

  var toastTimer;
  function toast(msg, accionTexto, accion) {
    var t = $("#toast");
    t.innerHTML = "<span>" + esc(msg) + "</span>" + (accionTexto ? ' <button type="button" class="bv-link bv-link-claro">' + esc(accionTexto) + "</button>" : "");
    if (accionTexto) t.querySelector("button").addEventListener("click", function () { accion(); t.hidden = true; });
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.hidden = true; }, accionTexto ? 8000 : 5000);
  }

  function cerrarTips(excepto) {
    $$(".bv-tip[aria-expanded=true]").forEach(function (b) { if (b !== excepto) { b.setAttribute("aria-expanded", "false"); document.getElementById(b.getAttribute("aria-controls")).hidden = true; } });
  }

  /* ---------------------------------------------------------
     Eventos
     --------------------------------------------------------- */
  function enlazarEventos() {
    var alerta = document.createElement("div");
    alerta.id = "alerta-flujo"; alerta.className = "bv-alerta-flujo"; alerta.hidden = true; alerta.setAttribute("role", "alert");
    $(".bv-flujo").insertBefore(alerta, $(".bv-flujo").children[1]);

    $$("[data-form-acceso]").forEach(function (f) { f.addEventListener("submit", alPedirAcceso); });
    $("#btn-acceder").addEventListener("click", acceder);
    $("#btn-reenviar-enlace").addEventListener("click", function () { pedirEnlace(S.email, this, $("#correo-error")); });
    $("#btn-cambiar-email").addEventListener("click", function () {
      clearInterval(esperaTimer);
      $("#email-acceso").value = S.email || "";
      mostrarPantalla("p-bienvenida", { sinFoco: true });
      $("#email-acceso").focus();
      $("#email-acceso").select();
    });
    $("#btn-continuar-config").addEventListener("click", function () { mostrarPantalla("p-flujo"); irPaso(S.paso, { sinGuardar: true }); });

    var flujo = $("#p-flujo");
    flujo.addEventListener("input", alCambiarCampo);
    flujo.addEventListener("change", function (e) { if (e.target.type === "radio" || e.target.type === "checkbox" || e.target.tagName === "SELECT" || e.target.type === "date") alCambiarCampo(e); });
    flujo.addEventListener("focusout", function (e) {
      var r = e.target.getAttribute && e.target.getAttribute("data-campo");
      if (r && (validadores()[r] || r.indexOf("numeracion.") === 0) && String(e.target.value).trim()) { S.tocados[r] = true; validarCampo(r); }
    });

    $("#paso-1").addEventListener("submit", function (e) {
      e.preventDefault();
      if (!validarPaso1()) return;
      irPaso(S.desdeResumen && pasoValido(2) ? 3 : 2);
    });
    $("#paso-2").addEventListener("submit", function (e) { e.preventDefault(); if (validarPaso2()) irPaso(3); });
    $("#paso-3").addEventListener("submit", enviar);

    document.addEventListener("click", function (e) {
      var t = e.target.closest("button, a"); if (!t) { cerrarTips(); return; }
      if (t.matches("[data-ir-paso]")) irPaso(+t.getAttribute("data-ir-paso"), { desdeResumen: false });
      else if (t.matches('[data-accion="volver"]')) irPaso(S.paso - 1, { desdeResumen: false });
      else if (t.matches("#btn-observaciones")) abrirObservaciones(true);
      else if (t.matches('[data-accion="guardar-salir"]')) guardarYSalir(t);
      else if (t.matches(".bv-acordeon-btn")) abrirAcordeon(t.closest("[data-importacion]").getAttribute("data-importacion"));
      else if (t.matches("[data-seleccionar]")) { var k = t.getAttribute("data-seleccionar"); S.datos.importar[k] = true; pintarCampos(); abrirAcordeon(k, true); marcarCambio(); $('[data-campo="importar.' + k + '"]').focus(); }
      else if (t.matches("[data-agregar-fila]")) agregarFila(t.getAttribute("data-agregar-fila"));
      else if (t.matches("[data-quitar-fila]")) quitarFila(t.getAttribute("data-quitar-fila"), +t.getAttribute("data-i"));
      else if (t.matches("#btn-agregar-usuario")) abrirEditor("nuevo");
      else if (t.matches("[data-editar-usuario]")) abrirEditor(t.getAttribute("data-editar-usuario"));
      else if (t.matches("[data-eliminar-usuario]")) eliminarUsuario(t.getAttribute("data-eliminar-usuario"));
      else if (t.matches('[data-editor="guardar"]')) guardarEditor();
      else if (t.matches('[data-editor="cancelar"]')) { var id = S.editando; cerrarEditor(); if (id === "nuevo" && !S.datos.usuarios.lista.length) $("#btn-agregar-usuario").focus(); }
      else if (t.matches("[data-editar-paso]")) irPaso(+t.getAttribute("data-editar-paso"), { foco: t.getAttribute("data-editar-foco"), desdeResumen: true });
      else if (t.matches("[data-reintentar-guardado]")) { S.g.reintento = 0; S.g.sucio = true; guardar(); }
      else if (t.matches("[data-conflicto]")) resolverConflicto(t.getAttribute("data-conflicto"));
      if (t.matches(".bv-tip")) {
        var abierto = t.getAttribute("aria-expanded") === "true";
        cerrarTips(t);
        t.setAttribute("aria-expanded", String(!abierto));
        document.getElementById(t.getAttribute("aria-controls")).hidden = abierto;
      } else cerrarTips();
    });
    document.addEventListener("change", function (e) { if (e.target.name === "ed-tipo") actualizarEditorTipo(); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") cerrarTips();
      if (e.key === "Enter" && e.target.closest && e.target.closest("#editor-usuario") && e.target.tagName === "INPUT") { e.preventDefault(); guardarEditor(); }
    });

    window.addEventListener("online", function () { if (S.g.error === "red") { S.g.reintento = 0; guardar(); } });
    window.addEventListener("offline", function () { if (!$("#p-flujo").hidden) indicador("red"); });
    // Si la persona cambia de pestaña o minimiza con cambios pendientes, se guardan en ese momento
    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState === "hidden" && S.g.sucio && !S.g.enVuelo && S.api && !$("#p-flujo").hidden) guardar();
    });
    window.addEventListener("beforeunload", function (e) {
      if ((S.g.sucio || S.g.enVuelo || hayCargasActivas()) && !document.body.classList.contains("is-enviado")) { e.preventDefault(); e.returnValue = ""; }
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar); else iniciar();
})();
