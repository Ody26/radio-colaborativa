# Contratos entre servicios

Referencia común para el backend y el frontend. Cualquier cambio de un contrato se hace primero aquí, en el mismo PR que lo implementa.

## Convenciones

- Fechas en ISO 8601 UTC (`2026-11-22T23:00:00Z`), salvo los campos de reloj de reproducción, que van en milisegundos desde época (`*_ms`).
- Todos los errores, incluidos los de validación, responden `{"detail": "Mensaje en español para el usuario"}` con un único texto listo para mostrar.
- Autenticación con `Authorization: Bearer <token>` en HTTP. El token solo es válido para la sala con la que se emitió.
- Claims del token: `sub` (id del participante), `id_sala`, `apodo`, `iat` y `exp` (4 h). Al cambiar el apodo se emite un token nuevo.
- Textos de usuario (nombre de sala, apodo, chat): sin etiquetas HTML ni caracteres de control. Apodo de 3 a 20 caracteres, único en la sala sin distinguir mayúsculas; nombre de sala de 3 a 40.
- Endpoints `/internal/*`: solo entre servicios, con cabecera `X-Clave-Interna: <CLAVE_SERVICIOS_INTERNOS>`.

| Código | Uso |
|---|---|
| 401 | Token ausente, vencido o de otra sala |
| 404 | Sala o elemento inexistente |
| 409 | Conflicto con una regla de negocio (sala llena, apodo repetido, canción duplicada, límites de cola) |
| 422 | Datos de entrada inválidos |
| 403 | Llamada a `/internal/*` sin la clave interna correcta |
| 429 | Límite de frecuencia excedido; incluye cabecera `Retry-After` en segundos |
| 503 | Dependencia externa no disponible |

## Modelos

```text
SalaPublica        { id_sala, codigo, nombre, estado, fecha_creacion, fecha_expiracion, participantes_conectados }
Participante       { id_participante, apodo, unido_en }
SesionParticipante { token, token_tipo: "bearer", expira_en, participante: Participante, sala: SalaPublica }
Pista              { id_pista, proveedor: "deezer" | "jamendo", titulo, artista, album, portada_url, duracion, audio_url }
ElementoCola       { id_elemento, pista: Pista, agregado_por: Participante, agregado_en, votos_favor, votos_contra, puntaje, mi_voto: -1 | 0 | 1 }
EstadoReproduccion { estado: "reproduciendo" | "en_espera", elemento: ElementoCola | null, iniciado_en_ms, duracion }
MensajeChat        { id_mensaje, participante: Participante, texto, enviado_en }
```

`duracion` siempre en segundos y corresponde a lo que el proveedor permite reproducir. `codigo` tiene 6 caracteres de `ABCDEFGHJKMNPQRSTUVWXYZ23456789` (sin `I`, `L`, `O`, `0` ni `1` para evitar confusiones); las rutas lo aceptan sin distinguir mayúsculas.

## room-queue-service (:8002)

| Método | Ruta | Cuerpo | Respuesta | Auth |
|---|---|---|---|---|
| POST | `/api/salas` | `{ nombre? }` (cuerpo opcional) | 201 `SalaPublica` | No |
| GET | `/api/salas/{codigo}` | — | `SalaPublica` | No |
| POST | `/api/salas/{codigo}/unirse` | `{ apodo? }` (cuerpo opcional) | 201 `SesionParticipante` | No |
| PATCH | `/api/salas/{codigo}/participantes/yo` | `{ apodo }` | `SesionParticipante` con token nuevo | Sí |
| GET | `/api/salas/{codigo}/participantes` | — | `Participante[]` | Sí |
| GET | `/api/salas/{codigo}/cola` | — | `ElementoCola[]` ordenada | Sí |
| POST | `/api/salas/{codigo}/cola` | `{ proveedor, id_pista }` | 201 `ElementoCola` | Sí |
| PUT | `/api/salas/{codigo}/cola/{id_elemento}/voto` | `{ valor: 1 \| -1 }` | `ElementoCola` | Sí |
| DELETE | `/api/salas/{codigo}/cola/{id_elemento}/voto` | — | `ElementoCola` | Sí |
| POST | `/internal/salas/{id_sala}/siguiente` | — | `{ elemento: ElementoCola \| null }` | Interna |

Reglas de la cola:

