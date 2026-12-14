
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


# ==========================================
# FUNCIONES AUXILIARES
# ==========================================

def generar_codigo_invitacion():
    """
    Genera un codigo aleatorio seguro para una invitacion QR.
    """
    return secrets.token_urlsafe(32)


def validar_duracion():
    return [
        MinValueValidator(1),
        MaxValueValidator(1440),
    ]


# ==========================================
# MODELOS EXISTENTES
# ==========================================

class Equipment(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100)
    is_available = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class Persona(models.Model):
    rut = models.CharField(max_length=12, unique=True)
    nombre = models.CharField(max_length=100)
    apellido = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    telefono = models.CharField(max_length=20, blank=True)
    activo = models.BooleanField(default=True)

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="persona",
    )

    def __str__(self):
        return f"{self.nombre} {self.apellido} ({self.rut})"


class Terreno(models.Model):
    nombre = models.CharField(max_length=100)
    direccion = models.CharField(max_length=200)

    administrador = models.ForeignKey(
        Persona,
        on_delete=models.PROTECT,
        related_name="terrenos_administrados",
    )

    activo = models.BooleanField(default=True)

    def __str__(self):
        return self.nombre


class Vivienda(models.Model):
    codigo_unidad = models.CharField(max_length=20, unique=True)
    direccion_interna = models.CharField(max_length=150)

    terreno = models.ForeignKey(
        Terreno,
        on_delete=models.PROTECT,
        related_name="viviendas",
        null=True,
        blank=True,
    )

    propietarios = models.ManyToManyField(
        Persona,
        related_name="viviendas",
        blank=True,
    )

    def __str__(self):
        return self.codigo_unidad


class PuntoAcceso(models.Model):

    class Tipo(models.TextChoices):
        PORTON = "PORTON", "Portón"
        PUERTA = "PUERTA", "Puerta"
        BARRERA = "BARRERA", "Barrera"
        TORNIQUETE = "TORNIQUETE", "Torniquete"

    class Alcance(models.TextChoices):
        COMUN = "COMUN", "Acceso común"
        PRIVADO = "PRIVADO", "Acceso privado"

    codigo = models.CharField(max_length=30)
    nombre = models.CharField(max_length=100)

    tipo = models.CharField(
        max_length=20,
        choices=Tipo.choices,
        default=Tipo.PORTON,
    )

    alcance = models.CharField(
        max_length=20,
        choices=Alcance.choices,
        default=Alcance.COMUN,
    )

    terreno = models.ForeignKey(
        Terreno,
        on_delete=models.PROTECT,
        related_name="puntos_acceso",
    )

    vivienda = models.ForeignKey(
        Vivienda,
        on_delete=models.PROTECT,
        related_name="puntos_acceso",
        null=True,
        blank=True,
    )

    activo = models.BooleanField(default=True)
    habilitado = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["terreno", "codigo"],
                name="uniq_codigo_punto_acceso_terreno",
            )
        ]

    def clean(self):
        if self.alcance == self.Alcance.COMUN and self.vivienda_id:
            raise ValidationError({
                "vivienda": (
                    "Un acceso común no debe asociarse a una vivienda."
                )
            })

        if self.alcance == self.Alcance.PRIVADO and not self.vivienda_id:
            raise ValidationError({
                "vivienda": (
                    "Un acceso privado debe pertenecer a una vivienda."
                )
            })

        if (
            self.vivienda_id
            and self.vivienda.terreno_id != self.terreno_id
        ):
            raise ValidationError({
                "vivienda": (
                    "La vivienda debe pertenecer al mismo terreno."
                )
            })

    def __str__(self):
        return f"{self.codigo} - {self.nombre}"


class Autorizacion(models.Model):
    persona = models.ForeignKey(
        Persona,
        on_delete=models.CASCADE,
        related_name="autorizaciones",
    )

    acceso = models.ForeignKey(
        PuntoAcceso,
        on_delete=models.CASCADE,
        related_name="autorizaciones",
    )

    activa = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["persona", "acceso"],
                name="uniq_autorizacion_persona_acceso",
            )
        ]

    def __str__(self):
        return f"{self.persona} - {self.acceso}"


