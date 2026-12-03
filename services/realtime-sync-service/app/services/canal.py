import asyncio
import json
import time
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import jwt
from fastapi import WebSocket
from pydantic import ValidationError
from radio_comun import claves
from radio_comun.errores import ErrorDominio, LimiteFrecuenciaExcedido, mensaje_validacion
from radio_comun.eventos import publicar_evento
from radio_comun.limite_frecuencia import verificar_limite
from radio_comun.seguridad import decodificar_token
from redis.asyncio import Redis

from app.configuracion import (
    CAPACIDAD_MAXIMA_SALA,
    CIERRE_NO_AUTORIZADO,
    CIERRE_SALA_INEXISTENTE,
    CIERRE_SALA_LLENA,
    EFECTOS_DISPONIBLES,
    LIMITE_CHAT,
    LIMITE_EFECTOS,
    MAXIMO_MENSAJES_GUARDADOS,
    SEGUNDOS_PARA_AUTENTICAR,
)
from app.schemas.mensajes import (
    Autenticar,
    EnviarChat,
    EnviarEfecto,
    MensajeChat,
    Participante,
    Ping,
    ReporteFallo,
    Sobre,
    sobre,
)
from app.services import sala
from app.services.conexiones import Conexion
from app.services.reproduccion import ReproductorSalas, obtener_estado


class CierreCanal(Exception):
    def __init__(self, codigo: int, motivo: str) -> None:
        super().__init__(motivo)
        self.codigo = codigo
        self.motivo = motivo


class MensajeInvalido(ErrorDominio):
    pass


async def autenticar(websocket: WebSocket, redis: Redis, codigo: str) -> Conexion:
    try:
        texto = await asyncio.wait_for(websocket.receive_text(), timeout=SEGUNDOS_PARA_AUTENTICAR)
        mensaje = Sobre.model_validate_json(texto)
        if mensaje.tipo != "autenticar":
            raise ValueError("El primer mensaje debe ser de autenticación")
        claims = decodificar_token(Autenticar.model_validate(mensaje.datos).token)
    except (asyncio.TimeoutError, ValueError, ValidationError, jwt.InvalidTokenError):
        raise CierreCanal(CIERRE_NO_AUTORIZADO, "Sesión inválida") from None

    id_sala = await sala.obtener_id_sala(redis, codigo)
    if id_sala is None:
        raise CierreCanal(CIERRE_SALA_INEXISTENTE, "La sala no existe o ya expiró")
    if claims.id_sala != id_sala or await sala.obtener_participante(redis, id_sala, claims.id_participante) is None:
        raise CierreCanal(CIERRE_NO_AUTORIZADO, "Tu sesión no corresponde a esta sala")

    conectados = await sala.ids_conectados(redis, id_sala)
    if claims.id_participante not in conectados and len(conectados) >= CAPACIDAD_MAXIMA_SALA:
        raise CierreCanal(CIERRE_SALA_LLENA, "La sala está llena")

    return Conexion(websocket=websocket, id_sala=id_sala, id_participante=claims.id_participante)


async def registrar(redis: Redis, conexion: Conexion) -> None:
    ya_conectado = conexion.id_participante in await sala.ids_conectados(redis, conexion.id_sala)
    async with redis.pipeline(transaction=True) as pipeline:
        pipeline.hset(claves.conexiones(conexion.id_sala), conexion.id_conexion, conexion.id_participante)
        pipeline.zadd(claves.latidos(conexion.id_sala), {conexion.id_conexion: int(time.time() * 1000)})
        await pipeline.execute()
    await sala.alinear_vigencia(
        redis, conexion.id_sala, claves.conexiones(conexion.id_sala), claves.latidos(conexion.id_sala)
    )
    if not ya_conectado:
        await _publicar_participante(redis, conexion, "participante.unido")


async def desregistrar(redis: Redis, conexion: Conexion) -> None:
    async with redis.pipeline(transaction=True) as pipeline:
        pipeline.hdel(claves.conexiones(conexion.id_sala), conexion.id_conexion)
        pipeline.zrem(claves.latidos(conexion.id_sala), conexion.id_conexion)
        await pipeline.execute()
    if conexion.id_participante not in await sala.ids_conectados(redis, conexion.id_sala):
        await _publicar_participante(redis, conexion, "participante.salio")


