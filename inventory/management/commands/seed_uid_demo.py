
"""Crea credenciales RFID de demostración y un lector seguro."""

import secrets

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError

from inventory.models import (
    Autorizacion,
    CredencialUID,
    LectorAcceso,
    Persona,
    PuntoAcceso,
)


class Command(BaseCommand):
    help = (
        "Prepara tarjetas RFID permitida y bloqueada, "
        "sin duplicar registros."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--rotar-clave",
            action="store_true",
            help="Genera una nueva clave privada para el lector.",
        )

    def handle(self, *args, **options):

        # Buscar el acceso creado por las semillas anteriores.
        acceso = PuntoAcceso.objects.filter(
            codigo="ACCESO-001",
            terreno__nombre="Terreno demo 001",
        ).first()

        if acceso is None:
            raise CommandError(
                "No existe el acceso de demostración. "
                "Ejecuta primero: python manage.py seed_demo"
            )

        # Buscar los usuarios de prueba existentes.
        residente_ok = Persona.objects.filter(
            usuario__username="residente_ok"
        ).first()

        residente_bloqueado = Persona.objects.filter(
            usuario__username="residente_sin_permiso"
        ).first()

        if residente_ok is None or residente_bloqueado is None:
            raise CommandError(
                "Faltan usuarios de demostración. "
                "Ejecuta primero: python manage.py seed_demo"
            )

        # Garantizar la autorización del residente permitido.
        Autorizacion.objects.update_or_create(
            persona=residente_ok,
            acceso=acceso,
            defaults={"activa": True},
        )

        # Tarjeta RFID autorizada.
        CredencialUID.objects.update_or_create(
            uid="RFID-RESIDENTE-OK",
            defaults={
                "persona": residente_ok,
                "estado": CredencialUID.Estado.ACTIVA,
            },
        )

        # Tarjeta RFID bloqueada.
        CredencialUID.objects.update_or_create(
            uid="RFID-RESIDENTE-BLOQ",
            defaults={
                "persona": residente_bloqueado,
                "estado": CredencialUID.Estado.BLOQUEADA,
            },
        )

        self.stdout.write(
            "Tarjeta RFID-RESIDENTE-OK: ACTIVA"
        )
        self.stdout.write(
            "Tarjeta RFID-RESIDENTE-BLOQ: BLOQUEADA"
        )

        # Buscar el lector simulado.
        lector = LectorAcceso.objects.filter(
            codigo="LECTOR-DEMO-001"
        ).first()

        if lector is None:

            nueva_clave = secrets.token_urlsafe(32)

            lector = LectorAcceso.objects.create(
                codigo="LECTOR-DEMO-001",
                acceso=acceso,
                clave_hash=make_password(nueva_clave),
                activo=True,
            )

            self.stdout.write(
                self.style.WARNING(
                    "CLAVE PRIVADA DEL LECTOR: "
                    + nueva_clave
                )
            )

        elif options["rotar_clave"]:

            nueva_clave = secrets.token_urlsafe(32)

            lector.acceso = acceso
            lector.clave_hash = make_password(nueva_clave)
            lector.activo = True

            lector.save(
                update_fields=[
                    "acceso",
                    "clave_hash",
                    "activo",
                ]
            )

            self.stdout.write(
                self.style.WARNING(
                    "NUEVA CLAVE PRIVADA DEL LECTOR: "
                    + nueva_clave
                )
            )

        else:

            self.stdout.write(
                "El lector ya existe y conserva su clave."
            )

            self.stdout.write(
                "Si olvidaste la clave, ejecuta: "
                "python manage.py seed_uid_demo --rotar-clave"
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Semillas UID creadas correctamente."
            )
        )

        self.stdout.write(
            f"Lector: {lector.codigo}"
        )

        self.stdout.write(
            f"Acceso asociado: {acceso.pk}"
        )

        self.stdout.write(
            "Los datos pueden cargarse nuevamente "
            "sin crear duplicados."
        )
