"""Recupera una solicitud sin panel administrativo: lista las solicitudes y reenvía el correo del relevamiento
(con un enlace de descarga del ZIP nuevo) si se borró de info@geneos.com.ar.

    manage.py bienvenida_reenviar --listar                 # últimas solicitudes (referencia, empresa, correo, fecha, avisos)
    manage.py bienvenida_reenviar --listar --buscar tandil # filtra por empresa, correo o referencia
    manage.py bienvenida_reenviar GEMA-000123              # reenvía el relevamiento a BIENVENIDA_DESTINATARIOS
    manage.py bienvenida_reenviar GEMA-000123 --cliente    # además, reenvía la confirmación al cliente

Necesita acceso al servidor (lo ejecuta el equipo de infraestructura). No modifica la solicitud.
"""
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q
from django.utils import timezone

from bienvenida import correos
from bienvenida.models import Solicitud


class Command(BaseCommand):
    help = "Lista solicitudes de bienvenida y reenvía el correo del relevamiento a GENEOS."

    def add_arguments(self, parser):
        parser.add_argument("referencia", nargs="?")
        parser.add_argument("--listar", action="store_true")
        parser.add_argument("--buscar", default="")
        parser.add_argument("--cliente", action="store_true", help="reenviar también la confirmación al cliente")

    def handle(self, *args, referencia=None, listar=False, buscar="", cliente=False, **o):
        if listar or not referencia:
            qs = Solicitud.objects.all()
            if buscar:
                qs = qs.filter(Q(referencia__icontains=buscar) | Q(email__icontains=buscar) | Q(datos__empresa__nombre__icontains=buscar))
            for s in qs.order_by("-enviada", "-creada")[:50]:
                fecha = timezone.localtime(s.enviada).strftime("%d/%m/%Y %H:%M") if s.enviada else "sin enviar"
                avisos = "avisos OK" if (s.notif_interna and s.notif_cliente) else ("avisos pendientes" if s.estado == "enviada" else "-")
                self.stdout.write(f"{s.referencia or '(borrador)':<14} {fecha:<16} {s.empresa[:30]:<30} {s.email:<34} {avisos}")
            return
        s = Solicitud.objects.filter(referencia=referencia, estado="enviada").first()
        if s is None:
            raise CommandError(f"No hay una solicitud enviada con la referencia {referencia}.")
        correos.enviar_interno(s)
        self.stdout.write(f"Relevamiento {s.referencia} reenviado a GENEOS con un enlace de descarga nuevo.")
        if cliente:
            correos.enviar_cliente(s)
            self.stdout.write(f"Confirmación reenviada a {s.email}.")
