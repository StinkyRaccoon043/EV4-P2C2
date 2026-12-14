
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class InfoProyectoView(APIView):
    """
    Endpoint público con información general de SmartConnect.
    No requiere JWT y devuelve un objeto JSON.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(
            {
                "autor": [
                    "Sofía Pizarro Bruna",
                    "Lucas Rojas Araos",
                ],
                "asignatura": "Programación Back End",
                "proyecto": "SmartConnect",
                "descripcion": (
                    "API RESTful para administrar personas, "
                    "terrenos, viviendas y puntos de acceso, "
                    "con autorización e historial de ingresos."
                ),
                "version": "1.0",
            }
        )
