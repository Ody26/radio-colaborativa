# radio-colaborativa

Plataforma web de radio colaborativa en tiempo real: salas sin registro, cola de canciones ordenada por votos, reproducción sincronizada, chat y soundboard.


## Documentación

| Documento | Contenido |
|---|---|
| [`docs/contratos.md`](docs/contratos.md) | Endpoints, eventos del WebSocket, reglas y claves de Redis |
| [`docs/trazabilidad.md`](docs/trazabilidad.md) | Dónde se cumple cada requisito funcional y no funcional |
| [`services/music-catalog-service`](services/music-catalog-service/README.md) | Catálogo de música (Deezer y Jamendo) |
| [`services/room-queue-service`](services/room-queue-service/README.md) | Salas, identidades, cola y votos |
| [`services/realtime-sync-service`](services/realtime-sync-service/README.md) | WebSocket, chat, soundboard, reloj de reproducción y vigencia |
| [`frontend-app`](frontend-app/README.md) | Aplicación Ionic + Angular |

## Arquitectura

| Componente | Tecnología | Puerto |
|---|---|---|
| `frontend-app` | Ionic + Angular, servido por Nginx | 8100 |
| `music-catalog-service` | Python / FastAPI | 8001 |
| `room-queue-service` | Python / FastAPI + Redis | 8002 |
| `realtime-sync-service` | Python / FastAPI + WebSockets + Redis | 8003 |
| `redis` | Redis 7 (en memoria, sin persistencia) | 6379 (solo red interna) |

Todos los contenedores comparten la red `radio-network`. El código común de los servicios Python está en `shared/radio_comun` y los contratos de API y eventos en [`docs/contratos.md`](docs/contratos.md).

## Puesta en marcha

Requisitos: Docker con Docker Compose v2.

```bash
cp .env.example .env
docker compose up --build
```

Antes de levantar el sistema, reemplaza en `.env` los valores de `JWT_SECRET_KEY` y `CLAVE_SERVICIOS_INTERNOS`. Para generar una clave:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

La aplicación queda disponible en http://localhost:8100.

Para usar Jamendo como respaldo del catálogo, crea una aplicación gratuita en https://devportal.jamendo.com y pon su *Client ID* en `JAMENDO_CLIENT_ID`. Sin ese valor, el catálogo usa solo Deezer.

Cada servicio expone `GET /salud` y su documentación interactiva en `/docs` (por ejemplo, http://localhost:8002/docs).

### Frontend en modo desarrollo

Con los servicios levantados en Docker, el frontend puede ejecutarse con recarga automática:

```bash
cd frontend-app
npm install
npm start
```

Queda en http://localhost:4200. Las URLs de los servicios se leen de `src/assets/configuracion.json`; en el contenedor, ese archivo se genera al arrancar a partir de las variables `URL_PUBLICA_*`, por lo que la misma imagen sirve para local y para la nube.

### Linux con Docker Compose

Funciona en cualquier servidor o máquina virtual Linux con Docker (por ejemplo, una VM de Proxmox con Ubuntu Server):

```bash
curl -fsSL https://get.docker.com | sh
git clone https://github.com/Ody26/radio-colaborativa.git
cd radio-colaborativa
cp .env.example .env
```

En `.env`, además de las claves, cambia `localhost` por la IP o el dominio del servidor en `URL_PUBLICA_*` y en `CORS_ORIGINS`. Crea el `.env` directamente en Linux; si lo copias desde Windows, quita los finales de línea CRLF con `sed -i 's/\r$//' .env`. Luego:

```bash
docker compose up --build -d
docker compose ps
```

Los contenedores se reinician solos si el servidor se reinicia (`restart: unless-stopped`). Para publicarlo en internet con HTTPS se recomienda un *reverse proxy* como Caddy delante de los puertos 8100, 8001, 8002 y 8003; el WebSocket debe usar `wss://`.

Variables a configurar:

- **En los tres servicios Python:** las de `.env.example`, con `URL_MUSIC_CATALOG_SERVICE` y `URL_ROOM_QUEUE_SERVICE` apuntando a las direcciones internas de Render, y `CORS_ORIGINS` con la URL pública del frontend.
- **En el frontend:** `URL_PUBLICA_*` con las URL públicas de los servicios (`https://…` y `wss://…` para tiempo real).

En el plan gratuito, los servicios se duermen tras 15 minutos sin tráfico y tardan cerca de un minuto en despertar.

## Pruebas

Los tres servicios tienen 78 pruebas automáticas que usan un Redis simulado, por lo que no necesitan Docker. Desde la raíz del repositorio:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt -r services/room-queue-service/requirements.txt -r services/music-catalog-service/requirements.txt -r services/realtime-sync-service/requirements.txt
cd services/room-queue-service
python -m pytest              # usa el pytest del entorno virtual
cd ../music-catalog-service
python -m pytest
cd ../realtime-sync-service
python -m pytest
```

## Estructura

```text
.
├── docker-compose.yml
├── docs/
│   ├── contratos.md             # API, eventos y  de Redis
├── frontend-app/                # Ionic + Angular (standalone), servido por Nginx
├── shared/radio_comun/          # configuración, JWT, límites, errores, claves de Redis y modelos comunes
└── services/
    ├── music-catalog-service/
    ├── room-queue-service/
    └── realtime-sync-service/
```

## Créditos

- Catálogo y audio: [Deezer API](https://developers.deezer.com/api) (previews de 30 s) y [Jamendo API](https://developer.jamendo.com/) (música con licencia Creative Commons).


## Equipo

- Arevalo Odeth
- Vásquez Gerardo
