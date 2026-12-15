# EV4-P2C2

API REST de administración de accesos, personas, viviendas, terrenos e invitaciones QR.

## Instalación local

Requiere Python instalado. En PowerShell, desde la raíz del proyecto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Configuración

La configuración del proyecto está en `config/settings.py`. Antes de usarlo,
reemplaza el valor de ejemplo de `SECRET_KEY` por una clave de desarrollo
propia. No uses ni publiques claves o credenciales de producción. La base de
datos local configurada es SQLite (`db.sqlite3`).

## Migraciones y ejecución

Aplica las migraciones y, si quieres cargar los datos de prueba, ejecuta las
semillas:

```powershell
python manage.py migrate
python manage.py seed
```

`seed` es idempotente y crea datos de demostración, incluidos 100 personas,
terrenos, viviendas y puntos de acceso, además de intentos de acceso históricos.
El alias `seed_data` también está disponible.

Para probar las credenciales RFID después de cargar los datos:

```powershell
python manage.py seed_uid_demo
```

Al crear el lector por primera vez, el comando muestra su clave privada en la
consola. Guárdala de forma segura; `python manage.py seed_uid_demo --rotar-clave`
genera una clave nueva.

Inicia el servidor local con:

```powershell
python manage.py runserver
```

La API local queda disponible en `http://127.0.0.1:8000/api/`.

## Cuentas locales de prueba

Las semillas crean estas cuatro cuentas. Todas usan la contraseña
`TestPassword123!`.

| Usuario | Caso de prueba |
| --- | --- |
| `residente_ok` | Residente con autorización de acceso |
| `residente_sin_permiso` | Residente sin autorización de acceso |
| `trabajador_ok` | Trabajador autorizado |
| `admin_terreno` | Cuenta vinculada a la persona administradora del terreno |

Estas credenciales son únicamente para desarrollo local; no las uses en producción.

## URL base de AWS

La URL base de la API desplegada es:

```text
http://54.88.60.110/api/
```

Por ejemplo, la información del proyecto está en
`http://54.88.60.110/api/info/` y la obtención de tokens JWT en
`http://54.88.60.110/api/token/`. Esta dirección usa HTTP sin cifrado TLS;
no envíes credenciales reales ni datos sensibles a través de ella.

## Intentos de acceso

`POST /api/intentos-acceso/` recibe únicamente `acceso`; la persona, el
resultado y el motivo se determinan en el servidor. El historial se consulta
con `GET /api/intentos-acceso/`, que admite los filtros `persona`, `acceso`,
`resultado`, `fecha_desde` y `fecha_hasta`. Los listados usan paginación de
10 registros.