- Al agregar una canción solo se envía `proveedor` e `id_pista` (solo dígitos); los metadatos los obtiene room-queue desde music-catalog.
- Rechazos con 409: cola llena (50), canción ya en cola o sonando, o participante con 5 canciones pendientes.
- `GET /cola` devuelve las canciones pendientes ordenadas: puntaje descendente y, en empate, la agregada primero. La que está sonando ya no aparece ni se puede votar (404).
- Votar `PUT` con `{ valor: 1 | -1 }` crea o cambia el voto; `DELETE` lo retira. Ambos devuelven el `ElementoCola` actualizado con `mi_voto`.
- Una canción puede volver a agregarse cuando termina de sonar, es decir, después del siguiente `/siguiente`.
- `/siguiente` termina la canción que sonaba, saca de la cola la de mayor puntaje y la devuelve; con la cola vacía responde `{ "elemento": null }`.
- Cada alta, voto o avance publica `cola.actualizada` con la cola completa sin `mi_voto`.

## music-catalog-service (:8001)

| Método | Ruta | Respuesta | Auth |
|---|---|---|---|
| GET | `/api/catalogo/buscar?q=&limite=20` | `{ proveedor_usado, resultados: Pista[] }` | Sí |
| GET | `/internal/pistas/{proveedor}/{id_pista}` | `Pista` | Interna |

- `q` de 2 a 100 caracteres; `limite` de 1 a 25. Requiere token de cualquier sala y cuenta para el límite de búsquedas.
- Orden de proveedores: Deezer y, si falla, no responde a tiempo o no encuentra nada, Jamendo. `proveedor_usado` indica cuál respondió. Si ninguno responde: 503.
- Jamendo solo se usa si `JAMENDO_CLIENT_ID` tiene valor.
- Deezer solo permite reproducir previews de 30 s, por eso su `duracion` nunca supera 30. Las canciones sin audio disponible se omiten.
- Los resultados se guardan en caché `TTL_CACHE_CATALOGO_SEGUNDOS`. Las URL de audio de Deezer caducan con el tiempo: antes de reproducir una pista, realtime-sync debe pedirla de nuevo a `/internal/pistas`.

## realtime-sync-service (:8003)

Conexión: `WS /ws/salas/{codigo}`. El primer mensaje del cliente debe ser `autenticar` dentro de los primeros 5 s.

Todos los mensajes, en ambos sentidos, usan el sobre:

```json
{ "tipo": "chat.mensaje", "datos": { } }
```

### Cliente → servidor

| tipo | datos |
|---|---|
| `autenticar` | `{ token }` |
| `chat.enviar` | `{ texto }` (máx. 280 caracteres) |
| `efecto.enviar` | `{ id_efecto }` |
| `tiempo.ping` | `{ cliente_ms }` |
| `reproduccion.fallo` | `{ id_elemento }` |

### Servidor → cliente

| tipo | datos |
|---|---|
| `sala.estado` | `{ sala: { id_sala, codigo, nombre, participantes_conectados }, participantes: Participante[] (solo conectados), reproduccion: EstadoReproduccion, mensajes: MensajeChat[] }` (tras autenticar y al reconectar) |
| `participante.unido` / `participante.salio` / `participante.actualizado` | `Participante` |
| `cola.actualizada` | `{ cola: ElementoCola[] }` sin `mi_voto`; el cliente lo conserva por su cuenta |
| `chat.mensaje` | `MensajeChat` |
| `efecto.reproducir` | `{ id_efecto, participante }` |
| `reproduccion.estado` | `EstadoReproduccion` |
| `reproduccion.omitida` | `{ id_elemento, motivo }` |
| `tiempo.pong` | `{ cliente_ms, servidor_ms }` |
| `error` | `{ detalle, reintentar_en? }` |

Códigos de cierre: `4401` token inválido, de otra sala o sin autenticar a tiempo; `4404` sala inexistente; `4409` sala llena.

- Todos los avisos a la sala (chat, efectos, participantes, cola) viajan por Pub/Sub, por lo que el emisor también los recibe. El orden entre `sala.estado` y los primeros avisos no está garantizado.
- `participante.unido` y `participante.salio` solo se emiten con la primera conexión y la última desconexión de cada participante (puede tener varias pestañas abiertas).
- El chat acepta texto plano con saltos de línea; la sala conserva los últimos 100 mensajes.
- Los errores (`error`) solo los recibe quien envió el mensaje que los causó.

### Reproducción sincronizada

- realtime-sync es el reloj oficial. `iniciado_en_ms` es la hora del servidor (ms desde época) en que empieza la canción; el segundo vigente es `(hora_servidor − iniciado_en_ms) / 1000`.
- Cada canción empieza 1,5 s después de anunciarse, para que los clientes carguen el audio.
- Cada segundo se revisan las salas con oyentes conectados: si la canción terminó se pide la siguiente a room-queue; si la sala está en espera y hay canciones en cola, empieza de inmediato. Un `cola.actualizada` también dispara la revisión.
- Antes de reproducir se refresca la pista en music-catalog, porque las URL de audio de Deezer caducan.
- Los clientes calculan su desfase con el reloj del servidor usando `tiempo.ping` / `tiempo.pong`.
- `reproduccion.fallo` con `{ id_elemento }`: si lo reporta al menos la mitad de los oyentes conectados (mínimo uno), se emite `reproduccion.omitida` y se avanza. Los reportes de una canción que ya no suena se ignoran.
- Al reconectarse, `sala.estado` trae la reproducción vigente.

