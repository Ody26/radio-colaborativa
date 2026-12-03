import asyncio
import logging
import time
from datetime import datetime, timezone

from radio_comun import claves
from radio_comun.eventos import publicar_evento
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.configuracion import (
    CIERRE_SALA_INEXISTENTE,
    INTERVALO_VIGENCIA_SEGUNDOS,
    LATIDO_PERDIDO_MS,
    obtener_ttl_inactividad,
)
from app.services import sala
from app.services.conexiones import GestorConexiones

logger = logging.getLogger(__name__)


class GuardianSalas:
    """Mantiene viva una sala mientras tenga oyentes y limpia lo que queda de conexiones perdidas."""

    def __init__(self, redis: Redis, gestor: GestorConexiones) -> None:
        self._redis = redis
        self._gestor = gestor

    async def vigilar(self) -> None:
        while True:
            for id_sala in self._gestor.salas_activas():
                try:
                    await self.revisar(id_sala)
                except RedisError as error:
                    logger.warning("No se pudo revisar la vigencia de la sala %s: %s", id_sala, error)
                except Exception:  # noqa: BLE001 - un fallo en una sala no debe detener a las demás
                    logger.exception("Error inesperado en la vigencia de la sala %s", id_sala)
            await asyncio.sleep(INTERVALO_VIGENCIA_SEGUNDOS)

    async def revisar(self, id_sala: str) -> None:
        codigo, fecha_expiracion = await self._redis.hmget(claves.sala(id_sala), ["codigo", "fecha_expiracion"])
        if not codigo or not fecha_expiracion:
            await self._gestor.cerrar_sala(id_sala, CIERRE_SALA_INEXISTENTE, "La sala expiró")
            return
        await self._registrar_latidos(id_sala)
        await self._purgar_conexiones_perdidas(id_sala)
        await self._renovar(id_sala, codigo, datetime.fromisoformat(fecha_expiracion))

    async def _registrar_latidos(self, id_sala: str) -> None:
        conexiones = self._gestor.conexiones_de(id_sala)
        if conexiones:
            ahora = int(time.time() * 1000)
            await self._redis.zadd(claves.latidos(id_sala), {c.id_conexion: ahora for c in conexiones})

    async def _purgar_conexiones_perdidas(self, id_sala: str) -> None:
        clave_conexiones = claves.conexiones(id_sala)
        clave_latidos = claves.latidos(id_sala)
        limite = int(time.time() * 1000) - LATIDO_PERDIDO_MS

        vencidas = set(await self._redis.zrangebyscore(clave_latidos, 0, limite))
        sin_latido = set(await self._redis.hkeys(clave_conexiones)) - set(await self._redis.zrange(clave_latidos, 0, -1))
        perdidas = list(vencidas | sin_latido)
        if not perdidas:
            return

        participantes = await self._redis.hmget(clave_conexiones, perdidas)
        async with self._redis.pipeline(transaction=True) as pipeline:
            pipeline.hdel(clave_conexiones, *perdidas)
            pipeline.zrem(clave_latidos, *perdidas)
            await pipeline.execute()

        siguen_conectados = await sala.ids_conectados(self._redis, id_sala)
        for id_participante in {p for p in participantes if p} - siguen_conectados:
            participante = await sala.obtener_participante(self._redis, id_sala, id_participante)
            if participante is not None:
                await publicar_evento(self._redis, id_sala, "participante.salio", participante.model_dump(mode="json"))

    async def _renovar(self, id_sala: str, codigo: str, fecha_expiracion: datetime) -> None:
        vence = min(datetime.now(timezone.utc) + obtener_ttl_inactividad(), fecha_expiracion)
        async with self._redis.pipeline(transaction=True) as pipeline:
            for clave in claves.claves_de_sala(id_sala, codigo):
                pipeline.expireat(clave, vence)
            await pipeline.execute()