class IntentoAcceso(models.Model):

    class Resultado(models.TextChoices):
        PERMITIDO = "permitido", "Permitido"
        DENEGADO = "denegado", "Denegado"

    class Medio(models.TextChoices):
        UID = "uid", "Credencial UID"
        MOVIL = "movil", "Móvil"
        QR = "qr", "Invitación QR"

    persona = models.ForeignKey(
        Persona,
        on_delete=models.PROTECT,
        related_name="intentos_acceso",
        null=True,
        blank=True,
    )

    acceso = models.ForeignKey(
        PuntoAcceso,
        on_delete=models.PROTECT,
        related_name="intentos_acceso",
    )

    fecha = models.DateTimeField(
        default=timezone.now,
        editable=False,
    )

    medio = models.CharField(
        max_length=10,
        choices=Medio.choices,
        default=Medio.MOVIL,
    )

    resultado = models.CharField(
        max_length=10,
        choices=Resultado.choices,
    )

    motivo = models.CharField(max_length=255)

    # Nuevos campos opcionales para ingresos QR.
    # Se conservan los intentos anteriores de UID y movil.
    invitacion = models.ForeignKey(
        "InvitacionQR",
        on_delete=models.PROTECT,
        related_name="intentos",
        null=True,
        blank=True,
    )

    nombre_invitado = models.CharField(
        max_length=120,
        blank=True,
    )

    solicitante = models.ForeignKey(
        Persona,
        on_delete=models.PROTECT,
        related_name="intentos_invitaciones",
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-fecha", "-id"]

    def __str__(self):
        return (
            f"{self.fecha} - {self.persona} "
            f"- {self.resultado}"
        )


class ParticipacionVivienda(models.Model):

    class Rol(models.TextChoices):
        PROPIETARIO_ADMINISTRADOR = (
            "PROPIETARIO_ADMINISTRADOR",
            "Propietario administrador",
        )
        PROPIETARIO = "PROPIETARIO", "Propietario"
        ARRENDATARIO = "ARRENDATARIO", "Arrendatario"
        CONVIVIENTE = "CONVIVIENTE", "Conviviente"

    persona = models.ForeignKey(
        Persona,
        on_delete=models.PROTECT,
        related_name="participaciones",
    )

    vivienda = models.ForeignKey(
        Vivienda,
        on_delete=models.PROTECT,
        related_name="participaciones",
    )

    rol = models.CharField(
        max_length=30,
        choices=Rol.choices,
    )

    activa = models.BooleanField(default=True)

    fecha_inicio = models.DateField(
        default=timezone.localdate,
    )

    fecha_fin = models.DateField(
        null=True,
        blank=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["persona", "vivienda"],
                condition=Q(activa=True),
                name="uniq_participacion_activa",
            ),
            models.UniqueConstraint(
                fields=["vivienda"],
                condition=Q(
                    activa=True,
                    rol="PROPIETARIO_ADMINISTRADOR",
                ),
                name="uniq_admin_vivienda_activo",
            ),
        ]

    def __str__(self):
        return (
            f"{self.persona} - {self.vivienda} "
            f"({self.get_rol_display()})"
        )


# ==========================================
# ACCESO RFID - UID
# ==========================================

class CredencialUID(models.Model):

    class Estado(models.TextChoices):
        ACTIVA = "activa", "Activa"
        BLOQUEADA = "bloqueada", "Bloqueada"

    uid = models.CharField(
        max_length=64,
        unique=True,
    )

    persona = models.ForeignKey(
        Persona,
        on_delete=models.PROTECT,
        related_name="credenciales_uid",
    )

    estado = models.CharField(
        max_length=10,
        choices=Estado.choices,
        default=Estado.ACTIVA,
    )

    creada_en = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = ["id"]

    def clean(self):
        if not self.uid or len(self.uid.strip()) < 4:
            raise ValidationError({
                "uid": "El UID debe tener al menos 4 caracteres."
            })

    def save(self, *args, **kwargs):
        self.uid = self.uid.strip().upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Credencial {self.pk} ({self.estado})"


class LectorAcceso(models.Model):

    codigo = models.CharField(
        max_length=50,
        unique=True,
    )

    acceso = models.ForeignKey(
        PuntoAcceso,
        on_delete=models.PROTECT,
        related_name="lectores_uid",
    )

    clave_hash = models.CharField(
        max_length=255,
    )

    activo = models.BooleanField(
        default=True,
    )

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.codigo} - {self.acceso}"


# ==========================================
# SUMATIVA IV - INVITACIONES QR
# ==========================================

