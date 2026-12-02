from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from inventory.models import (
    Autorizacion,
    IntentoAcceso,
    ParticipacionVivienda,
    Persona,
    PuntoAcceso,
    Terreno,
    Vivienda,
)


PASSWORD = "TestPassword123!"
User = get_user_model()


class Command(BaseCommand):
    help = "Crea datos de demostración idempotentes para la API de accesos."

    def handle(self, *args, **options):
        personas = []
        for i in range(1, 101):
            persona, _ = Persona.objects.get_or_create(
                rut=f"{20000000 + i}-0",
                defaults={
                    "nombre": f"Persona {i:03}",
                    "apellido": "Semilla",
                    "email": f"persona{i:03}@example.com",
                },
            )
            personas.append(persona)

        viviendas = []
        accesos = []
        for i in range(1, 101):
            terreno, _ = Terreno.objects.get_or_create(
                nombre=f"Terreno demo {i:03}",
                defaults={
                    "direccion": f"Direccion demo {i:03}",
                    "administrador": personas[i - 1],
                },
            )
            vivienda, _ = Vivienda.objects.get_or_create(
                codigo_unidad=f"DEMO-{i:03}",
                defaults={
                    "direccion_interna": f"Unidad demo {i:03}",
                    "terreno": terreno,
                },
            )
            viviendas.append(vivienda)

            acceso, _ = PuntoAcceso.objects.get_or_create(
                terreno=terreno,
                codigo=f"ACCESO-{i:03}",
                defaults={
                    "nombre": f"Acceso demo {i:03}",
                    "tipo": PuntoAcceso.Tipo.PORTON,
                    "alcance": PuntoAcceso.Alcance.COMUN,
                    "habilitado": True,
                },
            )
            accesos.append(acceso)

        acceso_prueba = accesos[0]

        residente_ok = self._crear_perfil(
            "residente_ok",
            "11000000-1",
            "Residente",
            "Con permiso",
        )
        self._asignar_vivienda(residente_ok, viviendas[0])

        residente_sin_permiso = self._crear_perfil(
            "residente_sin_permiso",
            "11000000-2",
            "Residente",
            "Sin permiso",
        )
        self._asignar_vivienda(residente_sin_permiso, viviendas[1])

        trabajador_ok = self._crear_perfil(
            "trabajador_ok",
            "11000000-3",
            "Trabajador",
            "Autorizado",
        )
        trabajador_ok.viviendas.clear()
        trabajador_ok.participaciones.filter(activa=True).update(
            activa=False,
            fecha_fin=timezone.localdate(),
        )

        admin_user = self._crear_usuario(
            "admin_terreno",
            "admin_terreno@example.com",
        )
        admin_persona = personas[0]
        self._vincular_usuario(admin_persona, admin_user)

        self._activar_autorizacion(residente_ok, acceso_prueba)
        self._activar_autorizacion(trabajador_ok, acceso_prueba)
        Autorizacion.objects.filter(
            persona=residente_sin_permiso,
            acceso=acceso_prueba,
        ).delete()

        for i in range(1, 20):
            fecha = timezone.make_aware(
                datetime(2026, 1, 1, 12, 0) - timedelta(days=i),
            )
            IntentoAcceso.objects.get_or_create(
                persona=admin_persona,
                acceso=acceso_prueba,
                fecha=fecha,
                defaults={
                    "resultado": (
                        IntentoAcceso.Resultado.PERMITIDO
                        if i % 2
                        else IntentoAcceso.Resultado.DENEGADO
                    ),
                    "motivo": "Intento histórico de demostración",
                },
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Semillas listas. Contraseña para los cuatro usuarios: "
                f"{PASSWORD}"
            )
        )

    def _crear_usuario(self, username, email):
        usuario, creado = User.objects.get_or_create(
            username=username,
            defaults={"email": email},
        )
        if creado:
            usuario.set_password(PASSWORD)
            usuario.save(update_fields=["password"])
        return usuario

    def _crear_perfil(self, username, rut, nombre, apellido):
        usuario = self._crear_usuario(
            username,
            f"{username}@example.com",
        )
        persona, _ = Persona.objects.get_or_create(
            rut=rut,
            defaults={
                "nombre": nombre,
                "apellido": apellido,
                "email": f"{username}@example.com",
                "usuario": usuario,
            },
        )
        self._vincular_usuario(persona, usuario)
        return persona

    @staticmethod
    def _vincular_usuario(persona, usuario):
        if persona.usuario_id != usuario.pk:
            persona.usuario = usuario
            persona.save(update_fields=["usuario"])

    @staticmethod
    def _asignar_vivienda(persona, vivienda):
        vivienda.propietarios.add(persona)
        participacion, _ = ParticipacionVivienda.objects.get_or_create(
            persona=persona,
            vivienda=vivienda,
            defaults={
                "rol": ParticipacionVivienda.Rol.PROPIETARIO,
                "activa": True,
            },
        )
        if not participacion.activa:
            participacion.activa = True
            participacion.fecha_fin = None
            participacion.save(update_fields=["activa", "fecha_fin"])

    @staticmethod
    def _activar_autorizacion(persona, acceso):
        autorizacion, _ = Autorizacion.objects.get_or_create(
            persona=persona,
            acceso=acceso,
            defaults={"activa": True},
        )
        if not autorizacion.activa:
            autorizacion.activa = True
            autorizacion.save(update_fields=["activa"])
