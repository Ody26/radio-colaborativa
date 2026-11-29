from radio_comun import claves
from redis.asyncio import Redis

from app.schemas.mensajes import Participante, SalaResumen


async def obtener_id_sala(redis: Redis, codigo: str) -> str | None:
    return await redis.get(claves.codigo_sala(codigo))


async def obtener_participante(redis: Redis, id_sala: str, id_participante: str) -> Participante | None:
    datos = await redis.hget(claves.participantes(id_sala), id_participante)
    return Participante.model_validate_json(datos) if datos else None


async def ids_conectados(redis: Redis, id_sala: str) -> set[str]:
    return set(await redis.hvals(claves.conexiones(id_sala)))


async def participantes_conectados(redis: Redis, id_sala: str) -> list[Participante]:
    conectados = await ids_conectados(redis, id_sala)
    if not conectados:
        return []
    registros = await redis.hmget(claves.participantes(id_sala), list(conectados))
    participantes = [Participante.model_validate_json(registro) for registro in registros if registro]
    return sorted(participantes, key=lambda participante: participante.unido_en)


async def obtener_resumen(redis: Redis, id_sala: str) -> SalaResumen:
    datos = await redis.hmget(claves.sala(id_sala), ["codigo", "nombre"])
    return SalaResumen(
        id_sala=id_sala,
        codigo=datos[0] or "",
        nombre=datos[1] or "",
        participantes_conectados=len(await ids_conectados(redis, id_sala)),
    )


async def alinear_vigencia(redis: Redis, id_sala: str, *claves_propias: str) -> None:
    restante_ms = await redis.pttl(claves.sala(id_sala))
    if restante_ms > 0:
        for clave in claves_propias:
            await redis.pexpire(clave, restante_ms)
