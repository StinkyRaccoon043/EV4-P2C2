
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
from inventory.views import (
    EquipmentViewSet,
    PersonaViewSet,
    ViviendaViewSet,
    TerrenoViewSet,
    PuntoAccesoViewSet,
    IntentoAccesoListCreateView,
)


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


urlpatterns = [
    path("admin/", admin.site.urls),

    path(
        "api/info/",
        InfoProyectoView.as_view(),
        name="api-info",
    ),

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

    path(
        "api/intentos-acceso/",
        IntentoAccesoListCreateView.as_view(),
        name="intentos-acceso",
    ),

    # Nueva funcionalidad Sumativa 4: acceso por UID
    path(
        "api/accesos/uid/",
        AccesoUIDView.as_view(),
        name="accesos-uid",
    ),

    path(
        "api/",
        include(router.urls),
    ),
]
