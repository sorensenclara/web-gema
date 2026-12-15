"""Circuito de bienvenida: solicitudes de implementación, enlaces de acceso (magic link) y sesiones.

No hay panel de administración: GENEOS recibe cada solicitud por correo y descarga los archivos desde ahí.
De los enlaces y sesiones solo se guarda el hash (sha256): con la base de datos no se puede entrar a ninguna solicitud.
"""
import hashlib
import secrets
import uuid

from django.db import models
from django.utils import timezone


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def nuevo_token():
    """Token aleatorio criptográficamente seguro (256 bits) y su hash."""
    t = secrets.token_urlsafe(32)
    return t, hash_token(t)


class Solicitud(models.Model):
    """Relevamiento de un cliente. Se crea recién cuando verificó su correo. Una solicitud por correo y producto."""
    ESTADOS = [("en_progreso", "En progreso"), ("enviada", "Enviada")]

    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    producto = models.SlugField(max_length=20)
    email = models.EmailField("Correo verificado")
    plan = models.CharField(max_length=20)
    estado = models.CharField(max_length=12, choices=ESTADOS, default="en_progreso")
    datos = models.JSONField(default=dict, blank=True)
    paso = models.PositiveSmallIntegerField(default=1)
    version = models.PositiveIntegerField(default=0, help_text="Sube con cada guardado: evita que una respuesta vieja pise una nueva.")
    archivos = models.JSONField(default=dict, blank=True, help_text="campo → {nombre, tamano, guardado, subido}")
    referencia = models.CharField(max_length=20, unique=True, null=True, blank=True)
    enviada = models.DateTimeField(null=True, blank=True)
    notif_interna = models.DateTimeField("Aviso a GENEOS enviado", null=True, blank=True)
    notif_cliente = models.DateTimeField("Confirmación al cliente enviada", null=True, blank=True)
    notif_intentos = models.PositiveSmallIntegerField(default=0)
    notif_ultimo_intento = models.DateTimeField(null=True, blank=True)
    notif_error = models.TextField(blank=True)
    archivos_eliminados = models.DateTimeField(null=True, blank=True, help_text="Los archivos se borraron por el plazo de conservación.")
    es_demo = models.BooleanField(default=False)
    creada = models.DateTimeField(auto_now_add=True)
    actualizada = models.DateTimeField(null=True, blank=True, help_text="Último cambio del cliente (borrador o archivos).")

    class Meta:
        ordering = ["-creada"]
        constraints = [models.UniqueConstraint(fields=["producto", "email"], name="bienvenida_una_solicitud_por_correo")]
        verbose_name = "solicitud de implementación"
        verbose_name_plural = "solicitudes de implementación"

    def __str__(self):
        return self.referencia or f"{self.producto} · {self.email}"

    @property
    def empresa(self):
        return ((self.datos or {}).get("empresa") or {}).get("nombre", "").strip()

    def tocar(self):
        self.actualizada = timezone.now()


class Enlace(models.Model):
    """Enlace por correo: acceso del cliente (un solo uso) o descarga de archivos para GENEOS (varios usos mientras dure)."""
    PROPOSITOS = [("acceso", "Acceso del cliente"), ("descarga", "Descarga de archivos para GENEOS")]

    proposito = models.CharField(max_length=10, choices=PROPOSITOS)
    producto = models.SlugField(max_length=20)
    email = models.EmailField()
    token_hash = models.CharField(max_length=64, unique=True)
    solicitud = models.ForeignKey(Solicitud, null=True, blank=True, on_delete=models.CASCADE, related_name="enlaces")
    plan = models.CharField(max_length=20, blank=True, help_text="Plan del enlace desde el que se pidió el acceso (/bienvenida/<plan>/).")
    ip_hash = models.CharField(max_length=64, blank=True)
    creado = models.DateTimeField(auto_now_add=True)
    expira = models.DateTimeField()
    usado = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["email", "creado"]), models.Index(fields=["ip_hash", "creado"])]


class Sesion(models.Model):
    """Sesión del cliente en la página (cookie HttpOnly con un valor aleatorio; acá solo su hash)."""
    solicitud = models.ForeignKey(Solicitud, on_delete=models.CASCADE, related_name="sesiones")
    token_hash = models.CharField(max_length=64, unique=True)
    creada = models.DateTimeField(auto_now_add=True)
    expira = models.DateTimeField()
