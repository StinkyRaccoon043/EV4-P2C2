
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from .models import (
    Equipment,
    Persona,
    Vivienda,
    Terreno,
    PuntoAcceso,
    ParticipacionVivienda,
    Autorizacion,
    IntentoAcceso,
)

from .serializers import (
    EquipmentSerializer,
    PersonaSerializer,
    ViviendaSerializer,
    TerrenoSerializer,
    PuntoAccesoSerializer,
    AsignarPersonaSerializer,
    ParticipacionViviendaSerializer,
    IntentoAccesoSerializer,
    CrearIntentoAccesoSerializer,
    FiltrosIntentoAccesoSerializer,
)


# --------------------------------------------------
# FUNCIONES DE APOYO PARA LOS PERMISOS
# --------------------------------------------------

def obtener_persona_activa(usuario):

    return Persona.objects.filter(
        usuario=usuario,
        activo=True,
    ).first()


def exigir_persona_activa(usuario):

    persona = obtener_persona_activa(usuario)

    if persona is None:
        raise PermissionDenied(
            "El usuario no tiene una persona activa vinculada."
        )

    return persona


# --------------------------------------------------
# EQUIPOS
# --------------------------------------------------

class EquipmentViewSet(ModelViewSet):

    queryset = Equipment.objects.order_by("id")
    serializer_class = EquipmentSerializer


# --------------------------------------------------
# PERSONAS
# --------------------------------------------------

class PersonaViewSet(ModelViewSet):

    queryset = Persona.objects.order_by("id")
    serializer_class = PersonaSerializer

    def get_queryset(self):

        usuario = self.request.user

        if usuario.is_superuser:
            return Persona.objects.order_by("id")

        persona = obtener_persona_activa(usuario)

        if persona is None:
            return Persona.objects.none()

        return Persona.objects.filter(
            Q(pk=persona.pk)
            | Q(viviendas__terreno__administrador=persona)
            | Q(
                participaciones__vivienda__terreno__administrador=persona
            )
        ).distinct().order_by("id")


# --------------------------------------------------
# VIVIENDAS
# --------------------------------------------------

