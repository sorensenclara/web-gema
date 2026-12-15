"""Aplica los plazos de conservación del circuito de bienvenida. Pensado para correr una vez por día:
    30 3 * * *  cd /ruta/geneos-web-admin && .venv/bin/python manage.py bienvenida_limpiar

- Enlaces y sesiones vencidos: se borran.
- Borradores sin enviar, sin cambios hace más de BIENVENIDA_BORRADOR_DIAS días: se borran con sus archivos.
- Solicitudes enviadas hace más de BIENVENIDA_ARCHIVOS_DIAS días: se borran sus archivos (los datos quedan).
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from bienvenida import archivos as arch
from bienvenida import configuracion as conf
from bienvenida.models import Enlace, Sesion, Solicitud


class Command(BaseCommand):
    help = "Borra enlaces vencidos, borradores abandonados y archivos fuera del plazo de conservación."

    def add_arguments(self, parser):
        parser.add_argument("--simular", action="store_true", help="solo muestra qué se borraría")

    def handle(self, *args, **o):
        ahora = timezone.now()
        enlaces = Enlace.objects.filter(expira__lt=ahora - timedelta(days=1))
        sesiones = Sesion.objects.filter(expira__lt=ahora)
        limite_borrador = ahora - timedelta(days=conf.BORRADOR_DIAS())
        borradores = Solicitud.objects.filter(estado="en_progreso").filter(
            Q(actualizada__lt=limite_borrador) | Q(actualizada__isnull=True, creada__lt=limite_borrador))
        limite_archivos = ahora - timedelta(days=conf.ARCHIVOS_DIAS())
        enviadas = Solicitud.objects.filter(estado="enviada", enviada__lt=limite_archivos, archivos_eliminados__isnull=True)
        self.stdout.write(f"Enlaces vencidos: {enlaces.count()} · sesiones vencidas: {sesiones.count()} · "
                          f"borradores abandonados: {borradores.count()} · enviadas con archivos vencidos: {enviadas.count()}")
        if o["simular"]:
            return
        enlaces.delete()
        sesiones.delete()
        for s in borradores:
            arch.eliminar_todos(s)
            s.delete()
        for s in enviadas:
            arch.eliminar_todos(s)
            s.archivos_eliminados = ahora
            s.save(update_fields=["archivos_eliminados"])
        self.stdout.write("Listo.")
