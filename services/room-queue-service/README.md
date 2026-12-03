# room-queue-service

Lógica de negocio de las salas: creación, identidades temporales sin registro, cola de reproducción y votos. Emite los tokens JWT que usan los demás servicios.

- Puerto: **8002**
- Documentación interactiva: `http://localhost:8002/docs`

## Endpoints

| Método | Ruta | Descripción | Auth |
|---|---|---|---|
| POST | `/api/salas` | Crea una sala con código único de 6 caracteres | No |
| GET | `/api/salas/{codigo}` | Datos públicos de la sala | No |
| POST | `/api/salas/{codigo}/unirse` | Ingreso anónimo: apodo (propio o automático) y token | No |
| PATCH | `/api/salas/{codigo}/participantes/yo` | Cambia el apodo y emite un token nuevo | Sí |
| GET | `/api/salas/{codigo}/participantes` | Participantes registrados | Sí |
| GET | `/api/salas/{codigo}/cola` | Cola ordenada con el voto propio | Sí |
| POST | `/api/salas/{codigo}/cola` | Agrega una canción del catálogo | Sí |
| PUT / DELETE | `/api/salas/{codigo}/cola/{id_elemento}/voto` | Vota +1 / −1 o retira el voto | Sí |
| POST | `/internal/salas/{id_sala}/siguiente` | Saca la canción de mayor puntaje (uso interno) | Clave interna |
| GET | `/salud` | Estado del servicio y de Redis | No |

Formato completo de cuerpos y respuestas: [`docs/contratos.md`](../../docs/contratos.md).

## Reglas que implementa

- Código de sala de 6 caracteres sin ambiguos, único entre salas activas.
- Apodo de 3 a 20 caracteres, sin HTML, único en la sala sin distinguir mayúsculas.
- Máximo 50 participantes conectados por sala.
- Cola de máximo 50 canciones, 5 pendientes por participante y sin duplicados.
- Orden por puntaje descendente; en empate gana la agregada primero (`puntaje × 1 000 000 − secuencia` en un Sorted Set).
- Altas, votos y avances se ejecutan con scripts Lua atómicos para que votos simultáneos nunca se pisen.
- Límites: 5 altas por minuto y 10 votos cada 10 s por participante.
- Cada cambio publica `cola.actualizada` o `participante.actualizado` por Pub/Sub.

## Variables de entorno

| Variable | Uso |
|---|---|
| `REDIS_URL` | Conexión a Redis |
| `CORS_ORIGINS` | Orígenes permitidos del frontend, separados por coma |
| `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES` | Emisión de tokens (clave de al menos 32 bytes, HS256, 240 min) |
| `CLAVE_SERVICIOS_INTERNOS` | Clave para llamar a `/internal/*` de music-catalog |
| `URL_MUSIC_CATALOG_SERVICE` | Dirección interna del catálogo |
| `TTL_SALA_INACTIVA_HORAS`, `TTL_SALA_MAXIMA_HORAS` | Vencimiento de la sala (2 h sin actividad, 24 h máximo) |

## Estructura

```text
app/
├── main.py              # arranque, CORS, manejadores de error y routers
├── configuracion.py     # límites y configuración leída del entorno
├── dependencias.py      # Redis, sala solicitada, participante autenticado y límites
├── routers/             # salas, cola e internos
├── schemas/             # sala, participante, sesión y cola
└── services/            # salas, apodos, cola (scripts Lua) y cliente del catálogo
tests/                   # 32 pruebas con Redis simulado
```

## Ejecutar y probar

Con Docker, desde la raíz del repositorio: `docker compose up --build room-queue-service`.

Pruebas (no necesitan Docker), desde la raíz con el entorno virtual activo:

```bash
pip install -r requirements-dev.txt -r services/room-queue-service/requirements.txt
cd services/room-queue-service
python -m pytest
```
