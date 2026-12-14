from rest_framework import status
from rest_framework.test import APITestCase


class InfoProyectoTests(APITestCase):

    def test_info_es_publico(self):
        response = self.client.get("/api/info/")

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["proyecto"],
            "SmartConnect",
        )

        self.assertIn("autor", response.data)
        self.assertIn("asignatura", response.data)
        self.assertIn("descripcion", response.data)
        self.assertIn("version", response.data)

        self.assertIsInstance(
            response.data["autor"],
            list,
        )

    def test_info_no_requiere_token_valido(self):
        self.client.credentials(
            HTTP_AUTHORIZATION="Bearer token_invalido"
        )

        response = self.client.get("/api/info/")

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )