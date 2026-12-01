import asyncio
import json
import logging
import math
import time
from uuid import uuid4

from radio_comun import claves
from radio_comun.eventos import publicar_evento
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.configuracion import DURACION_BLOQUEO_AVANCE_MS, INTERVALO_VIGILANCIA_SEGUNDOS, MARGEN_INICIO_MS
from app.schemas.mensajes import EstadoReproduccion
from app.services import sala
from app.services.conexiones import GestorConexiones
from app.services.servicios_internos import ErrorServicioInterno, ServiciosInternos

logger = logging.getLogger(__name__)

# Libera el bloqueo solo si sigue siendo nuestro, para no soltar el de otra instancia que lo tomó después.
_SCRIPT_LIBERAR_BLOQUEO = """
if redis.call('GET', KEYS[1]) == ARGV[1] then return redis.call('DEL', KEYS[1]) end
return 0
"""


def ahora_ms() -> int:
    return int(time.time() * 1000)


async def obtener_estado(redis: Redis, id_sala: str) -> EstadoReproduccion:
    datos = await redis.hgetall(claves.reproduccion(id_sala))
    if datos.get("estado") != "reproduciendo":
        return EstadoReproduccion()
    return EstadoReproduccion(
        estado="reproduciendo",
        elemento=json.loads(datos["elemento"]),
        iniciado_en_ms=int(datos["iniciado_en_ms"]),
        duracion=int(datos["duracion"]),
    )


class ReproductorSalas:
    def __init__(self, redis: Redis, gestor: GestorConexiones, servicios: ServiciosInternos) -> None:
        self._redis = redis
        self._gestor = gestor
        self._servicios = servicios
        self._revisiones: set[asyncio.Task] = set()

    async def vigilar(self) -> None:
        while True:
            for id_sala in self._gestor.salas_activas():
                await self._revisar_sin_fallar(id_sala)
            await asyncio.sleep(INTERVALO_VIGILANCIA_SEGUNDOS)

    def programar_revision(self, id_sala: str) -> None:
        tarea = asyncio.create_task(self._revisar_sin_fallar(id_sala))
        self._revisiones.add(tarea)
        tarea.add_done_callback(self._revisiones.discard)

    async def _revisar_sin_fallar(self, id_sala: str) -> None:
        try:
            await self.revisar(id_sala)
        except (RedisError, ErrorServicioInterno) as error:
            logger.warning("No se pudo revisar la sala %s: %s", id_sala, error)
        except Exception:  # noqa: BLE001 - el vigilante debe seguir atendiendo las demás salas
            logger.exception("Error inesperado al revisar la sala %s", id_sala)

    async def revisar(self, id_sala: str) -> None:
        estado = await obtener_estado(self._redis, id_sala)
        if estado.estado == "reproduciendo":
            if ahora_ms() >= estado.iniciado_en_ms + estado.duracion * 1000:
                await self.avanzar(id_sala)
        elif await self._redis.zcard(claves.cola(id_sala)) > 0:
            await self.avanzar(id_sala)

    async def reportar_fallo(self, id_sala: str, id_participante: str, id_elemento: str) -> None:
        estado = await obtener_estado(self._redis, id_sala)
        if estado.elemento is None or estado.elemento["id_elemento"] != id_elemento:
            return

        clave_reportes = claves.reportes_fallo(id_sala)
        await self._redis.sadd(clave_reportes, id_participante)
        reportes = await self._redis.scard(clave_reportes)
        conectados = len(await sala.ids_conectados(self._redis, id_sala))
        if reportes < max(1, math.ceil(conectados / 2)):
            return

        titulo = estado.elemento["pista"]["titulo"]
        await publicar_evento(
            self._redis,
            id_sala,
            "reproduccion.omitida",
            {"id_elemento": id_elemento, "motivo": f"No se pudo reproducir «{titulo}». Pasamos a la siguiente."},
        )
        await self.avanzar(id_sala)

    async def avanzar(self, id_sala: str) -> None:
        clave_bloqueo = claves.bloqueo_avance(id_sala)
        dueno = uuid4().hex
        if not await self._redis.set(clave_bloqueo, dueno, nx=True, px=DURACION_BLOQUEO_AVANCE_MS):
            return
        try:
            elemento = await self._servicios.siguiente_elemento(id_sala)
            estado = await self._preparar_estado(elemento)
            await self._guardar_estado(id_sala, estado)
            await publicar_evento(self._redis, id_sala, "reproduccion.estado", estado.model_dump(mode="json"))
        finally:
            await self._redis.eval(_SCRIPT_LIBERAR_BLOQUEO, 1, clave_bloqueo, dueno)

    async def _preparar_estado(self, elemento: dict | None) -> EstadoReproduccion:
        if elemento is None:
            return EstadoReproduccion()
        elemento["pista"] = await self._servicios.refrescar_pista(elemento["pista"])
        return EstadoReproduccion(
            estado="reproduciendo",
            elemento=elemento,
            iniciado_en_ms=ahora_ms() + MARGEN_INICIO_MS,
            duracion=int(elemento["pista"]["duracion"]),
        )

    async def _guardar_estado(self, id_sala: str, estado: EstadoReproduccion) -> None:
        clave = claves.reproduccion(id_sala)
        async with self._redis.pipeline(transaction=True) as pipeline:
            pipeline.delete(clave, claves.reportes_fallo(id_sala))
            if estado.estado == "reproduciendo":
                pipeline.hset(
                    clave,
                    mapping={
                        "estado": estado.estado,
                        "elemento": json.dumps(estado.elemento, ensure_ascii=False),
                        "iniciado_en_ms": estado.iniciado_en_ms,
                        "duracion": estado.duracion,
                    },
                )
            else:
                pipeline.hset(clave, "estado", estado.estado)
            await pipeline.execute()
        await sala.alinear_vigencia(self._redis, id_sala, clave)