class ViviendaViewSet(ModelViewSet):

    queryset = Vivienda.objects.select_related(
        "terreno",
        "terreno__administrador",
    ).prefetch_related(
        "propietarios"
    ).order_by("id")

    serializer_class = ViviendaSerializer

    def get_queryset(self):

        usuario = self.request.user

        queryset = super().get_queryset()

        if usuario.is_superuser:
            return queryset

        return queryset.filter(
            terreno__administrador__usuario=usuario,
            terreno__administrador__activo=True,
            terreno__activo=True,
        )

    @action(
        detail=True,
        methods=["post"],
        url_path="asignar-persona",
        serializer_class=AsignarPersonaSerializer,
    )
    def asignar_persona(self, request, pk=None):

        vivienda = self.get_object()

        entrada = self.get_serializer(data=request.data)

        entrada.is_valid(raise_exception=True)

        persona = entrada.validated_data["persona"]
        rol = entrada.validated_data["rol"]

        fecha_inicio = entrada.validated_data.get(
            "fecha_inicio"
        )

        try:

            with transaction.atomic():

                participacion = ParticipacionVivienda.objects.create(
                    persona=persona,
                    vivienda=vivienda,
                    rol=rol,
                    **(
                        {"fecha_inicio": fecha_inicio}
                        if fecha_inicio else {}
                    )
                )

                # Sincronizar la relación anterior de propietarios.

                if rol in [
                    ParticipacionVivienda.Rol.PROPIETARIO,
                    ParticipacionVivienda.Rol.PROPIETARIO_ADMINISTRADOR,
                ]:

                    vivienda.propietarios.add(persona)

        except IntegrityError:

            return Response(
                {
                    "error": (
                        "No se pudo realizar la asignación. "
                        "La persona ya tiene una participación activa "
                        "o la vivienda ya tiene un administrador activo."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        resultado = ParticipacionViviendaSerializer(
            participacion
        )

        return Response(
            resultado.data,
            status=status.HTTP_201_CREATED
        )


# --------------------------------------------------
# TERRENOS
# --------------------------------------------------

class TerrenoViewSet(ModelViewSet):

    queryset = Terreno.objects.select_related(
        "administrador",
        "administrador__usuario",
    ).order_by("id")

    serializer_class = TerrenoSerializer

    def get_queryset(self):

        usuario = self.request.user

        queryset = super().get_queryset()

        if usuario.is_superuser:
            return queryset

        return queryset.filter(
            administrador__usuario=usuario,
            administrador__activo=True,
        )

    def perform_create(self, serializer):

        if self.request.user.is_superuser:
            serializer.save()

        else:

            persona = exigir_persona_activa(
                self.request.user
            )

            serializer.save(
                administrador=persona
            )

    def perform_update(self, serializer):

        if self.request.user.is_superuser:
            serializer.save()

        else:

            persona = exigir_persona_activa(
                self.request.user
            )

            serializer.save(
                administrador=persona
            )


# --------------------------------------------------
# PUNTOS DE ACCESO
# --------------------------------------------------

class PuntoAccesoViewSet(ModelViewSet):

    queryset = PuntoAcceso.objects.select_related(
        "terreno",
        "terreno__administrador",
        "vivienda",
    ).order_by("id")

    serializer_class = PuntoAccesoSerializer

    def get_queryset(self):

        usuario = self.request.user

        queryset = super().get_queryset()

        if usuario.is_superuser:
            return queryset

        return queryset.filter(
            terreno__administrador__usuario=usuario,
            terreno__administrador__activo=True,
            terreno__activo=True,
        )


class IntentoAccesoListCreateView(APIView):
    pagination_class = PageNumberPagination

    def get(self, request):
        filtros = FiltrosIntentoAccesoSerializer(data=request.query_params)
        filtros.is_valid(raise_exception=True)
        params = filtros.validated_data

        queryset = IntentoAcceso.objects.select_related(
            "persona",
            "acceso",
            "acceso__terreno",
        )

        if not request.user.is_superuser:
            persona = getattr(request.user, "persona", None)
            terrenos_que_administra = Terreno.objects.filter(
                administrador__usuario=request.user,
            )

            if terrenos_que_administra.exists():
                queryset = queryset.filter(
                    acceso__terreno__in=terrenos_que_administra,
                )
            elif persona is not None:
                queryset = queryset.filter(persona=persona)
            else:
                queryset = queryset.none()

        if "persona" in params:
            queryset = queryset.filter(persona_id=params["persona"])
        if "acceso" in params:
            queryset = queryset.filter(acceso_id=params["acceso"])
        if "resultado" in params:
            queryset = queryset.filter(resultado=params["resultado"])
        if "fecha_desde" in params:
            queryset = queryset.filter(
                fecha__date__gte=params["fecha_desde"],
            )
        if "fecha_hasta" in params:
            queryset = queryset.filter(
                fecha__date__lte=params["fecha_hasta"],
            )

        queryset = queryset.order_by("-fecha", "-id")
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request, view=self)
        resultado = IntentoAccesoSerializer(page, many=True)
        return paginator.get_paginated_response(resultado.data)

    def post(self, request):
        persona = getattr(request.user, "persona", None)
        if persona is None:
            return Response(
                {"detail": "El usuario no tiene una persona vinculada."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        entrada = CrearIntentoAccesoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        acceso = PuntoAcceso.objects.filter(
            pk=entrada.validated_data["acceso"],
        ).first()
        if acceso is None:
            return Response(
                {"detail": "El punto de acceso no existe."},
                status=status.HTTP_404_NOT_FOUND,
            )

        tiene_autorizacion = Autorizacion.objects.filter(
            persona=persona,
            acceso=acceso,
            activa=True,
        ).exists()
        autorizado = acceso.habilitado and tiene_autorizacion
        if autorizado:
            motivo = "Autorización vigente"
        elif not acceso.habilitado:
            motivo = "Punto de acceso deshabilitado"
        else:
            motivo = "Sin autorización activa para este acceso"

        intento = IntentoAcceso.objects.create(
            persona=persona,
            acceso=acceso,
            fecha=timezone.now(),
            resultado=(
                IntentoAcceso.Resultado.PERMITIDO
                if autorizado
                else IntentoAcceso.Resultado.DENEGADO
            ),
            motivo=motivo,
        )
        return Response(
            IntentoAccesoSerializer(intento).data,
            status=status.HTTP_201_CREATED,
        )
