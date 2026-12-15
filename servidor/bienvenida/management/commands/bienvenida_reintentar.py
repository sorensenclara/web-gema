"""Reintenta los avisos por correo que fallaron (aviso a GENEOS y confirmación al cliente).

La página ya los reintenta sola cuando hay movimiento; este comando sirve para una tarea programada, por ejemplo cada 15 minutos:
    */15 * * * *  cd /ruta/geneos-web-admin && .venv/bin/python manage.py bienvenida_reintentar
"""
from django.core.management.base import BaseCommand

from bienvenida.correos import pendientes, reintentar_pendientes


class Command(BaseCommand):
    help = "Reintenta los avisos por correo de bienvenida que fallaron."

    def add_arguments(self, parser):
        parser.add_argument("--ya", action="store_true", help="no esperar el intervalo entre intentos")

    def handle(self, *args, **o):
        n = reintentar_pendientes(limite=50, espera_minutos=0 if o["ya"] else 10)
        quedan = pendientes().count()
        self.stdout.write(f"Reintentados: {n}. Pendientes: {quedan}.")
        for s in pendientes()[:20]:
            self.stdout.write(f"  - {s.referencia}: {s.notif_error or 'sin error registrado'}")
