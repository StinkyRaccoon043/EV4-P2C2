
"""Operaciones de invitaciones QR de SmartConnect (Sumativa IV).

Rutas esperadas en config/urls.py (se agregaran en el siguiente paso).
El canje publico usa el codigo QR como credencial y nunca requiere JWT.
"""

from io import BytesIO
from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone

from rest_framework import serializers, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from .models import (
    Autorizacion,
    ConfiguracionInvitacion,
    HistorialCambioDuracion,
    IntentoAcceso,
    InvitacionQR,
    ParticipacionVivienda,
    Persona,
    PuntoAcceso,
    Terreno,
)


# --------------------------------------------------
# VALIDACIONES Y PERMISOS
# --------------------------------------------------

class CrearInvitacionSerializer(serializers.Serializer):
    nombre_invitado = serializers.CharField(
        min_length=3, max_length=120, trim_whitespace=True
    )
    acceso = serializers.IntegerField(min_value=1)


class DuracionSerializer(serializers.Serializer):
    duracion_minutos = serializers.IntegerField(min_value=1, max_value=1440)


class CanjeQRSerializer(serializers.Serializer):
    codigo_qr = serializers.CharField(min_length=1, max_length=86)
    acceso = serializers.IntegerField(min_value=1)


class FiltrosInvitacionSerializer(serializers.Serializer):
    acceso = serializers.IntegerField(min_value=1, required=False)
    estado = serializers.ChoiceField(
        choices=InvitacionQR.Estado.choices, required=False
    )
    ordering = serializers.ChoiceField(
        choices=["creada_en", "-creada_en", "id", "-id"],
        default="-creada_en",
    )


def persona_activa(usuario):
    persona = Persona.objects.filter(
        usuario=usuario,
        activo=True
    ).first()

    if persona is None:
        raise PermissionDenied(
            "El usuario no tiene una persona activa vinculada."
        )

    return persona


def es_admin_terreno(persona, terreno):
    return bool(
        terreno.activo
        and terreno.administrador_id == persona.pk
    )


def puede_invitar(persona, acceso):
    """
    El administrador gestiona su terreno.
    El propietario administrador solo puede invitar
    a accesos sobre los que tiene autoridad.
    """

    if es_admin_terreno(persona, acceso.terreno):
        return True

    participaciones = ParticipacionVivienda.objects.filter(
        persona=persona,
        activa=True,
        rol=ParticipacionVivienda.Rol.PROPIETARIO_ADMINISTRADOR,
        vivienda__terreno_id=acceso.terreno_id,
    )

    if acceso.vivienda_id is not None:
        return participaciones.filter(
            vivienda_id=acceso.vivienda_id
        ).exists()

    return (
        participaciones.exists()
        and Autorizacion.objects.filter(
            persona=persona,
            acceso=acceso,
            activa=True
        ).exists()
    )


def puede_gestionar(persona, invitacion):
    return (
        invitacion.solicitante_id == persona.pk
        or es_admin_terreno(
            persona,
            invitacion.acceso.terreno
        )
    )


def invitaciones_visibles(persona):
    return InvitacionQR.objects.select_related(
        "solicitante",
        "acceso",
        "acceso__terreno"
    ).filter(
        Q(solicitante=persona)
        | Q(
            acceso__terreno__administrador=persona,
            acceso__terreno__activo=True
        )
    ).distinct()


def presentar_invitacion(
    invitacion,
    request,
    incluir_codigo=False
):
    respuesta = {
        "id": invitacion.pk,
        "nombre_invitado": invitacion.nombre_invitado,
        "acceso": invitacion.acceso_id,
        "solicitante": invitacion.solicitante_id,
        "duracion_minutos": invitacion.duracion_minutos,
        "creada_en": invitacion.creada_en.isoformat(),
        "vence_en": invitacion.vence_en.isoformat(),
        "estado": invitacion.estado_actual,
        "link_qr": request.build_absolute_uri(
            reverse(
                "invitacion-qr",
                kwargs={"pk": invitacion.pk}
            )
        ),
    }

    if incluir_codigo:
        respuesta["codigo_qr"] = invitacion.codigo_qr

    return respuesta


# --------------------------------------------------
# CREACION Y LISTADO DE INVITACIONES (JWT)
# --------------------------------------------------

class InvitacionesListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        persona = persona_activa(request.user)

        filtros = FiltrosInvitacionSerializer(
            data=request.query_params
        )
        filtros.is_valid(raise_exception=True)
        valores = filtros.validated_data

        queryset = invitaciones_visibles(persona)

        if "acceso" in valores:
            queryset = queryset.filter(
                acceso_id=valores["acceso"]
            )

        if "estado" in valores:
            queryset = queryset.filter(
                estado=valores["estado"]
            )

        orden = valores["ordering"]

        desempate = (
            "id"
            if not orden.startswith("-")
            else "-id"
        )

        queryset = queryset.order_by(
            orden,
            desempate
        )

        paginador = PageNumberPagination()

        pagina = paginador.paginate_queryset(
            queryset,
            request,
            view=self
        )

        return paginador.get_paginated_response(
            [
                presentar_invitacion(i, request)
                for i in pagina
            ]
        )

    def post(self, request):
        persona = persona_activa(request.user)

        serializer = CrearInvitacionSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        datos = serializer.validated_data

        acceso = get_object_or_404(
            PuntoAcceso.objects.select_related(
                "terreno"
            ),
            pk=datos["acceso"]
        )

        if not puede_invitar(persona, acceso):
            raise PermissionDenied(
                "No tienes autoridad para invitar a este acceso."
            )

        if not (
            acceso.activo
            and acceso.habilitado
            and acceso.terreno.activo
        ):
            return Response(
                {
                    "detail": "El acceso no esta disponible."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        configuracion, _ = (
            ConfiguracionInvitacion.objects.get_or_create(
                terreno=acceso.terreno,
                defaults={
                    "duracion_minutos": 30
                },
            )
        )

        invitacion = InvitacionQR.objects.create(
            nombre_invitado=datos["nombre_invitado"],
            solicitante=persona,
            acceso=acceso,
            duracion_minutos=configuracion.duracion_minutos,
        )

        return Response(
            presentar_invitacion(
                invitacion,
                request,
                incluir_codigo=True
            ),
            status=status.HTTP_201_CREATED,
        )


class InvitacionDetalleView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        persona = persona_activa(request.user)

        invitacion = get_object_or_404(
            invitaciones_visibles(persona),
            pk=pk
        )

        return Response(
            presentar_invitacion(
                invitacion,
                request,
                incluir_codigo=True
            )
        )


# --------------------------------------------------
# IMAGEN QR: SOLO SOLICITANTE O ADMINISTRADOR
# --------------------------------------------------

class InvitacionImagenQRView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        persona = persona_activa(request.user)

        invitacion = get_object_or_404(
            invitaciones_visibles(persona),
            pk=pk
        )

        try:
            import qrcode
        except ImportError:
            return Response(
                {
                    "detail": (
                        "Falta instalar qrcode[pil] "
                        "en el servidor."
                    )
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        imagen = qrcode.make(
            invitacion.codigo_qr
        )

        buffer = BytesIO()

        imagen.save(
            buffer,
            format="PNG"
        )

        respuesta = HttpResponse(
            buffer.getvalue(),
            content_type="image/png"
        )

        respuesta["Cache-Control"] = "private, no-store"
        respuesta["X-Content-Type-Options"] = "nosniff"

        return respuesta


# --------------------------------------------------
# CONFIGURACION: SOLO ADMINISTRADOR DEL TERRENO
# --------------------------------------------------

class ConfiguracionInvitacionesView(APIView):
    permission_classes = [IsAuthenticated]

    def _obtener(self, request, terreno_id):
        persona = persona_activa(
            request.user
        )

        terreno = get_object_or_404(
            Terreno,
            pk=terreno_id
        )

        if not es_admin_terreno(
            persona,
            terreno
        ):
            raise PermissionDenied(
                "Solo el administrador de este terreno "
                "puede cambiar la duracion."
            )

        configuracion, _ = (
            ConfiguracionInvitacion.objects.get_or_create(
                terreno=terreno,
                defaults={
                    "duracion_minutos": 30
                }
            )
        )

        return persona, terreno, configuracion

    def get(self, request, terreno_id):
        _, terreno, config = self._obtener(
            request,
            terreno_id
        )

        return Response({
            "terreno": terreno.pk,
            "duracion_minutos": config.duracion_minutos
        })

    @transaction.atomic
    def patch(self, request, terreno_id):
        persona, terreno, configuracion = self._obtener(
            request,
            terreno_id
        )

        entrada = DuracionSerializer(
            data=request.data
        )
        entrada.is_valid(raise_exception=True)

        nuevo = entrada.validated_data[
            "duracion_minutos"
        ]

        configuracion = (
            ConfiguracionInvitacion.objects
            .select_for_update()
            .get(pk=configuracion.pk)
        )

        anterior = configuracion.duracion_minutos

        if nuevo != anterior:
            configuracion.duracion_minutos = nuevo
            configuracion.save(
                update_fields=[
                    "duracion_minutos"
                ]
            )

            HistorialCambioDuracion.objects.create(
                terreno=terreno,
                modificado_por=persona,
                tipo=(
                    HistorialCambioDuracion
                    .Tipo.PREDETERMINADA
                ),
                duracion_anterior=anterior,
                duracion_nueva=nuevo,
            )

        return Response({
            "terreno": terreno.pk,
            "duracion_minutos": nuevo
        })


# --------------------------------------------------
# AJUSTE DE DURACION DE INVITACIONES
# --------------------------------------------------

class InvitacionDuracionView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def patch(self, request, pk):
        persona = persona_activa(
            request.user
        )

        invitacion = get_object_or_404(
            InvitacionQR.objects
            .select_related("acceso__terreno")
            .select_for_update(),
            pk=pk
        )

        if not es_admin_terreno(
            persona,
            invitacion.acceso.terreno
        ):
            raise PermissionDenied(
                "Solo el administrador puede "
                "ajustar esta invitacion."
            )

        if (
            invitacion.estado_actual
            != InvitacionQR.Estado.VIGENTE
        ):
            return Response(
                {
                    "detail": (
                        "Solo se puede ajustar una "
                        "invitacion vigente."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        entrada = DuracionSerializer(
            data=request.data
        )
        entrada.is_valid(raise_exception=True)

        nuevo = entrada.validated_data[
            "duracion_minutos"
        ]

        if (
            invitacion.creada_en
            + timedelta(minutes=nuevo)
            <= timezone.now()
        ):
            return Response(
                {
                    "detail": (
                        "La nueva duracion dejaria "
                        "la invitacion vencida."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        anterior = invitacion.duracion_minutos

        if nuevo != anterior:
            invitacion.duracion_minutos = nuevo

            invitacion.save(
                update_fields=[
                    "duracion_minutos"
                ]
            )

            HistorialCambioDuracion.objects.create(
                terreno=invitacion.acceso.terreno,
                invitacion=invitacion,
                modificado_por=persona,
                tipo=(
                    HistorialCambioDuracion
                    .Tipo.INVITACION
                ),
                duracion_anterior=anterior,
                duracion_nueva=nuevo,
            )

        return Response(
            presentar_invitacion(
                invitacion,
                request
            )
        )


# --------------------------------------------------
# REVOCACION DE INVITACIONES
# --------------------------------------------------

class InvitacionRevocarView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):
        persona = persona_activa(
            request.user
        )

        invitacion = get_object_or_404(
            InvitacionQR.objects
            .select_related("acceso__terreno")
            .select_for_update(),
            pk=pk
        )

        if not puede_gestionar(
            persona,
            invitacion
        ):
            raise PermissionDenied(
                "No tienes permiso para revocar "
                "esta invitacion."
            )

        if (
            invitacion.estado_actual
            != InvitacionQR.Estado.VIGENTE
        ):
            return Response(
                {
                    "detail": (
                        "Solo se puede revocar una "
                        "invitacion vigente."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        invitacion.estado = (
            InvitacionQR.Estado.REVOCADA
        )

        invitacion.revocada_en = timezone.now()

        invitacion.save(
            update_fields=[
                "estado",
                "revocada_en"
            ]
        )

        return Response({
            "id": invitacion.pk,
            "estado": invitacion.estado
        })


# --------------------------------------------------
# CONTROL DE SOLICITUDES PUBLICAS
# --------------------------------------------------

class CanjeQRThrottle(SimpleRateThrottle):
    scope = "canje_qr"
    rate = "10/min"

    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }


# --------------------------------------------------
# CANJE PUBLICO DEL CODIGO QR
# --------------------------------------------------

class CanjeInvitacionQRView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [CanjeQRThrottle]

    @staticmethod
    def _registrar_denegado(
        acceso,
        invitacion,
        motivo
    ):
        intento = IntentoAcceso.objects.create(
            persona=None,
            acceso=acceso,
            medio=IntentoAcceso.Medio.QR,
            resultado=(
                IntentoAcceso.Resultado.DENEGADO
            ),
            motivo=motivo,
            invitacion=invitacion,
            solicitante=(
                invitacion.solicitante
                if invitacion
                else None
            ),
            nombre_invitado=(
                invitacion.nombre_invitado
                if invitacion
                else ""
            ),
        )

        return intento

    @transaction.atomic
    def post(self, request):
        entrada = CanjeQRSerializer(
            data=request.data
        )
        entrada.is_valid(raise_exception=True)

        datos = entrada.validated_data

        acceso = get_object_or_404(
            PuntoAcceso.objects.select_related(
                "terreno"
            ),
            pk=datos["acceso"]
        )

        invitacion = (
            InvitacionQR.objects
            .select_related("solicitante")
            .filter(
                codigo_qr=datos["codigo_qr"]
            )
            .first()
        )

        motivo = None
        ahora = timezone.now()

        if invitacion is None:
            motivo = "Codigo QR invalido"

        elif invitacion.acceso_id != acceso.pk:
            motivo = (
                "El QR no corresponde a este acceso"
            )

        elif (
            invitacion.estado
            == InvitacionQR.Estado.REVOCADA
        ):
            motivo = "Invitacion revocada"

        elif (
            invitacion.estado
            == InvitacionQR.Estado.UTILIZADA
        ):
            motivo = "Invitacion ya utilizada"

        elif invitacion.vence_en <= ahora:
            motivo = "Invitacion vencida"

        elif not (
            acceso.activo
            and acceso.habilitado
            and acceso.terreno.activo
        ):
            motivo = (
                "Acceso inactivo o deshabilitado"
            )

        if motivo is None:
            # Solo una solicitud puede transformar
            # la invitacion vigente en utilizada.
            actualizados = (
                InvitacionQR.objects.filter(
                    pk=invitacion.pk,
                    estado=InvitacionQR.Estado.VIGENTE,
                    vence_en__gt=timezone.now(),
                ).update(
                    estado=InvitacionQR.Estado.UTILIZADA,
                    utilizada_en=timezone.now(),
                )
            )

            if actualizados != 1:
                motivo = (
                    "Invitacion ya utilizada o vencida"
                )

        if motivo is not None:
            intento = self._registrar_denegado(
                acceso,
                invitacion,
                motivo
            )

            return Response(
                {
                    "intento_id": intento.pk,
                    "resultado": intento.resultado,
                    "motivo": intento.motivo,
                    "invitacion_estado": (
                        invitacion.estado_actual
                        if invitacion
                        else None
                    ),
                },
                status=status.HTTP_201_CREATED,
            )

        intento = IntentoAcceso.objects.create(
            persona=None,
            acceso=acceso,
            medio=IntentoAcceso.Medio.QR,
            resultado=(
                IntentoAcceso.Resultado.PERMITIDO
            ),
            motivo="Invitacion vigente",
            invitacion=invitacion,
            nombre_invitado=invitacion.nombre_invitado,
            solicitante=invitacion.solicitante,
        )

        return Response(
            {
                "intento_id": intento.pk,
                "resultado": intento.resultado,
                "motivo": intento.motivo,
                "persona": {
                    "nombre": invitacion.nombre_invitado,
                    "tipo": "invitado",
                },
                "acceso": {
                    "id": acceso.pk,
                    "nombre": acceso.nombre
                },
                "invitacion_estado": "utilizada",
            },
            status=status.HTTP_201_CREATED,
        )


# --------------------------------------------------
# CONSULTAR VIGENCIA SIN CONSUMIR QR
# --------------------------------------------------

class VigenciaQRView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [CanjeQRThrottle]

    def get(self, request):
        codigo = request.query_params.get(
            "codigo_qr",
            ""
        ).strip()

        if not codigo:
            return Response(
                {
                    "detail": "Se requiere codigo_qr."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        invitacion = (
            InvitacionQR.objects.select_related(
                "acceso__terreno"
            )
            .filter(codigo_qr=codigo)
            .first()
        )

        vigente = bool(
            invitacion
            and (
                invitacion.estado_actual
                == InvitacionQR.Estado.VIGENTE
            )
            and invitacion.acceso.activo
            and invitacion.acceso.habilitado
            and invitacion.acceso.terreno.activo
        )

        return Response({
            "vigente": vigente
        })
