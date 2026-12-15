from django.urls import path

from . import api, descargas, dev

urlpatterns = [
    # API de la página de bienvenida (gema.geneos.com.ar/bienvenida/, mismo dominio)
    path("api/bienvenida/<slug:producto>/acceso/", api.pedir_acceso, name="bienvenida_acceso"),
    path("api/bienvenida/<slug:producto>/acceso/validar/", api.validar_acceso, name="bienvenida_validar"),
    path("api/bienvenida/<slug:producto>/demo/", api.demo, name="bienvenida_demo"),
    path("api/bienvenida/<slug:producto>/sesion/", api.sesion, name="bienvenida_sesion"),
    path("api/bienvenida/<slug:producto>/borrador/", api.borrador, name="bienvenida_borrador"),
    path("api/bienvenida/<slug:producto>/archivos/<slug:campo>/", api.archivo, name="bienvenida_archivo"),
    path("api/bienvenida/<slug:producto>/enviar/", api.enviar, name="bienvenida_enviar"),
    # Descarga de archivos para GENEOS (desde el correo interno)
    path("bienvenida/descargas/", descargas.pagina, name="bienvenida_descargas"),
    path("bienvenida/descargas/zip/", descargas.zip_archivos, name="bienvenida_zip"),
    path("bienvenida/descargas/renovar/", descargas.renovar, name="bienvenida_renovar"),
    # Solo desarrollo (DEBUG=1)
    path("dev/correos/", dev.buzon, name="dev_correos"),
    path("dev/correos/<str:nombre>/", dev.correo, name="dev_correo"),
    path("dev/correos/<str:nombre>/<str:parte>/", dev.correo, name="dev_correo_parte"),
    path("dev/bienvenida/preview/", dev.preview, name="dev_preview"),
    path("dev/bienvenida/<slug:plan>/", dev.plan_dev, name="dev_plan"),
    path("dev/bienvenida/preview/correo/<slug:tipo>/", dev.preview_correo, name="dev_preview_correo"),
    path("dev/bienvenida/preview/descarga/<slug:estado>/", dev.preview_descarga, name="dev_preview_descarga"),
    path("dev/bienvenida/preview/zip/", dev.preview_zip, name="dev_preview_zip"),
    # La web de GEMA completa desde la carpeta (solo desarrollo; en el servidor la entrega nginx)
    path("", dev.sitio, name="dev_sitio"),
    path("<path:ruta>", dev.sitio, name="dev_sitio_ruta"),
]
