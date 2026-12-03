import asyncio
import contextlib
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from radio_comun.configuracion import obtener_origenes_cors, obtener_url_redis
from radio_comun.errores import registrar_manejadores_errores
from radio_comun.redis_cliente import crear_cliente_redis
from radio_comun.salud import crear_router_salud
from radio_comun.seguridad import obtener_configuracion_jwt

from app.configuracion import obtener_configuracion_servicios, obtener_ttl_inactividad
from app.routers import canal
from app.services.conexiones import GestorConexiones
from app.services.puente_eventos import retransmitir_eventos
from app.services.reproduccion import ReproductorSalas
from app.services.servicios_internos import ServiciosInternos
from app.services.vigencia import GuardianSalas

NOMBRE_SERVICIO = "realtime-sync-service"


@asynccontextmanager
async def lifespan(app: FastAPI):
    obtener_configuracion_jwt()
    obtener_configuracion_servicios()
    obtener_ttl_inactividad()
    app.state.redis = crear_cliente_redis(obtener_url_redis())
    app.state.http = httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=3.0))
    app.state.gestor = GestorConexiones()
    app.state.reproductor = ReproductorSalas(app.state.redis, app.state.gestor, ServiciosInternos(app.state.http))
    tareas = [
        asyncio.create_task(
            retransmitir_eventos(app.state.redis, app.state.gestor, app.state.reproductor.programar_revision)
        ),
        asyncio.create_task(app.state.reproductor.vigilar()),
        asyncio.create_task(GuardianSalas(app.state.redis, app.state.gestor).vigilar()),
    ]
    try:
        yield
    finally:
        for tarea in tareas:
            tarea.cancel()
        for tarea in tareas:
            with contextlib.suppress(asyncio.CancelledError):
                await tarea
        await app.state.http.aclose()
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
