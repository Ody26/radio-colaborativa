from typing import Annotated

import httpx
from fastapi import Depends, Path, Request
from radio_comun.limite_frecuencia import verificar_limite
from radio_comun.seguridad import ClaimsActuales, ClaimsToken, no_autorizado
from redis.asyncio import Redis

from app.configuracion import LIMITE_ALTAS, LIMITE_VOTOS
from app.schemas.sala import SalaPublica
from app.services import salas
from app.services.catalogo import ClienteCatalogo


def obtener_redis(request: Request) -> Redis:
    return request.app.state.redis


RedisDep = Annotated[Redis, Depends(obtener_redis)]


def obtener_cliente_catalogo(request: Request) -> ClienteCatalogo:
    cliente: httpx.AsyncClient = request.app.state.http
    return ClienteCatalogo(cliente)


ClienteCatalogoDep = Annotated[ClienteCatalogo, Depends(obtener_cliente_catalogo)]


async def obtener_sala_solicitada(
    codigo: Annotated[str, Path(pattern=r"^[A-Za-z0-9]{6}$", description="Código de 6 caracteres de la sala")],
    redis: RedisDep,
) -> SalaPublica:
    return await salas.obtener_sala(redis, codigo.upper())


SalaSolicitada = Annotated[SalaPublica, Depends(obtener_sala_solicitada)]


async def obtener_participante_de_sala(sala: SalaSolicitada, claims: ClaimsActuales) -> ClaimsToken:
    if claims.id_sala != sala.id_sala:
        raise no_autorizado("Tu sesión no corresponde a esta sala")
    return claims


ParticipanteAutenticado = Annotated[ClaimsToken, Depends(obtener_participante_de_sala)]


async def controlar_altas(claims: ParticipanteAutenticado, redis: RedisDep) -> ClaimsToken:
    await verificar_limite(redis, LIMITE_ALTAS, claims.id_sala, claims.id_participante)
    return claims


async def controlar_votos(claims: ParticipanteAutenticado, redis: RedisDep) -> ClaimsToken:
    await verificar_limite(redis, LIMITE_VOTOS, claims.id_sala, claims.id_participante)
    return claims


ParticipanteQueAgrega = Annotated[ClaimsToken, Depends(controlar_altas)]
ParticipanteQueVota = Annotated[ClaimsToken, Depends(controlar_votos)]
