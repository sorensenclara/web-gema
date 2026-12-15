"""Buzón de desarrollo: en la computadora los correos no salen a nadie. Se guardan en servidor/var/correos/ y se ven en
http://localhost:8000/dev/correos/ (HTML y texto). En el servidor, con EMAIL_HOST configurado, se usa SMTP."""
import sys
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

from .configuracion import url_sitio


def carpeta():
    d = Path(settings.DATOS_DIR) / "correos"
    d.mkdir(parents=True, exist_ok=True)
    return d


class Buzon(BaseEmailBackend):
    def send_messages(self, messages):
        n = 0
        for m in messages:
            marca = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            (carpeta() / f"{marca}.eml").write_bytes(m.message().as_bytes())
            n += 1
            if not getattr(settings, "TESTING", False):
                print(f"\n  ✉  Correo para {', '.join(m.to)}: «{m.subject}» → {url_sitio()}/dev/correos/\n", file=sys.stderr)
        return n
