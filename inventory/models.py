
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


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
                "vivienda": "Un acceso común no debe asociarse a una vivienda."
            })

        if self.alcance == self.Alcance.PRIVADO and not self.vivienda_id:
            raise ValidationError({
                "vivienda": "Un acceso privado debe pertenecer a una vivienda."
            })

        if self.vivienda_id and self.vivienda.terreno_id != self.terreno_id:
            raise ValidationError({
                "vivienda": "La vivienda debe pertenecer al mismo terreno."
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

    # Nuevo: identificar el medio de ingreso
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

    class Meta:
        ordering = ["-fecha", "-id"]

    def __str__(self):
        return f"{self.fecha} - {self.persona} - {self.resultado}"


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
# NUEVOS MODELOS SUMATIVA IV - ACCESO RFID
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
