import asyncio
import contextlib
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from radio_comun.configuracion import obtener_origenes_cors, obtener_url_redis
from radio_comun.errores import registrar_manejadores_errores
from radio_comun.redis_cliente import crear_cliente_redis
from radio_comun.salud import crear_router_salud
from radio_comun.seguridad import obtener_configuracion_jwt

from app.routers import canal
from app.services.conexiones import GestorConexiones
from app.services.puente_eventos import retransmitir_eventos

NOMBRE_SERVICIO = "realtime-sync-service"


@asynccontextmanager
async def lifespan(app: FastAPI):
    obtener_configuracion_jwt()
    app.state.redis = crear_cliente_redis(obtener_url_redis())
    app.state.gestor = GestorConexiones()
    puente = asyncio.create_task(retransmitir_eventos(app.state.redis, app.state.gestor))
    try:
        yield
    finally:
        puente.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await puente
        await app.state.redis.aclose()


app = FastAPI(
    title="Realtime Sync Service",
    description="Canales WebSocket por sala: chat, soundboard y reloj de reproducción.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=obtener_origenes_cors(),
    allow_methods=["GET"],
    allow_headers=["Authorization", "Content-Type"],
)

registrar_manejadores_errores(app)
app.include_router(crear_router_salud(NOMBRE_SERVICIO))
app.include_router(canal.router)
