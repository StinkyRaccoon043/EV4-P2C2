# EV4-P2C2

## Datos de demostración

Aplica las migraciones y carga las semillas idempotentes:

```powershell
python manage.py migrate
python manage.py seed
```

El comando crea 100 personas, terrenos, viviendas y puntos de acceso, además
de los usuarios `residente_ok`, `residente_sin_permiso`, `trabajador_ok` y
`admin_terreno`. La contraseña de prueba para estos cuatro usuarios es
`TestPassword123!`. El alias `seed_data` sigue disponible.

El endpoint `POST /api/intentos-acceso/` recibe únicamente `acceso`; la
persona, el resultado y el motivo se determinan en el servidor. El historial
se consulta en `GET /api/intentos-acceso/`, con filtros `persona`, `acceso`,
`resultado`, `fecha_desde` y `fecha_hasta`, y paginación de 10 registros.
Los endpoints de listado usan también esa paginación predeterminada.