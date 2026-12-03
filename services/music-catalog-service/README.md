# music-catalog-service

Búsqueda de canciones en catálogos públicos y normalización de sus datos. Es la única fuente de los metadatos y del audio que se reproduce: el sistema nunca almacena ni redistribuye audio.

- Puerto: **8001**
- Documentación interactiva: `http://localhost:8001/docs`
- Requisitos que cubre: RF-05, RF-15 (búsquedas), RNF-02 (los datos salen del catálogo), RNF-07 (respaldo entre proveedores).

## Endpoints

| Método | Ruta | Descripción | Auth |
|---|---|---|---|
| GET | `/api/catalogo/buscar?q=&limite=` | Busca por título o artista (2 a 100 caracteres, hasta 25 resultados) | Sí |
| GET | `/internal/pistas/{proveedor}/{id_pista}` | Datos frescos de una pista (uso interno) | Clave interna |
| GET | `/salud` | Estado del servicio y de Redis | No |

## Proveedores

| Proveedor | Rol | Duración reproducible | Requisito |
|---|---|---|---|
| Deezer | Principal | Preview de 30 s | Ninguno |
| Jamendo | Respaldo si Deezer falla, no responde a tiempo o no encuentra nada | Canción completa | `JAMENDO_CLIENT_ID` gratuito en https://devportal.jamendo.com |

Los resultados se normalizan al modelo común `Pista` (`shared/radio_comun/modelos.py`) y se omiten las canciones sin audio. Para agregar otro proveedor basta con una clase nueva en `app/proveedores/` que cumpla el protocolo `ProveedorMusica`.

## Reglas que implementa

- Caché en Redis de búsquedas y pistas durante `TTL_CACHE_CATALOGO_SEGUNDOS`.
- Tiempo de espera por proveedor configurable; si ninguno responde, 503 con un mensaje claro.
- Límite de 20 búsquedas por minuto por participante (ventana deslizante en Redis).
- Las URL de audio solo se aceptan con `http` o `https`.

## Variables de entorno

| Variable | Uso |
|---|---|
| `REDIS_URL` | Conexión a Redis (caché y límites) |
| `CORS_ORIGINS` | Orígenes permitidos del frontend |
| `JWT_SECRET_KEY`, `JWT_ALGORITHM` | Validación del token del participante |
| `CLAVE_SERVICIOS_INTERNOS` | Protege `/internal/*` |
| `JAMENDO_CLIENT_ID` | Activa Jamendo como respaldo (opcional) |
| `TTL_CACHE_CATALOGO_SEGUNDOS` | Vigencia de la caché (600 por defecto) |
| `TIEMPO_ESPERA_PROVEEDORES_SEGUNDOS` | Espera máxima por proveedor (5 por defecto) |

## Estructura

```text
app/
├── main.py              # arranque, cliente HTTP compartido y routers
├── configuracion.py     # límites y configuración leída del entorno
├── dependencias.py      # Redis, cliente HTTP, servicio y límite de búsquedas
├── proveedores/         # protocolo común, Deezer y Jamendo
├── routers/             # búsqueda pública y consulta interna
├── schemas/             # resultado de búsqueda
└── services/            # búsqueda con respaldo y caché
tests/                   # 12 pruebas con proveedores y Redis simulados
```

## Ejecutar y probar

Con Docker, desde la raíz del repositorio: `docker compose up --build music-catalog-service`.

```bash
pip install -r requirements-dev.txt -r services/music-catalog-service/requirements.txt
cd services/music-catalog-service
python -m pytest
```