class ConfiguracionInvitacion(models.Model):
    """
    Cada terreno tiene una duracion predeterminada
    para sus nuevas invitaciones QR.
    """

    terreno = models.OneToOneField(
        Terreno,
        on_delete=models.PROTECT,
        related_name="configuracion_invitaciones",
    )

    duracion_minutos = models.PositiveIntegerField(
        default=30,
        validators=validar_duracion(),
    )

    def __str__(self):
        return (
            f"{self.terreno.nombre}: "
            f"{self.duracion_minutos} minutos"
        )


class InvitacionQR(models.Model):
    """
    Invitacion personal para un amigo.

    El codigo identifica la invitacion.
    No se debe copiar al historial de intentos
    ni mostrar a usuarios sin autorizacion.
    """

    class Estado(models.TextChoices):
        VIGENTE = "vigente", "Vigente"
        UTILIZADA = "utilizada", "Utilizada"
        REVOCADA = "revocada", "Revocada"

    nombre_invitado = models.CharField(
        max_length=120,
    )

    solicitante = models.ForeignKey(
        Persona,
        on_delete=models.PROTECT,
        related_name="invitaciones_emitidas",
    )

    acceso = models.ForeignKey(
        PuntoAcceso,
        on_delete=models.PROTECT,
        related_name="invitaciones_qr",
    )

    codigo_qr = models.CharField(
        max_length=86,
        unique=True,
        default=generar_codigo_invitacion,
        editable=False,
    )

    duracion_minutos = models.PositiveIntegerField(
        default=30,
        validators=validar_duracion(),
    )

    creada_en = models.DateTimeField(
        default=timezone.now,
        editable=False,
    )

    vence_en = models.DateTimeField(
        editable=False,
    )

    estado = models.CharField(
        max_length=12,
        choices=Estado.choices,
        default=Estado.VIGENTE,
    )

    utilizada_en = models.DateTimeField(
        null=True,
        blank=True,
    )

    revocada_en = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-creada_en", "-id"]

    def save(self, *args, **kwargs):
        # El vencimiento siempre se calcula en el servidor
        # desde la emision, no desde el ultimo ajuste.
        self.vence_en = (
            self.creada_en
            + timedelta(minutes=self.duracion_minutos)
        )

        # Si se guardan campos especificos,
        # guardar tambien el vencimiento actualizado.
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = (
                set(kwargs["update_fields"])
                | {"vence_en"}
            )

        super().save(*args, **kwargs)

    @property
    def estado_actual(self):
        if (
            self.estado == self.Estado.VIGENTE
            and self.vence_en <= timezone.now()
        ):
            return "vencida"

        return self.estado

    def __str__(self):
        return (
            f"Invitacion {self.pk} - "
            f"{self.nombre_invitado} - "
            f"{self.estado_actual}"
        )


class HistorialCambioDuracion(models.Model):
    """
    Auditoria de cambios de duracion:
    guarda quien modifico, cuando y los valores.
    """

    class Tipo(models.TextChoices):
        PREDETERMINADA = (
            "predeterminada",
            "Duracion predeterminada",
        )
        INVITACION = (
            "invitacion",
            "Duracion de invitacion",
        )

    terreno = models.ForeignKey(
        Terreno,
        on_delete=models.PROTECT,
        related_name="cambios_duracion",
    )

    invitacion = models.ForeignKey(
        InvitacionQR,
        on_delete=models.PROTECT,
        related_name="cambios_duracion",
        null=True,
        blank=True,
    )

    modificado_por = models.ForeignKey(
        Persona,
        on_delete=models.PROTECT,
        related_name="cambios_duracion_realizados",
    )

    tipo = models.CharField(
        max_length=20,
        choices=Tipo.choices,
    )

    duracion_anterior = models.PositiveIntegerField()

    duracion_nueva = models.PositiveIntegerField(
        validators=validar_duracion(),
    )

    fecha_cambio = models.DateTimeField(
        default=timezone.now,
        editable=False,
    )

    class Meta:
        ordering = ["-fecha_cambio", "-id"]

    def clean(self):
        if (
            self.invitacion_id
            and self.invitacion.acceso.terreno_id
            != self.terreno_id
        ):
            raise ValidationError({
                "invitacion": (
                    "La invitacion debe pertenecer "
                    "al terreno indicado."
                )
            })

    def __str__(self):
        return (
            f"{self.tipo}: "
            f"{self.duracion_anterior} a "
            f"{self.duracion_nueva} minutos"
        )
