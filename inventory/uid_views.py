
"""Ingreso por credencial UID para lectores autenticados de SmartConnect."""

from django.contrib.auth.hashers import check_password
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Autorizacion, CredencialUID, IntentoAcceso, LectorAcceso


class SolicitudUIDSerializer(serializers.Serializer):
    uid = serializers.CharField(
        min_length=4,
        max_length=64,
        trim_whitespace=True
    )
    acceso = serializers.IntegerField(min_value=1)


class AccesoUIDView(APIView):
    """
    Lector simulado: autenticación de dispositivo, NO JWT de residentes.

    Headers:
        X-Lector-Codigo: LECTOR-DEMO-001
        X-Lector-Clave: secreto del lector

    Body:
        {"uid": "RFID-RESIDENTE-OK", "acceso": 3}
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        codigo = request.headers.get(
            "X-Lector-Codigo", ""
        ).strip()

        clave = request.headers.get(
            "X-Lector-Clave", ""
        )

        if not codigo or not clave:
            return Response(
                {
                    "detail": "Credenciales de lector obligatorias."
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        lector = (
            LectorAcceso.objects
            .select_related("acceso", "acceso__terreno")
            .filter(codigo=codigo, activo=True)
            .first()
        )

        if lector is None or not check_password(
            clave,
            lector.clave_hash
        ):
            return Response(
                {
                    "detail": "Credenciales de lector incorrectas."
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        entrada = SolicitudUIDSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)

        params = entrada.validated_data

        if lector.acceso_id != params["acceso"]:
            return Response(
                {
                    "detail": "El lector no está vinculado a este acceso."
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        acceso = lector.acceso

        credencial = (
            CredencialUID.objects
            .select_related("persona")
            .filter(uid=params["uid"].upper())
            .first()
        )

        persona = credencial.persona if credencial else None

        if (
            not acceso.activo
            or not acceso.habilitado
            or not acceso.terreno.activo
        ):
            motivo = "Punto de acceso inactivo o deshabilitado"
            permitido = False

        elif credencial is None:
            motivo = "UID no reconocido"
            permitido = False

        elif credencial.estado != CredencialUID.Estado.ACTIVA:
            motivo = "Credencial UID bloqueada"
            permitido = False

        elif not persona.activo:
            motivo = "Titular de la credencial inactivo"
            permitido = False

        elif not Autorizacion.objects.filter(
            persona=persona,
            acceso=acceso,
            activa=True
        ).exists():
            motivo = "Sin autorización activa para este acceso"
            permitido = False

        else:
            motivo = "UID activo y autorización vigente"
            permitido = True

        with transaction.atomic():
            intento = IntentoAcceso.objects.create(
                persona=persona,
                acceso=acceso,
                fecha=timezone.now(),
                medio=IntentoAcceso.Medio.UID,
                resultado=(
                    IntentoAcceso.Resultado.PERMITIDO
                    if permitido
                    else IntentoAcceso.Resultado.DENEGADO
                ),
                motivo=motivo,
            )

        return Response(
            {
                "intento_id": intento.pk,
                "resultado": intento.resultado,
                "motivo": intento.motivo,
                "persona": (
                    persona.pk
                    if persona is not None
                    else None
                ),
                "acceso": {
                    "id": acceso.pk,
                    "nombre": acceso.nombre
                },
                "medio": intento.medio,
                "fecha": intento.fecha.isoformat(),
            },
            status=status.HTTP_201_CREATED,
        )