async def estado_inicial(redis: Redis, id_sala: str) -> dict[str, Any]:
    mensajes = await redis.lrange(claves.chat(id_sala), 0, -1)
    return sobre(
        "sala.estado",
        {
            "sala": (await sala.obtener_resumen(redis, id_sala)).model_dump(mode="json"),
            "participantes": [
                participante.model_dump(mode="json") for participante in await sala.participantes_conectados(redis, id_sala)
            ],
            "reproduccion": (await obtener_estado(redis, id_sala)).model_dump(mode="json"),
            "mensajes": [json.loads(mensaje) for mensaje in mensajes],
        },
    )


async def atender(redis: Redis, reproductor: ReproductorSalas, conexion: Conexion, texto: str) -> None:
    try:
        mensaje = Sobre.model_validate_json(texto)
        match mensaje.tipo:
            case "chat.enviar":
                await _enviar_chat(redis, conexion, EnviarChat.model_validate(mensaje.datos).texto)
            case "efecto.enviar":
                await _enviar_efecto(redis, conexion, EnviarEfecto.model_validate(mensaje.datos).id_efecto)
            case "reproduccion.fallo":
                reporte = ReporteFallo.model_validate(mensaje.datos)
                await reproductor.reportar_fallo(conexion.id_sala, conexion.id_participante, reporte.id_elemento)
            case "tiempo.ping":
                ping = Ping.model_validate(mensaje.datos)
                await conexion.enviar(
                    sobre("tiempo.pong", {"cliente_ms": ping.cliente_ms, "servidor_ms": int(time.time() * 1000)})
                )
            case _:
                raise MensajeInvalido("Mensaje no reconocido")
    except ValidationError as error:
        errores = error.errors()
        await _enviar_error(conexion, mensaje_validacion(errores[0]) if errores else "Mensaje inválido")
    except LimiteFrecuenciaExcedido as error:
        await _enviar_error(conexion, error.detalle, error.reintentar_en)
    except ErrorDominio as error:
        await _enviar_error(conexion, error.detalle)


async def _enviar_chat(redis: Redis, conexion: Conexion, texto: str) -> None:
    participante = await _participante_actual(redis, conexion)
    await verificar_limite(redis, LIMITE_CHAT, conexion.id_sala, conexion.id_participante)
    mensaje = MensajeChat(
        id_mensaje=uuid4().hex,
        participante=participante,
        texto=texto,
        enviado_en=datetime.now(timezone.utc),
    )
    clave_chat = claves.chat(conexion.id_sala)
    async with redis.pipeline(transaction=True) as pipeline:
        pipeline.rpush(clave_chat, mensaje.model_dump_json())
        pipeline.ltrim(clave_chat, -MAXIMO_MENSAJES_GUARDADOS, -1)
        await pipeline.execute()
    await sala.alinear_vigencia(redis, conexion.id_sala, clave_chat)
    await publicar_evento(redis, conexion.id_sala, "chat.mensaje", mensaje.model_dump(mode="json"))


async def _enviar_efecto(redis: Redis, conexion: Conexion, id_efecto: str) -> None:
    if id_efecto not in EFECTOS_DISPONIBLES:
        raise MensajeInvalido("Ese efecto de sonido no existe")
    participante = await _participante_actual(redis, conexion)
    await verificar_limite(redis, LIMITE_EFECTOS, conexion.id_sala, conexion.id_participante)
    await publicar_evento(
        redis,
        conexion.id_sala,
        "efecto.reproducir",
        {"id_efecto": id_efecto, "participante": participante.model_dump(mode="json")},
    )


async def _participante_actual(redis: Redis, conexion: Conexion) -> Participante:
    participante = await sala.obtener_participante(redis, conexion.id_sala, conexion.id_participante)
    if participante is None:
        raise MensajeInvalido("Ya no perteneces a esta sala. Vuelve a unirte.")
    return participante


async def _publicar_participante(redis: Redis, conexion: Conexion, tipo: str) -> None:
    participante = await sala.obtener_participante(redis, conexion.id_sala, conexion.id_participante)
    if participante is not None:
        await publicar_evento(redis, conexion.id_sala, tipo, participante.model_dump(mode="json"))


async def _enviar_error(conexion: Conexion, detalle: str, reintentar_en: int | None = None) -> None:
    datos: dict[str, Any] = {"detalle": detalle}
    if reintentar_en is not None:
        datos["reintentar_en"] = reintentar_en
    await conexion.enviar(sobre("error", datos))
