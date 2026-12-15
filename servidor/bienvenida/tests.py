"""Tests del circuito de bienvenida: acceso por correo, sesión, borrador, archivos, envío, avisos, ZIP y limpieza."""
import io
import json
import os
import re
import shutil
import tempfile
import zipfile
from datetime import timedelta
from unittest import mock

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from .models import Enlace, Sesion, Solicitud

ORIGEN = "http://localhost:8000"
API = "/api/bienvenida/gema/"
ENTORNO = {"BIENVENIDA_DESTINATARIOS": "implementaciones@geneos.com.ar,info@geneos.com.ar", "BIENVENIDA_REENVIO_SEGUNDOS": "60",
           "BIENVENIDA_URL_SITIO": "https://gema.geneos.com.ar"}


def png(w=40, h=20):
    b = io.BytesIO()
    Image.new("RGBA", (w, h), (20, 85, 160, 255)).save(b, "PNG")
    return b.getvalue()


def xlsx():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("xl/workbook.xml", "<workbook/>")
    return b.getvalue()


def datos_completos(**extra):
    d = {
        "empresa": {"nombre": "Matafuegos Tandil SRL", "habilitacion": "REC-1234"},
        "numeracion": {"veh": {"prefijo": "V", "inicio": "000001", "fin": "005000", "actual": "000125"},
                       "dom": {"prefijo": "D", "inicio": "000001", "fin": "003000", "actual": "000087"}},
        "admin": {"usuario": "admin.tandil", "email": "admin@matafuegostandil.com.ar"},
        "inicio": {"modo": "importar"},
        "importar": {"clientes": True, "matafuegos": True, "rubros": False, "productos": False},
        "usuarios": {"quiere": "si", "lista": [
            {"id": "u1", "tipo": "interno", "usuario": "laura.gomez", "nombre": "Laura", "apellido": "Gómez", "email": "laura@matafuegostandil.com.ar", "rol": "Operador", "admin": "no"},
            {"id": "u2", "tipo": "externo", "usuario": "pedro.ruiz", "nombre": "Pedro", "apellido": "Ruiz", "email": "pedro@transporteruiz.com.ar", "rol": "Cliente final", "admin": "no", "cliente": "C001"}]},
        "observaciones": "Trabajamos de lunes a sábado.",
        "progreso": {"pasoMax": 3},
    }
    d.update(extra)
    return d