### Vigencia de la sala

- Mientras la sala tenga oyentes conectados, realtime-sync renueva cada 30 s el vencimiento de todas sus claves a 2 h (`TTL_SALA_INACTIVA_HORAS`), sin pasar de `fecha_expiracion` (24 h desde la creación).
- Cuando se va el último oyente, la sala vence 2 h después si nadie vuelve. room-queue también renueva el vencimiento con cada alta, voto o cambio de apodo.
- Si la sala desaparece con oyentes conectados (llegó a las 24 h), se cierran sus conexiones con `4404`.
- Cada conexión deja un latido en `sala:{id_sala}:latidos`. Las conexiones sin latido en los últimos 90 s (por ejemplo, tras un reinicio abrupto) se eliminan y, si era la última de ese participante, se emite `participante.salio`.

Efectos disponibles: `aplausos`, `risas`, `bocina`, `redoble`, `campana`, `abucheo`, `grillos`. Los audios viven en `frontend-app/src/assets/sonidos/<id_efecto>.mp3` y duran 3 s como máximo.

## Redis

Un único Redis compartido. Cada clave pertenece al servicio que la escribe; los demás solo la leen. Todas las claves de una sala vencen juntas (`claves_de_sala` en `shared`).

| Clave | Tipo | Dueño |
|---|---|---|
| `sala:{id_sala}` | Hash | room-queue |
| `sala:codigo:{codigo}` | String → `id_sala` | room-queue |
| `sala:{id_sala}:participantes` | Hash `id_participante → JSON` | room-queue |
| `sala:{id_sala}:apodos` | Set | room-queue |
| `sala:{id_sala}:cola` | Sorted Set `id_elemento → puntaje compuesto` | room-queue |
| `sala:{id_sala}:elementos` | Hash `id_elemento → JSON` (pista, quién la agregó, cuándo) | room-queue |
| `sala:{id_sala}:origen_elementos` | Hash `id_elemento → proveedor:id_pista\|id_participante` | room-queue |
| `sala:{id_sala}:conteos_votos` | Hash `id_elemento:favor` y `id_elemento:contra` | room-queue |
| `sala:{id_sala}:votos` | Hash `id_elemento:id_participante → ±1` | room-queue |
| `sala:{id_sala}:pistas_en_cola` | Set `proveedor:id_pista` (en cola o sonando) | room-queue |
| `sala:{id_sala}:pendientes` | Hash `id_participante → canciones pendientes` | room-queue |
| `sala:{id_sala}:secuencia` | String (contador de altas) | room-queue |
| `sala:{id_sala}:sonando` | String `id_elemento` | room-queue |
| `sala:{id_sala}:reproduccion` | Hash `estado`, `elemento` (JSON), `iniciado_en_ms`, `duracion` | realtime-sync |
| `sala:{id_sala}:reportes_fallo` | Set de participantes que reportaron fallo de la canción actual | realtime-sync |
| `sala:{id_sala}:latidos` | Sorted Set `id_conexion → último latido (ms)` | realtime-sync |
| `sala:{id_sala}:bloqueo_avance` | String con TTL de 5 s, evita dos avances simultáneos | realtime-sync |
| `sala:{id_sala}:chat` | List (últimos 100) | realtime-sync |
| `sala:{id_sala}:conexiones` | Hash `id_conexion → id_participante` | realtime-sync |
| `catalogo:busqueda:{proveedor}:{limite}:{consulta}` | String JSON con TTL | music-catalog |
| `catalogo:pista:{proveedor}:{id_pista}` | String JSON con TTL | music-catalog |
| `limite:{accion}:{id_sala}:{id_participante}` | Sorted Set (ventana deslizante) | cada servicio |

Puntaje compuesto de la cola: `puntaje × 1 000 000 − secuencia`, para que en empate gane la canción agregada primero.

Canal Pub/Sub por sala: `sala:{id_sala}:eventos`, con el mismo sobre que el WebSocket. room-queue publica `cola.actualizada` y `participante.actualizado`; realtime-sync los retransmite a los clientes.

## Límites de frecuencia

| Acción | Límite | Servicio |
|---|---|---|
| Votos | 10 cada 10 s | room-queue |
| Altas de canciones | 5 por minuto | room-queue |
| Búsquedas | 20 por minuto | music-catalog |
| Mensajes de chat | 5 cada 10 s | realtime-sync |
| Efectos de sonido | 1 cada 3 s | realtime-sync |
