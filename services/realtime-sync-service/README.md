# realtime-sync-service

Canal en tiempo real de cada sala por WebSocket: chat, soundboard, avisos de participantes y reloj oficial de reproducción. Mantiene viva la sala mientras tenga oyentes.

- Puerto: **8003**
- WebSocket: `ws://localhost:8003/ws/salas/{codigo}`

## Protocolo

1. El cliente abre `/ws/salas/{codigo}` y envía `{"tipo": "autenticar", "datos": {"token": "..."}}` en menos de 5 s.
2. El servidor responde `sala.estado` con la sala, los conectados, la reproducción vigente y los últimos 100 mensajes.
3. Desde ahí, ambos intercambian mensajes `{"tipo": ..., "datos": {...}}`.

| Cliente → servidor | Servidor → cliente |
|---|---|
| `chat.enviar`, `efecto.enviar`, `tiempo.ping`, `reproduccion.fallo` | `sala.estado`, `participante.unido` / `salio` / `actualizado`, `cola.actualizada`, `chat.mensaje`, `efecto.reproducir`, `reproduccion.estado`, `reproduccion.omitida`, `tiempo.pong`, `error` |

Códigos de cierre: `4401` sesión inválida, `4404` sala inexistente o vencida, `4409` sala llena. Detalle completo en [`docs/contratos.md`](../../docs/contratos.md).

## Cómo funciona

| Pieza | Archivo | Responsabilidad |
|---|---|---|
| Canal | `services/canal.py` | Autenticación, registro de conexiones, chat, efectos y ping |
| Puente de eventos | `services/puente_eventos.py` | Retransmite a los clientes todo lo publicado en `sala:*:eventos` (Pub/Sub) |
| Reproductor | `services/reproduccion.py` | Reloj oficial: cada segundo avanza la canción terminada o arranca la sala en espera; omite pistas que fallan a la mitad de los oyentes |
| Guardián | `services/vigencia.py` | Cada 30 s renueva la sala con oyentes (2 h, máximo 24 h), cierra las vencidas y limpia conexiones sin latido |

Cada canción empieza 1,5 s después de anunciarse, para que todos los clientes carguen el audio. Los clientes estiman el desfase de su reloj con `tiempo.ping` y se alinean a `iniciado_en_ms`.

## Reglas que implementa

- Chat de texto plano de hasta 280 caracteres, sin HTML; la sala conserva los últimos 100 mensajes.
- Soundboard cerrado: `aplausos`, `risas`, `bocina`, `redoble`, `campana`, `abucheo`, `grillos`.
- Límites: 5 mensajes cada 10 s y 1 efecto cada 3 s por participante.
- Máximo 50 participantes conectados por sala.

## Variables de entorno

| Variable | Uso |
|---|---|
| `REDIS_URL` | Conexión a Redis (estado, Pub/Sub y límites) |
| `JWT_SECRET_KEY`, `JWT_ALGORITHM` | Validación del token del participante |
| `CLAVE_SERVICIOS_INTERNOS` | Llamadas a `/internal/*` de los otros servicios |
| `URL_ROOM_QUEUE_SERVICE` | Para pedir la siguiente canción |
| `URL_MUSIC_CATALOG_SERVICE` | Para refrescar la URL del audio antes de reproducir |
| `TTL_SALA_INACTIVA_HORAS` | Vencimiento de la sala sin oyentes |

## Estructura

```text
app/
├── main.py              # arranque de las tareas de fondo: puente, reproductor y guardián
├── configuracion.py     # límites, códigos de cierre y configuración del entorno
├── routers/canal.py     # ruta del WebSocket
├── schemas/mensajes.py  # mensajes del protocolo
└── services/            # canal, conexiones, puente, reproducción, vigencia y servicios internos
tests/                   # 34 pruebas: canal, reproducción y vigencia
```

## Ejecutar y probar

Con Docker, desde la raíz del repositorio: `docker compose up --build realtime-sync-service`.

```bash
pip install -r requirements-dev.txt -r services/realtime-sync-service/requirements.txt
cd services/realtime-sync-service
python -m pytest
```
