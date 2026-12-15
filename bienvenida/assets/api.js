/* =========================================================
   Bienvenida · cliente de la API (GENEOS Web Admin)
   - La sesión viaja en una cookie HttpOnly del servidor de la bienvenida (credentials: "include").
     El navegador no guarda datos de la solicitud (ni localStorage ni sessionStorage).
   - Los pedidos que cambian datos llevan X-Requested-With: el servidor solo los acepta de las webs autorizadas.
   - Los tokens van en el cuerpo del pedido, nunca en la dirección.
   ========================================================= */
(function () {
  "use strict";

  function ApiError(tipo, status, datos) {
    this.name = "ApiError";
    this.tipo = tipo;          // "red" | "sesion" | "conflicto" | "validacion" | "no_encontrada" | "servidor" | "cancelada"
    this.status = status || 0;
    this.datos = datos || {};
    this.message = (datos && datos.mensaje) || tipo;
  }
  ApiError.prototype = Object.create(Error.prototype);

  function tipoPorStatus(status) {
    if (status === 401) return "sesion";
    if (status === 404 || status === 410) return "no_encontrada";
    if (status === 409) return "conflicto";
    if (status === 400 || status === 413 || status === 415 || status === 422 || status === 429) return "validacion";
    return "servidor";
  }

  function crear(base) {
    var raiz = base.replace(/\/?$/, "/");

    function cabeceras(extra) {
      var h = { "Accept": "application/json", "X-Requested-With": "fetch" };
      for (var k in extra) h[k] = extra[k];
      return h;
    }

    function leer(res) {
      return res.text().then(function (t) {
        var d = {};
        try { d = t ? JSON.parse(t) : {}; } catch (e) { d = {}; }
        if (!res.ok) throw new ApiError(tipoPorStatus(res.status), res.status, d);
        return d;
      });
    }

    function pedir(metodo, ruta, cuerpo) {
      var init = { method: metodo, credentials: "include", cache: "no-store", headers: cabeceras(cuerpo !== undefined ? { "Content-Type": "application/json" } : {}) };
      if (cuerpo !== undefined) init.body = JSON.stringify(cuerpo);
      return fetch(raiz + ruta, init).then(leer, function () { throw new ApiError("red", 0); });
    }

    return {
      ApiError: ApiError,
      pedirAcceso: function (email, plan) { return pedir("POST", "acceso/", { email: email, plan: plan }); },
      validarAcceso: function (token) { return pedir("POST", "acceso/validar/", { token: token }); },
      demo: function (plan) { return pedir("POST", "demo/", { plan: plan }); },
      sesion: function () { return pedir("GET", "sesion/"); },
      cerrarSesion: function () { return pedir("DELETE", "sesion/"); },
      guardar: function (datos, paso, version, forzar) {
        return pedir("PUT", "borrador/", { datos: datos, paso: paso, version: version, forzar: !!forzar });
      },
      enviar: function (version) { return pedir("POST", "enviar/", { version: version }); },
      eliminarArchivo: function (campo) { return pedir("DELETE", "archivos/" + encodeURIComponent(campo) + "/"); },

      // Subida con progreso (XMLHttpRequest). Cuerpo binario; el nombre va en una cabecera.
      subirArchivo: function (campo, archivo, alProgresar) {
        var xhr = new XMLHttpRequest();
        var promesa = new Promise(function (ok, mal) {
          xhr.open("PUT", raiz + "archivos/" + encodeURIComponent(campo) + "/");
          xhr.withCredentials = true;
          var h = cabeceras({ "Content-Type": archivo.type || "application/octet-stream", "X-Archivo-Nombre": encodeURIComponent(archivo.name) });
          for (var k in h) xhr.setRequestHeader(k, h[k]);
          xhr.upload.onprogress = function (e) { if (e.lengthComputable && alProgresar) alProgresar(e.loaded / e.total); };
          xhr.onload = function () {
            var d = {};
            try { d = JSON.parse(xhr.responseText || "{}"); } catch (e) { d = {}; }
            if (xhr.status >= 200 && xhr.status < 300) ok(d);
            else mal(new ApiError(tipoPorStatus(xhr.status), xhr.status, d));
          };
          xhr.onerror = function () { mal(new ApiError("red", 0)); };
          xhr.onabort = function () { mal(new ApiError("cancelada", 0)); };
          xhr.send(archivo);
        });
        promesa.cancelar = function () { xhr.abort(); };
        return promesa;
      }
    };
  }

  window.BienvenidaApi = { crear: crear, ApiError: ApiError };
})();
