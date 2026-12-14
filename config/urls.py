
from django.contrib import admin
from django.urls import include, path

from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
)

from inventory.info_views import InfoProyectoView
from inventory.uid_views import AccesoUIDView

from inventory.qr_views import (
    InvitacionesListCreateView,
    InvitacionDetalleView,
    InvitacionImagenQRView,
    ConfiguracionInvitacionesView,
    InvitacionDuracionView,
    InvitacionRevocarView,
    CanjeInvitacionQRView,
    VigenciaQRView,
)

from inventory.views import (
    EquipmentViewSet,
    PersonaViewSet,
    ViviendaViewSet,
    TerrenoViewSet,
    PuntoAccesoViewSet,
    IntentoAccesoListCreateView,
)


# ==========================================
# ROUTER - RECURSOS EXISTENTES
# ==========================================

router = DefaultRouter()

router.register(
    "equipos",
    EquipmentViewSet,
    basename="equipo",
)

router.register(
    "personas",
    PersonaViewSet,
    basename="persona",
)

router.register(
    "viviendas",
    ViviendaViewSet,
    basename="vivienda",
)

router.register(
    "terrenos",
    TerrenoViewSet,
    basename="terreno",
)

router.register(
    "puntos-acceso",
    PuntoAccesoViewSet,
    basename="punto-acceso",
)


# ==========================================
# RUTAS DE SMARTCONNECT
# ==========================================

urlpatterns = [

    # --------------------------------------
    # ADMINISTRACION DJANGO
    # --------------------------------------

    path(
        "admin/",
        admin.site.urls,
    ),

    # --------------------------------------
    # INFORMACION DEL PROYECTO
    # --------------------------------------

    path(
        "api/info/",
        InfoProyectoView.as_view(),
        name="api-info",
    ),

    # --------------------------------------
    # AUTENTICACION JWT
    # --------------------------------------

    path(
        "api/token/",
        TokenObtainPairView.as_view(),
        name="token_obtain_pair",
    ),

    path(
        "api/token/refresh/",
        TokenRefreshView.as_view(),
        name="token_refresh",
    ),

    path(
        "api/token/verify/",
        TokenVerifyView.as_view(),
        name="token_verify",
    ),

    # --------------------------------------
    # HISTORIAL DE INTENTOS DE ACCESO
    # --------------------------------------

    path(
        "api/intentos-acceso/",
        IntentoAccesoListCreateView.as_view(),
        name="intentos-acceso",
    ),

    # --------------------------------------
    # ACCESO RFID - UID
    # --------------------------------------

    path(
        "api/accesos/uid/",
        AccesoUIDView.as_view(),
        name="accesos-uid",
    ),

    # --------------------------------------
    # INVITACIONES QR
    # --------------------------------------

    # Crear y listar invitaciones
    path(
        "api/invitaciones/",
        InvitacionesListCreateView.as_view(),
        name="invitaciones",
    ),

    # Consultar vigencia del QR sin consumirlo
    path(
        "api/invitaciones/consultar/",
        VigenciaQRView.as_view(),
        name="invitacion-vigencia",
    ),

    # Consultar una invitacion especifica
    path(
        "api/invitaciones/<int:pk>/",
        InvitacionDetalleView.as_view(),
        name="invitacion-detalle",
    ),

    # Obtener la imagen del codigo QR
    path(
        "api/invitaciones/<int:pk>/qr/",
        InvitacionImagenQRView.as_view(),
        name="invitacion-qr",
    ),

    # Modificar duracion de una invitacion
    path(
        "api/invitaciones/<int:pk>/duracion/",
        InvitacionDuracionView.as_view(),
        name="invitacion-duracion",
    ),

    # Revocar una invitacion
    path(
        "api/invitaciones/<int:pk>/revocar/",
        InvitacionRevocarView.as_view(),
        name="invitacion-revocar",
    ),

    # Configurar duracion predeterminada
    # para las invitaciones de un terreno
    path(
        "api/terrenos/<int:terreno_id>/configuracion-invitaciones/",
        ConfiguracionInvitacionesView.as_view(),
        name="configuracion-invitaciones",
    ),

    # Canjear una invitacion QR sin JWT
    path(
        "api/accesos/invitacion/",
        CanjeInvitacionQRView.as_view(),
        name="accesos-invitacion",
    ),

    # --------------------------------------
    # RESTO DE RECURSOS EXISTENTES
    # --------------------------------------

    path(
        "api/",
        include(router.urls),
    ),
]
