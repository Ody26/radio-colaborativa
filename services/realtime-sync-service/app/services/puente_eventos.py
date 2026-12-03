import asyncio
import json
import logging
from collections.abc import Callable

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.configuracion import SEGUNDOS_ENTRE_REINTENTOS_PUBSUB
from app.services.conexiones import GestorConexiones

logger = logging.getLogger(__name__)

PATRON_CANALES = "sala:*:eventos"


AlCambiarCola = Callable[[str], None]


async def retransmitir_eventos(redis: Redis, gestor: GestorConexiones, al_cambiar_cola: AlCambiarCola) -> None:
    while True:
        try:
            async with redis.pubsub() as suscripcion:
                await suscripcion.psubscribe(PATRON_CANALES)
                async for mensaje in suscripcion.listen():
                    if mensaje["type"] != "pmessage":
                        continue
                    id_sala = mensaje["channel"].split(":")[1]
                    await gestor.difundir(id_sala, mensaje["data"])
                    if _es_cambio_de_cola(mensaje["data"]):
                        al_cambiar_cola(id_sala)
        except asyncio.CancelledError:
            raise
        except RedisError as error:
            logger.warning("Pub/Sub interrumpido (%s); se reintenta", type(error).__name__)
            await asyncio.sleep(SEGUNDOS_ENTRE_REINTENTOS_PUBSUB)


def _es_cambio_de_cola(texto: str) -> bool:
    try:
        return json.loads(texto).get("tipo") == "cola.actualizada"
    except (ValueError, AttributeError):
        return False