class Base(TestCase):
    """Utilidades comunes (sin tests propios)."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        p = mock.patch.dict(os.environ, {"BIENVENIDA_ARCHIVOS_DIR": self.dir, "BIENVENIDA_ORIGENES": ORIGEN})
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(shutil.rmtree, self.dir, True)

    # ---------------------------------------------------------------- utilidades
    def pedir(self, metodo, ruta, datos=None, origen=ORIGEN, cabecera=True, **extra):
        h = {"HTTP_ORIGIN": origen} if origen else {}
        if cabecera:
            h["HTTP_X_REQUESTED_WITH"] = "fetch"
        h.update(extra)
        f = getattr(self.client, metodo.lower())
        if datos is None:
            return f(API + ruta, **h)
        return f(API + ruta, data=json.dumps(datos), content_type="application/json", **h)

    def token_del_correo(self, i=-1):
        m = re.search(r"/bienvenida/acceso/#([A-Za-z0-9_-]+)", mail.outbox[i].body)
        return m.group(1)

    def entrar(self, email="taller@ejemplo.com.ar", plan=None):
        r = self.pedir("POST", "acceso/", {"email": email, **({"plan": plan} if plan else {})})
        self.assertEqual(r.status_code, 200, r.content)
        r = self.pedir("POST", "acceso/validar/", {"token": self.token_del_correo()})
        self.assertEqual(r.status_code, 200, r.content)
        return Solicitud.objects.get(email=email)

    def subir(self, campo, contenido, nombre, tipo="application/octet-stream"):
        return self.client.put(API + f"archivos/{campo}/", data=contenido, content_type=tipo, HTTP_ORIGIN=ORIGEN,
                               HTTP_X_REQUESTED_WITH="fetch", HTTP_X_ARCHIVO_NOMBRE=nombre)

    def guardar(self, datos, version, paso=3):
        return self.pedir("PUT", "borrador/", {"datos": datos, "paso": paso, "version": version})



@mock.patch.dict(os.environ, ENTORNO)
class Circuito(Base):
    # ---------------------------------------------------------------- acceso
    def test_pedir_enlace_envia_correo_sin_crear_solicitud(self):
        r = self.pedir("POST", "acceso/", {"email": "Taller@Ejemplo.com.ar"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["minutos"], 30)
        self.assertEqual(len(mail.outbox), 1)
        m = mail.outbox[0]
        self.assertEqual(m.subject, "GEMA | Tu enlace de acceso para configurar tu taller")
        self.assertEqual(m.to, ["taller@ejemplo.com.ar"])
        self.assertIn("https://gema.geneos.com.ar/bienvenida/acceso/#", m.body)
        self.assertIn("text/html", m.alternatives[0][1])
        self.assertIn("Acceder a mi configuración", m.alternatives[0][0])
        self.assertFalse(Solicitud.objects.exists())  # recién al verificar el correo
        e = Enlace.objects.get()
        self.assertNotIn(self.token_del_correo(), e.token_hash)  # solo se guarda el hash
        self.assertEqual(len(e.token_hash), 64)

    def test_correo_invalido_y_limites(self):
        self.assertEqual(self.pedir("POST", "acceso/", {"email": "no-es-correo"}).status_code, 400)
        self.assertEqual(self.pedir("POST", "acceso/", {"email": "a@b.com.ar"}).status_code, 200)
        r = self.pedir("POST", "acceso/", {"email": "a@b.com.ar"})
        self.assertEqual(r.status_code, 429)
        self.assertGreater(r.json()["reenviar_en"], 0)
        with mock.patch.dict(os.environ, {"BIENVENIDA_REENVIO_SEGUNDOS": "0", "BIENVENIDA_ENLACES_POR_HORA": "3"}):
            self.assertEqual(self.pedir("POST", "acceso/", {"email": "a@b.com.ar"}).status_code, 200)
            self.assertEqual(self.pedir("POST", "acceso/", {"email": "a@b.com.ar"}).status_code, 200)
            self.assertEqual(self.pedir("POST", "acceso/", {"email": "a@b.com.ar"}).status_code, 429)

    def test_falla_del_correo_no_deja_enlace(self):
        with mock.patch("bienvenida.correos._enviar", side_effect=OSError("SMTP caído")):
            r = self.pedir("POST", "acceso/", {"email": "a@b.com.ar"})
        self.assertEqual(r.status_code, 503)
        self.assertFalse(Enlace.objects.exists())

    def test_enlace_un_solo_uso_y_vencido(self):
        self.pedir("POST", "acceso/", {"email": "a@b.com.ar"})
        token = self.token_del_correo()
        self.assertEqual(self.pedir("POST", "acceso/validar/", {"token": "inventado"}).json()["motivo"], "invalido")
        r = self.pedir("POST", "acceso/validar/", {"token": token})
        self.assertEqual(r.status_code, 200)
        self.assertIn("gwa_bienvenida", r.cookies)
        self.assertTrue(r.cookies["gwa_bienvenida"]["httponly"])
        self.assertEqual(Solicitud.objects.get().plan, "basico")
        self.assertEqual(self.pedir("POST", "acceso/validar/", {"token": token}).json()["motivo"], "usado")
        with mock.patch.dict(os.environ, {"BIENVENIDA_REENVIO_SEGUNDOS": "0"}):
            self.pedir("POST", "acceso/", {"email": "a@b.com.ar"})
        Enlace.objects.filter(usado__isnull=True).update(expira=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.pedir("POST", "acceso/validar/", {"token": self.token_del_correo()}).json()["motivo"], "vencido")

    def test_origen_y_cabecera_obligatorios(self):
        self.assertEqual(self.pedir("POST", "acceso/", {"email": "a@b.com.ar"}, origen="https://otro-sitio.com").status_code, 403)
        self.assertEqual(self.pedir("POST", "acceso/", {"email": "a@b.com.ar"}, cabecera=False).status_code, 403)
        self.assertEqual(self.pedir("POST", "acceso/", {"email": "a@b.com.ar"}, origen=None).status_code, 403)
        r = self.client.options(API + "acceso/", HTTP_ORIGIN=ORIGEN)
        self.assertEqual(r["Access-Control-Allow-Origin"], ORIGEN)
        self.assertEqual(r["Access-Control-Allow-Credentials"], "true")
        r = self.client.options(API + "acceso/", HTTP_ORIGIN="https://otro-sitio.com")
        self.assertFalse(r.has_header("Access-Control-Allow-Origin"))

    def test_sin_sesion_401_y_sesion_vencida(self):
        self.assertEqual(self.pedir("GET", "sesion/").status_code, 401)
        self.entrar()
        r = self.pedir("GET", "sesion/")
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual((d["estado"], d["email"], d["plan"]), ("nueva", "taller@ejemplo.com.ar", "basico"))
        Sesion.objects.update(expira=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.pedir("GET", "sesion/").status_code, 401)

    def test_cerrar_sesion(self):
        self.entrar()
        self.assertEqual(self.pedir("DELETE", "sesion/").status_code, 200)
        self.assertEqual(self.pedir("GET", "sesion/").status_code, 401)
        self.assertFalse(Sesion.objects.exists())

    # ---------------------------------------------------------------- borrador y recuperación
    def test_borrador_versiones_y_recuperacion_desde_otro_dispositivo(self):
        self.entrar()
        r = self.guardar({"empresa": {"nombre": "Taller Uno"}}, 0, paso=2)
        self.assertEqual(r.json()["version"], 1)
        self.assertEqual(self.guardar({"empresa": {"nombre": "Viejo"}}, 0).status_code, 409)  # respuesta vieja: no pisa
        # Otro dispositivo: nuevo enlace, misma solicitud, todo recuperado
        otro = self.client_class()
        self.client, original = otro, self.client
        with mock.patch.dict(os.environ, {"BIENVENIDA_REENVIO_SEGUNDOS": "0"}):
            self.entrar()
        d = self.pedir("GET", "sesion/").json()
        self.assertEqual(d["estado"], "en_progreso")
        self.assertEqual(d["borrador"]["datos"]["empresa"]["nombre"], "Taller Uno")
        self.assertEqual(d["borrador"]["paso"], 2)
        self.assertTrue(d["borrador"]["actualizado"])
        self.assertEqual(Solicitud.objects.count(), 1)
        self.client = original

    def test_cada_sesion_ve_solo_su_solicitud(self):
        self.entrar("uno@ejemplo.com.ar")
        self.guardar({"empresa": {"nombre": "Empresa Uno"}}, 0)
        self.client = self.client_class()
        self.entrar("dos@ejemplo.com.ar")
        d = self.pedir("GET", "sesion/").json()
        self.assertEqual(d["email"], "dos@ejemplo.com.ar")
        self.assertIsNone(d["borrador"]["datos"])

    # ---------------------------------------------------------------- archivos
    def test_archivos_validados_privados_y_recuperables(self):
        s = self.entrar()
        self.assertEqual(self.subir("logo", b"no es una imagen", "logo.png").status_code, 415)
        self.assertEqual(self.subir("logo", png(), "logo.gif").status_code, 415)
        self.assertEqual(self.subir("importacion_clientes", b"PK falso", "clientes.xlsx").status_code, 415)
        self.assertEqual(self.subir("otro", png(), "x.png").status_code, 404)
        with mock.patch.dict(os.environ, {"BIENVENIDA_MAX_MB_LOGO": "0"}):
            self.assertEqual(self.subir("logo", png(), "logo.png").status_code, 413)
        r = self.subir("logo", png(), "Logo Taller.png", "image/png")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["archivo"]["nombre"], "Logo Taller.png")
        self.assertEqual(self.subir("importacion_clientes", xlsx(), "clientes.xlsx").status_code, 200)
        self.assertEqual(self.subir("importacion_matafuegos", "cliente;equipo\nUno;PQS 5 kg\n".encode("latin-1"), "matafuegos.csv").status_code, 200)
        d = self.pedir("GET", "sesion/").json()
        self.assertEqual(set(d["archivos"]), {"logo", "importacion_clientes", "importacion_matafuegos"})
        self.assertNotIn("guardado", d["archivos"]["logo"])
        r = self.client.get(API + "archivos/logo/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(b"".join(r.streaming_content)[:8], b"\x89PNG\r\n\x1a\n")
        s.refresh_from_db()
        self.assertTrue(str(s.uid) in os.listdir(self.dir))
        self.assertEqual(self.pedir("DELETE", "archivos/importacion_matafuegos/").status_code, 200)
        self.assertNotIn("importacion_matafuegos", self.pedir("GET", "sesion/").json()["archivos"])
        self.client = self.client_class()  # sin sesión no hay archivos
        self.assertEqual(self.client.get(API + "archivos/logo/").status_code, 401)

    # ---------------------------------------------------------------- envío
    def test_envio_valida_en_el_servidor(self):
        self.entrar()
        self.guardar({"empresa": {"nombre": "X"}, "numeracion": {"veh": {"inicio": "10", "fin": "5", "actual": "7"}}}, 0)
        r = self.pedir("POST", "enviar/", {"version": 1})
        self.assertEqual(r.status_code, 400)
        errores = " ".join(r.json()["errores"])
        self.assertIn("recargador", errores)
        self.assertIn("Vehicular", errores)
        self.assertEqual(Solicitud.objects.get().estado, "en_progreso")

    def test_envio_completo_avisos_zip_y_bloqueo(self):
        s = self.entrar()
        self.subir("logo", png(), "logo-empresa.png", "image/png")
        self.subir("importacion_clientes", xlsx(), "clientes.xlsx")
        self.guardar(datos_completos(), 0)
        mail.outbox.clear()
        r = self.pedir("POST", "enviar/", {"version": 1})
        self.assertEqual(r.status_code, 200, r.content)
        s.refresh_from_db()
        self.assertEqual(r.json()["referencia"], f"GEMA-{s.pk:06d}")
        self.assertEqual((s.estado, bool(s.enviada), bool(s.notif_interna), bool(s.notif_cliente)), ("enviada", True, True, True))
        interno, cliente = mail.outbox
        self.assertEqual(interno.subject, "[GEMA BÁSICO] Nueva solicitud de alta — Matafuegos Tandil SRL")
        self.assertEqual(sorted(interno.to), ["implementaciones@geneos.com.ar", "info@geneos.com.ar"])
        self.assertEqual(interno.reply_to, ["taller@ejemplo.com.ar"])
        html = interno.alternatives[0][0]
        for texto in ("Nueva solicitud de implementación", s.referencia, "REC-1234", "000125", "admin.tandil", "Archivo recibido",
                      "Seleccionado, sin archivo", "Laura Gómez", "Código de cliente: C001", "clientes.xlsx", "Descargar todos los archivos ZIP",
                      "Trabajamos de lunes a sábado."):
            self.assertIn(texto, html)
        self.assertEqual(cliente.subject, "GEMA | Recibimos tu información")
        self.assertEqual(cliente.to, ["taller@ejemplo.com.ar"])
        self.assertIn(s.referencia, cliente.body)
        # Bloqueo y sin duplicados (doble clic, recarga o nuevo acceso)
        r = self.pedir("POST", "enviar/", {"version": 1})
        self.assertTrue(r.json()["ya_enviada"])
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(self.guardar(datos_completos(), 1).json()["estado"], "enviada")
        self.assertEqual(self.subir("logo", png(), "otro.png").status_code, 409)
        self.assertEqual(self.pedir("GET", "sesion/").json()["estado"], "enviada")
        # Descarga del ZIP desde el enlace del correo interno
        token = re.search(r"/bienvenida/descargas/\?ref=[^#]+#([A-Za-z0-9_-]+)", interno.body).group(1)
        self.assertEqual(self.client.get(f"/bienvenida/descargas/?ref={s.referencia}").status_code, 200)
        r = self.client.post("/bienvenida/descargas/zip/", {"ref": s.referencia, "token": token})
        self.assertEqual(r.status_code, 200)
        self.assertIn(f'filename="{s.referencia}-Matafuegos-Tandil-SRL.zip"', r["Content-Disposition"])
        nombres = zipfile.ZipFile(io.BytesIO(r.content)).namelist()
        self.assertEqual(nombres, [f"{s.referencia} - Resumen.txt", f"01 - {s.referencia} - Logo.png", f"02 - {s.referencia} - Clientes.xlsx"])
        self.assertEqual(self.client.post("/bienvenida/descargas/zip/", {"ref": s.referencia, "token": "otro"}).status_code, 400)
        self.assertEqual(self.client.post("/bienvenida/descargas/zip/", {"ref": "GEMA-999999", "token": token}).status_code, 400)
        Enlace.objects.filter(proposito="descarga").update(expira=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.client.post("/bienvenida/descargas/zip/", {"ref": s.referencia, "token": token}).status_code, 410)
        # Renovación: solo para correos autorizados de GENEOS (la respuesta no revela cuáles lo son)
        mail.outbox.clear()
        r = self.client.post("/bienvenida/descargas/renovar/", {"ref": s.referencia, "email": "alguien@otro.com"})
        self.assertContains(r, "Si el correo está autorizado")
        self.assertEqual(len(mail.outbox), 0)
        self.client.post("/bienvenida/descargas/renovar/", {"ref": s.referencia, "email": "info@geneos.com.ar"})
        self.assertEqual(mail.outbox[0].to, ["info@geneos.com.ar"])
        nuevo = re.search(r"#([A-Za-z0-9_-]+)", mail.outbox[0].body).group(1)
        self.assertEqual(self.client.post("/bienvenida/descargas/zip/", {"ref": s.referencia, "token": nuevo}).status_code, 200)

    def test_aviso_fallido_queda_guardado_y_se_reintenta(self):
        s = self.entrar()
        self.guardar(datos_completos(inicio={"modo": "cero"}, usuarios={"quiere": "no", "lista": []}), 0)
        mail.outbox.clear()
        with mock.patch("bienvenida.correos._enviar", side_effect=OSError("SMTP caído")):
            r = self.pedir("POST", "enviar/", {"version": 1})
        self.assertEqual(r.status_code, 200)  # el cliente ve la confirmación: la información quedó guardada
        s.refresh_from_db()
        self.assertEqual(s.estado, "enviada")
        self.assertIsNone(s.notif_interna)
        self.assertIn("SMTP caído", s.notif_error)
        out = io.StringIO()
        call_command("bienvenida_reintentar", "--ya", stdout=out)
        s.refresh_from_db()
        self.assertTrue(s.notif_interna and s.notif_cliente)
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn("Pendientes: 0", out.getvalue())

    # ---------------------------------------------------------------- conservación
    def test_limpieza_por_plazos(self):
        viejo = self.entrar("viejo@ejemplo.com.ar")
        self.subir("logo", png(), "logo.png")
        Solicitud.objects.filter(pk=viejo.pk).update(actualizada=timezone.now() - timedelta(days=200))
        self.client = self.client_class()
        with mock.patch.dict(os.environ, {"BIENVENIDA_REENVIO_SEGUNDOS": "0"}):
            enviada = self.entrar("enviada@ejemplo.com.ar")
        self.subir("logo", png(), "logo.png")
        self.guardar(datos_completos(inicio={"modo": "cero"}, usuarios={"quiere": "no", "lista": []}), 0)
        self.pedir("POST", "enviar/", {"version": 1})
        Solicitud.objects.filter(pk=enviada.pk).update(enviada=timezone.now() - timedelta(days=400))
        call_command("bienvenida_limpiar", stdout=io.StringIO())
        self.assertFalse(Solicitud.objects.filter(pk=viejo.pk).exists())
        self.assertFalse(os.path.exists(os.path.join(self.dir, str(viejo.uid))))
        enviada.refresh_from_db()
        self.assertTrue(enviada.archivos_eliminados)
        self.assertEqual(enviada.referencia[:5], "GEMA-")  # los datos quedan

    # ---------------------------------------------------------------- desarrollo
    @override_settings(DEBUG=False)
    def test_demo_y_herramientas_solo_en_desarrollo(self):
        self.assertEqual(self.pedir("POST", "demo/", {}).status_code, 404)
        self.assertEqual(self.client.get("/dev/correos/").status_code, 404)
        self.assertEqual(self.client.get("/bienvenida/").status_code, 404)  # en el servidor la web la entrega nginx

    @override_settings(DEBUG=False)
    def test_previsualizacion_solo_en_desarrollo(self):
        for url in ("/dev/bienvenida/preview/", "/dev/bienvenida/preview/correo/interno/", "/dev/bienvenida/preview/descarga/normal/", "/dev/bienvenida/preview/zip/"):
            self.assertEqual(self.client.get(url).status_code, 404, url)

    @override_settings(DEBUG=True)
    def test_previsualizacion(self):
        r = self.client.get("/dev/bienvenida/preview/")
        self.assertContains(r, "#vista=paso3-sin-archivos")
        for tipo in ("acceso", "cliente", "interno", "interno-sin-archivos", "descarga"):
            self.assertEqual(self.client.get(f"/dev/bienvenida/preview/correo/{tipo}/").status_code, 200, tipo)
            self.assertEqual(self.client.get(f"/dev/bienvenida/preview/correo/{tipo}/?formato=texto").status_code, 200, tipo)
        for estado in ("normal", "vencido", "renovado"):
            self.assertEqual(self.client.get(f"/dev/bienvenida/preview/descarga/{estado}/").status_code, 200, estado)
        self.assertEqual(self.client.get("/dev/bienvenida/preview/zip/")["Content-Type"], "application/zip")
        self.assertFalse(Solicitud.objects.exists())  # datos ficticios: nada se guarda
        self.assertEqual(self.client.get("/bienvenida/demo/vistas.js").status_code, 200)

    @override_settings(DEBUG=True)
    def test_demo_en_desarrollo(self):
        r = self.pedir("POST", "demo/", {})
        self.assertEqual(r.status_code, 200)
        d = self.pedir("GET", "sesion/").json()
        self.assertEqual(d["entorno"], "demo")
        self.assertTrue(Solicitud.objects.get().es_demo)
        r = self.client.get("/bienvenida/assets/entorno.js")
        self.assertContains(r, "/api/bienvenida/gema/")
        self.assertContains(r, '"demo": true')
        self.assertEqual(self.client.get("/bienvenida/").status_code, 200)
        self.assertEqual(self.client.get("/").status_code, 200)  # la landing de GEMA
        # La carpeta del servidor y los archivos ocultos nunca se sirven
        for url in ("/servidor/config/settings.py", "/servidor/.env", "/.github/workflows/pages.yml", "/.git/config",
                    "/bienvenida/../servidor/manage.py"):
            self.assertEqual(self.client.get(url).status_code, 404, url)


class WebDeGema(TestCase):
    """La página vive en la web de GEMA (bienvenida/) y la API en el mismo dominio; la demo solo existe en desarrollo."""

    def test_pagina_publicada(self):
        from pathlib import Path

        from django.conf import settings
        web = Path(settings.SITIO_DIR)
        entorno = (web / "bienvenida" / "assets" / "entorno.js").read_text()
        self.assertIn('"api": "/api/bienvenida/gema/"', entorno)
        self.assertIn('"demo": false', entorno)
        self.assertFalse((web / "bienvenida" / "demo").exists())
        self.assertNotIn("bienvenida", (web / "index.html").read_text())  # ni menú ni footer de la landing
        pagina = (web / "bienvenida" / "index.html").read_text()
        self.assertIn('content="noindex, nofollow"', pagina)
        for ref in re.findall(r'(?:href|src|srcset)="(\.\./[^"?#]+)', pagina):
            self.assertTrue((web / "bienvenida" / ref).resolve().exists(), ref)

    @mock.patch.dict(os.environ, {"BIENVENIDA_ORIGENES": ORIGEN})
    def test_planillas_modelo_disponibles(self):
        with tempfile.TemporaryDirectory() as d:
            for n in ("GEMA-Clientes.xlsx", "LEEME.txt", ".gitkeep"):
                open(os.path.join(d, n), "w").close()
            with mock.patch.dict(os.environ, {"BIENVENIDA_PLANILLAS_DIR": d}):
                from . import configuracion
                self.assertEqual(configuracion.planillas_disponibles(), ["GEMA-Clientes.xlsx"])


@mock.patch.dict(os.environ, {"BIENVENIDA_URL_SITIO": "https://gema.geneos.com.ar"})
class CorreoInstitucional(Base):
    """info@geneos.com.ar: remitente, destinatario de las solicitudes, autorizado a descargar y destino de las respuestas."""

    def setUp(self):
        super().setUp()
        p = mock.patch.dict(os.environ, {"BIENVENIDA_DESTINATARIOS": "", "BIENVENIDA_REMITENTE": "", "BIENVENIDA_RESPONDER_A": ""})
        p.start()
        self.addCleanup(p.stop)
        for k in ("BIENVENIDA_DESTINATARIOS", "BIENVENIDA_REMITENTE", "BIENVENIDA_RESPONDER_A"):
            os.environ.pop(k, None)  # valores por defecto

    def test_remitente_destinatarios_y_responder_a(self):
        s = self.entrar()
        acceso = mail.outbox[0]
        self.assertEqual(acceso.from_email, "GEMA | GENEOS <info@geneos.com.ar>")
        self.assertEqual(acceso.reply_to, ["info@geneos.com.ar"])
        self.assertIn("info@geneos.com.ar", acceso.alternatives[0][0])  # contacto institucional en el pie
        self.guardar(datos_completos(inicio={"modo": "cero"}, usuarios={"quiere": "no", "lista": []}), 0)
        self.subir("logo", png(), "logo.png", "image/png")
        mail.outbox.clear()
        self.pedir("POST", "enviar/", {"version": 1})
        interno, cliente = mail.outbox
        self.assertEqual(interno.to, ["info@geneos.com.ar"])
        self.assertEqual(interno.reply_to, ["taller@ejemplo.com.ar"])  # responder le escribe al cliente
        self.assertEqual(cliente.reply_to, ["info@geneos.com.ar"])
        s.refresh_from_db()
        mail.outbox.clear()
        self.client.post("/bienvenida/descargas/renovar/", {"ref": s.referencia, "email": "info@geneos.com.ar"})
        self.assertEqual((mail.outbox[0].to, mail.outbox[0].reply_to), (["info@geneos.com.ar"], ["info@geneos.com.ar"]))
        # Sin localhost en los correos cuando la configuración es la de producción
        for m in (acceso, interno, cliente, mail.outbox[0]):
            self.assertNotRegex(m.alternatives[0][0] + m.body, r"localhost|127\.0\.0\.1")
            self.assertIn("https://gema.geneos.com.ar/bienvenida/assets/correo/gema-logo.png", m.alternatives[0][0])

    def test_varios_destinatarios(self):
        with mock.patch.dict(os.environ, {"BIENVENIDA_DESTINATARIOS": "info@geneos.com.ar, implementaciones@geneos.com.ar"}):
            from . import configuracion
            self.assertEqual(configuracion.destinatarios_internos(), ["info@geneos.com.ar", "implementaciones@geneos.com.ar"])

    @override_settings(DEBUG=True, EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend")
    def test_en_desarrollo_nunca_sale_por_smtp(self):
        from . import configuracion
        self.assertEqual(type(configuracion.conexion_correo()).__name__, "Buzon")

    @override_settings(DEBUG=False, EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend")
    def test_en_produccion_usa_el_smtp_configurado(self):
        from . import configuracion
        self.assertEqual(type(configuracion.conexion_correo()).__name__, "EmailBackend")


@mock.patch.dict(os.environ, ENTORNO)
class Plazos(Base):
    def test_vencen_enlace_y_sesion_pero_no_el_borrador(self):
        s = self.entrar()
        self.subir("logo", png(), "logo.png", "image/png")
        self.guardar(datos_completos(), 0, paso=2)
        # Pasan días: el enlace y la sesión vencieron
        Enlace.objects.update(expira=timezone.now() - timedelta(days=5))
        Sesion.objects.update(expira=timezone.now() - timedelta(days=5))
        Solicitud.objects.filter(pk=s.pk).update(actualizada=timezone.now() - timedelta(days=5))
        self.assertEqual(self.pedir("GET", "sesion/").status_code, 401)
        call_command("bienvenida_limpiar", stdout=io.StringIO())  # dentro del plazo del borrador: no se borra nada
        self.client = self.client_class()  # otro dispositivo, días después
        self.entrar()
        d = self.pedir("GET", "sesion/").json()
        self.assertEqual(d["borrador"]["paso"], 2)
        self.assertEqual(len(d["borrador"]["datos"]["usuarios"]["lista"]), 2)
        self.assertEqual(d["borrador"]["datos"]["observaciones"], "Trabajamos de lunes a sábado.")
        self.assertIn("logo", d["archivos"])


@mock.patch.dict(os.environ, ENTORNO)
class Recuperacion(Base):
    def test_reenviar_relevamiento_borrado(self):
        s = self.entrar()
        self.guardar(datos_completos(inicio={"modo": "cero"}, usuarios={"quiere": "no", "lista": []}), 0)
        self.pedir("POST", "enviar/", {"version": 1})
        s.refresh_from_db()
        out = io.StringIO()
        call_command("bienvenida_reenviar", "--listar", "--buscar", "tandil", stdout=out)
        self.assertIn(s.referencia, out.getvalue())
        mail.outbox.clear()
        call_command("bienvenida_reenviar", s.referencia, "--cliente", stdout=io.StringIO())
        self.assertEqual([m.subject.split(" —")[0].split(" Nueva")[0] for m in mail.outbox], ["[GEMA BÁSICO]", "GEMA | Recibimos tu información"])
        self.assertEqual(Enlace.objects.filter(proposito="descarga").count(), 2)  # el reenvío trae un enlace de descarga nuevo


@mock.patch.dict(os.environ, ENTORNO)
class UsuariosYPlanillas(Base):
    """Roles oficiales de GEMA y planilla opcional de usuarios."""

    def test_solo_con_planilla_de_usuarios(self):
        s = self.entrar()
        sin = datos_completos(inicio={"modo": "cero"}, usuarios={"quiere": "si", "lista": []})
        self.guardar(sin, 0)
        r = self.pedir("POST", "enviar/", {"version": 1})
        self.assertEqual(r.status_code, 400)
        self.assertIn("planilla de usuarios", json.dumps(r.json(), ensure_ascii=False))
        self.assertEqual(self.subir("planilla_usuarios", xlsx(), "usuarios.xlsx").status_code, 200)
        r = self.pedir("POST", "enviar/", {"version": 1})
        self.assertEqual(r.status_code, 200, r.content)
        s.refresh_from_db()
        from . import archivos, correos
        from .productos import producto
        nombres = zipfile.ZipFile(io.BytesIO(archivos.armar_zip(s, producto("gema"), correos.resumen_texto(s)))).namelist()
        self.assertIn(f"01 - {s.referencia} - Usuarios.xlsx", nombres)
        self.assertIn("Planilla de usuarios adjunta", correos.resumen_texto(s))

    def test_roles_oficiales(self):
        self.entrar()
        malo = datos_completos()
        malo["usuarios"]["lista"][0]["rol"] = "Técnico"
        self.guardar(malo, 0)
        r = self.pedir("POST", "enviar/", {"version": 1})
        self.assertEqual(r.status_code, 400)
        bueno = datos_completos()
        bueno["usuarios"]["lista"][0]["rol"] = "Admin de compañía"
        self.guardar(bueno, 1)
        self.subir("importacion_clientes", xlsx(), "clientes.xlsx")
        self.subir("importacion_matafuegos", xlsx(), "matafuegos.xlsx")
        r = self.pedir("POST", "enviar/", {"version": 2})
        self.assertEqual(r.status_code, 200, r.content)
        from . import correos
        s = Solicitud.objects.get()
        u = correos.resumen(s)["usuarios"]
        self.assertEqual((u[0]["rol"], u[0]["admin"]), ("Admin de compañía", "Sí"))
        self.assertEqual((u[1]["rol"], u[1]["cliente"]), ("Cliente final", "C001"))

    def test_planillas_oficiales_publicadas(self):
        from . import configuracion
        self.assertEqual(configuracion.planillas_disponibles(),
                         ["GEMA-Almacenes-y-Stock.xlsx", "GEMA-Clientes.xlsx", "GEMA-Matafuegos.xlsx", "GEMA-Productos-y-Servicios.xlsx",
                          "GEMA-Proveedores.xlsx", "GEMA-Rubros-y-Marcas.xlsx", "GEMA-Saldos-Iniciales.xlsx", "GEMA-Usuarios.xlsx"])


def datos_plus(**extra):
    d = datos_completos()
    d["empresa"].update({"cuit": "30-71234567-1", "iva": "Responsable Inscripto", "iibb": "901-123456-7",
                         "domicilio_fiscal": "Av. Colón 1234, Tandil, Buenos Aires", "inicio_actividades": "2015-03-01"})
    d["arca"] = {"pv": "si", "puntos": [{"id": "p1", "numero": "2", "nombre": "Taller", "factura_ot": "si"},
                                        {"id": "p2", "numero": "3", "nombre": "Mostrador", "factura_ot": "no"}]}
    d["importar"].update({"saldos": True, "almacenes": False, "proveedores": True})
    d["listas"] = {"quiere": "si", "lista": [{"id": "l1", "nombre": "Mayorista", "tipo": "descuento", "porcentaje": "12,5"}]}
    d["almacenes"] = {"lista": [{"id": "a1", "nombre": "Depósito central", "ubicacion": "Av. Colón 1234", "principal": "si"}]}
    d.update(extra)
    return d


@mock.patch.dict(os.environ, ENTORNO)
class PlanPlus(Base):
    """Enlace fijo por plan, datos propios del Plus, correo a GENEOS y ZIP. El Básico sigue igual."""

    def test_el_plan_sale_del_enlace(self):
        s = self.entrar("plus@ejemplo.com.ar", plan="plus")
        self.assertEqual(s.plan, "plus")
        self.assertEqual(Enlace.objects.get(email="plus@ejemplo.com.ar").plan, "plus")
        self.assertEqual(self.pedir("GET", "sesion/").json()["plan"], "plus")
        self.assertEqual(self.entrar("basico@ejemplo.com.ar").plan, "basico")          # sin plan: Básico
        self.assertEqual(self.entrar("raro@ejemplo.com.ar", plan="oro").plan, "basico")  # plan desconocido: Básico

    def test_otro_enlace_no_cambia_la_solicitud(self):
        s = self.entrar("taller@ejemplo.com.ar", plan="basico")
        self.client.cookies.clear()
        Enlace.objects.update(creado=timezone.now() - timedelta(minutes=5))
        self.pedir("POST", "acceso/", {"email": "taller@ejemplo.com.ar", "plan": "plus"})
        r = self.pedir("POST", "acceso/validar/", {"token": self.token_del_correo()})
        self.assertEqual((r.json()["plan"], r.json()["plan_pedido"]), ("basico", "plus"))
        s.refresh_from_db()
        self.assertEqual(s.plan, "basico")
        self.assertEqual(Solicitud.objects.count(), 1)

    def test_envio_plus_completo(self):
        s = self.entrar("taller@ejemplo.com.ar", plan="plus")
        self.guardar(datos_plus(), 0)
        for campo, nombre in (("importacion_clientes", "clientes.xlsx"), ("importacion_saldos", "saldos.xlsx"),
                              ("importacion_matafuegos", "matafuegos.xlsx"), ("importacion_proveedores", "proveedores.xlsx")):
            self.assertEqual(self.subir(campo, xlsx(), nombre).status_code, 200)
        r = self.pedir("POST", "enviar/", {"version": 1})
        self.assertEqual(r.status_code, 200, r.content)
        interno = next(m for m in mail.outbox if "Nueva solicitud" in m.subject)
        self.assertEqual(interno.subject, "[GEMA PLUS] Nueva solicitud de alta — Matafuegos Tandil SRL")
        cuerpo = interno.body
        for texto in ("INFORMACIÓN FISCAL", "CUIT: 30-71234567-1", "Responsable Inscripto", "01/03/2015",
                      "Punto de venta 2 · Taller · factura órdenes de trabajo: Sí", "GESTIONES PENDIENTES CON ARCA", ".csr", ".crt",
                      "Clientes y matafuegos › Saldos iniciales de clientes: Archivo recibido", "Mayorista: Descuento del 12,5 %",
                      "Depósito central · ubicación: Av. Colón 1234 · principal: Sí"):
            self.assertIn(texto, cuerpo)
        html = interno.alternatives[0][0]
        self.assertIn("Gestiones pendientes con ARCA", html)
        self.assertIn("Listas de precios adicionales", html)
        s.refresh_from_db()
        from . import archivos, correos
        from .productos import producto
        nombres = zipfile.ZipFile(io.BytesIO(archivos.armar_zip(s, producto("gema"), correos.resumen_texto(s)))).namelist()
        ref = s.referencia
        self.assertEqual(nombres, [f"{ref} - Resumen.txt", f"01 - {ref} - Clientes.xlsx", f"02 - {ref} - Saldos iniciales de clientes.xlsx",
                                   f"03 - {ref} - Matafuegos.xlsx", f"04 - {ref} - Proveedores.xlsx"])

    def test_validaciones_plus(self):
        self.entrar("taller@ejemplo.com.ar", plan="plus")
        malo = datos_plus()
        malo["empresa"]["cuit"] = "30-71234567-2"
        malo["arca"]["puntos"][1]["numero"] = "2"
        malo["listas"]["lista"][0]["porcentaje"] = "abc"
        self.guardar(malo, 0)
        self.subir("importacion_saldos", xlsx(), "saldos.xlsx")
        r = self.pedir("POST", "enviar/", {"version": 1})
        self.assertEqual(r.status_code, 400)
        errores = " ".join(r.json()["errores"])
        for texto in ("CUIT", "Punto de venta 2", "Lista de precios 1", "saldos iniciales de clientes necesita también la planilla de clientes"):
            self.assertIn(texto, errores)

    def test_sin_punto_de_venta_queda_como_gestion_pendiente(self):
        self.entrar("taller@ejemplo.com.ar", plan="plus")
        d = datos_plus(arca={"pv": "no", "puntos": []}, inicio={"modo": "cero"}, listas={"quiere": "no", "lista": []})
        self.guardar(d, 0)
        self.assertEqual(self.pedir("POST", "enviar/", {"version": 1}).status_code, 200)
        cuerpo = next(m for m in mail.outbox if "Nueva solicitud" in m.subject).body
        self.assertIn("No, necesita ayuda para configurarlo", cuerpo)
        self.assertIn("Crear el punto de venta", cuerpo)

    def test_el_basico_no_pide_datos_del_plus(self):
        self.entrar("taller@ejemplo.com.ar", plan="basico")
        self.guardar(datos_completos(), 0)
        self.subir("importacion_clientes", xlsx(), "clientes.xlsx")
        self.subir("importacion_matafuegos", xlsx(), "matafuegos.xlsx")
        self.assertEqual(self.pedir("POST", "enviar/", {"version": 1}).status_code, 200)
        cuerpo = next(m for m in mail.outbox if "Nueva solicitud" in m.subject).body
        self.assertNotIn("ARCA", cuerpo)
        self.assertNotIn("Saldos iniciales", cuerpo)

    @override_settings(DEBUG=True)
    def test_paginas_por_plan_en_desarrollo(self):
        for url in ("/bienvenida/basico/", "/bienvenida/plus/", "/bienvenida/"):
            self.assertContains(self.client.get(url), "bv-paso", msg_prefix=url)
        self.assertEqual(self.client.get("/bienvenida/oro/").status_code, 404)
        self.assertEqual(self.client.get("/dev/bienvenida/plus/").status_code, 302)
