# frontend-app

Aplicación web responsive (SPA) de la radio colaborativa, hecha con Ionic y Angular standalone. Funciona en celular y computador sin instalar nada (RNF-08).

- Puerto en Docker: **8100** (Nginx)
- Puerto en desarrollo: **4200** (`npm start`)

## Pantallas

| Ruta | Pantalla |
|---|---|
| `/` | Inicio: crear sala o entrar con código |
| `/unirse/:codigo` | Invitación: elegir apodo y entrar (destino del enlace compartido) |
| `/sala/:codigo` | Sala: reproductor, cola con votos, participantes, chat y soundboard |

La distribución de la sala se adapta: una columna con barra inferior en celular, dos columnas desde 992 px y tres desde 1280 px.

## Arquitectura

| Carpeta | Contenido |
|---|---|
| `core/configuracion` | Lee las URL de los servicios desde `assets/configuracion.json` al arrancar |
| `core/interceptores` | **Enrutador de microservicios** (envía `/api/salas` a room-queue y `/api/catalogo` a music-catalog), autenticación JWT y reintento de consultas ante fallos transitorios |
| `core/api` | Clientes HTTP de salas, cola y catálogo |
| `core/sesion` | Sesión por pestaña y guardia que exige unirse antes de entrar a una sala |
| `core/tiempo-real` | WebSocket con reconexión automática y latido, y estimación del reloj del servidor |
| `core/sonidos` | Efectos del soundboard con Web Audio |
| `pages/sala` | Estado de la sala: cola, reproductor sincronizado y eventos en vivo |
| `componentes` | Vinilo, avatares, buscador, lista de la cola, chat, soundboard y aviso de conexión |

### Reproducción sincronizada

El reproductor no usa la hora del dispositivo: calcula el desfase con el servidor mediante `tiempo.ping` y se posiciona en `(hora del servidor − iniciado_en_ms)`. Cada 0,5 s compara la posición del audio con la esperada; si difiere más de 80 ms ajusta la velocidad hasta ±8 %, y si difiere más de 0,5 s salta a la posición correcta. El audio se descarga directamente del CDN del proveedor.

## Configuración

En desarrollo se usa `src/assets/configuracion.json`. En el contenedor ese archivo se genera al arrancar con las variables:

| Variable | Valor local |
|---|---|
| `URL_PUBLICA_MUSIC_CATALOG` | `http://localhost:8001` |
| `URL_PUBLICA_ROOM_QUEUE` | `http://localhost:8002` |
| `URL_PUBLICA_REALTIME_SYNC` | `ws://localhost:8003` |

Así la misma imagen sirve para local, una VM o la nube. Con HTTPS, el WebSocket debe usar `wss://`.

## Comandos

```bash
npm install          # dependencias
npm start            # desarrollo en http://localhost:4200
npm run build        # compilación de producción en www/
npm run lint         # ESLint y Prettier
```

Los efectos de sonido están en `src/assets/sonidos/` (un archivo por efecto, 3 s como máximo).
