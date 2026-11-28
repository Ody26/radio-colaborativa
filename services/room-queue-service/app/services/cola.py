from datetime import datetime, timezone
from uuid import uuid4

from radio_comun import claves
from radio_comun.errores import ConflictoNegocio, RecursoNoEncontrado
from radio_comun.eventos import publicar_evento
from radio_comun.modelos import Pista
from redis.asyncio import Redis

from app.configuracion import MAXIMO_CANCIONES_EN_COLA, MAXIMO_PENDIENTES_POR_PARTICIPANTE
from app.schemas.cola import ElementoCola, RegistroElemento, ValorVoto
from app.schemas.participante import Participante
from app.schemas.sala import SalaPublica
from app.services.salas import renovar_vigencia

# El puntaje de la cola combina votos y orden de llegada: puntaje × FACTOR − secuencia.
# Así, a igual puntaje, la canción agregada primero (secuencia menor) queda arriba.
FACTOR_PUNTAJE = 1_000_000

_SCRIPT_AGREGAR = """
local cola, elementos, origenes, pistas, pendientes, secuencia = KEYS[1], KEYS[2], KEYS[3], KEYS[4], KEYS[5], KEYS[6]
local clave_pista, id_participante, id_elemento, registro = ARGV[1], ARGV[2], ARGV[3], ARGV[4]
if redis.call('ZCARD', cola) >= tonumber(ARGV[5]) then return 'cola_llena' end
if redis.call('SISMEMBER', pistas, clave_pista) == 1 then return 'duplicada' end
if tonumber(redis.call('HGET', pendientes, id_participante) or '0') >= tonumber(ARGV[6]) then return 'limite_personal' end
local orden = redis.call('INCR', secuencia)
redis.call('ZADD', cola, -orden, id_elemento)
redis.call('HSET', elementos, id_elemento, registro)
redis.call('HSET', origenes, id_elemento, clave_pista .. '|' .. id_participante)
redis.call('SADD', pistas, clave_pista)
redis.call('HINCRBY', pendientes, id_participante, 1)
return 'ok'
"""

_SCRIPT_VOTAR = """
local cola, votos, conteos = KEYS[1], KEYS[2], KEYS[3]
local id_elemento, campo, nuevo, factor = ARGV[1], ARGV[1] .. ':' .. ARGV[2], tonumber(ARGV[3]), tonumber(ARGV[4])
if not redis.call('ZSCORE', cola, id_elemento) then return 0 end
local anterior = tonumber(redis.call('HGET', votos, campo) or '0')
if anterior == nuevo then return 1 end
if anterior == 1 then redis.call('HINCRBY', conteos, id_elemento .. ':favor', -1) end
if anterior == -1 then redis.call('HINCRBY', conteos, id_elemento .. ':contra', -1) end
if nuevo == 1 then redis.call('HINCRBY', conteos, id_elemento .. ':favor', 1) end
if nuevo == -1 then redis.call('HINCRBY', conteos, id_elemento .. ':contra', 1) end
if nuevo == 0 then redis.call('HDEL', votos, campo) else redis.call('HSET', votos, campo, nuevo) end
redis.call('ZINCRBY', cola, (nuevo - anterior) * factor, id_elemento)
return 1
"""

_SCRIPT_SIGUIENTE = """
local cola, elementos, origenes, pistas, pendientes, sonando, conteos, votos =
  KEYS[1], KEYS[2], KEYS[3], KEYS[4], KEYS[5], KEYS[6], KEYS[7], KEYS[8]
local anterior = redis.call('GET', sonando)
if anterior then
  local origen = redis.call('HGET', origenes, anterior)
  if origen then redis.call('SREM', pistas, string.match(origen, '^(.*)|')) end
  redis.call('HDEL', elementos, anterior)
  redis.call('HDEL', origenes, anterior)
  redis.call('HDEL', conteos, anterior .. ':favor', anterior .. ':contra')
  redis.call('DEL', sonando)
end
local siguiente = redis.call('ZPOPMAX', cola)
if #siguiente == 0 then return false end
local id_elemento = siguiente[1]
redis.call('SET', sonando, id_elemento)
local prefijo = id_elemento .. ':'
for _, campo in ipairs(redis.call('HKEYS', votos)) do
  if string.sub(campo, 1, #prefijo) == prefijo then redis.call('HDEL', votos, campo) end
end
local id_participante = string.match(redis.call('HGET', origenes, id_elemento), '|(.*)$')
if redis.call('HINCRBY', pendientes, id_participante, -1) <= 0 then redis.call('HDEL', pendientes, id_participante) end
return id_elemento
"""

_MENSAJES_RECHAZO = {
    "cola_llena": f"La cola está llena (máximo {MAXIMO_CANCIONES_EN_COLA} canciones). Espera a que avance.",
    "duplicada": "Esa canción ya está en la cola",
    "limite_personal": f"Ya tienes {MAXIMO_PENDIENTES_POR_PARTICIPANTE} canciones pendientes. Espera a que suene alguna.",
}

_PARTICIPANTE_DESCONOCIDO = "Alguien"


async def agregar_cancion(redis: Redis, sala: SalaPublica, id_participante: str, pista: Pista) -> ElementoCola:
    registro = RegistroElemento(
        id_elemento=uuid4().hex,
        pista=pista,
        id_participante=id_participante,
        agregado_en=datetime.now(timezone.utc),
    )
    resultado = await redis.eval(
        _SCRIPT_AGREGAR,
        6,
        claves.cola(sala.id_sala),
        claves.elementos(sala.id_sala),
        claves.origen_elementos(sala.id_sala),
        claves.pistas_en_cola(sala.id_sala),
        claves.pendientes_por_participante(sala.id_sala),
        claves.secuencia(sala.id_sala),
        f"{pista.proveedor}:{pista.id_pista}",
        id_participante,
        registro.id_elemento,
        registro.model_dump_json(),
        MAXIMO_CANCIONES_EN_COLA,
        MAXIMO_PENDIENTES_POR_PARTICIPANTE,
    )
    if resultado != "ok":
        raise ConflictoNegocio(_MENSAJES_RECHAZO[resultado])

    await renovar_vigencia(redis, sala)
    await _publicar_cola(redis, sala.id_sala)
    return await _obtener_elemento(redis, sala.id_sala, registro.id_elemento, id_participante)


async def votar(redis: Redis, sala: SalaPublica, id_participante: str, id_elemento: str, valor: ValorVoto) -> ElementoCola:
    votable = await redis.eval(
        _SCRIPT_VOTAR,
        3,
        claves.cola(sala.id_sala),
        claves.votos(sala.id_sala),
        claves.conteos_votos(sala.id_sala),
        id_elemento,
        id_participante,
        valor,
        FACTOR_PUNTAJE,
    )
    if not votable:
        raise RecursoNoEncontrado("Esa canción ya no está en la cola")

    await renovar_vigencia(redis, sala)
    await _publicar_cola(redis, sala.id_sala)
    return await _obtener_elemento(redis, sala.id_sala, id_elemento, id_participante)


async def listar_cola(redis: Redis, id_sala: str, id_participante: str | None = None) -> list[ElementoCola]:
    ids = await redis.zrevrange(claves.cola(id_sala), 0, -1)
    return await _construir_elementos(redis, id_sala, ids, id_participante)


async def avanzar(redis: Redis, sala: SalaPublica) -> ElementoCola | None:
    id_elemento = await redis.eval(
        _SCRIPT_SIGUIENTE,
        8,
        claves.cola(sala.id_sala),
        claves.elementos(sala.id_sala),
        claves.origen_elementos(sala.id_sala),
        claves.pistas_en_cola(sala.id_sala),
        claves.pendientes_por_participante(sala.id_sala),
        claves.elemento_sonando(sala.id_sala),
        claves.conteos_votos(sala.id_sala),
        claves.votos(sala.id_sala),
    )
    await renovar_vigencia(redis, sala)
    await _publicar_cola(redis, sala.id_sala)
    if not id_elemento:
        return None
    elementos = await _construir_elementos(redis, sala.id_sala, [id_elemento], None)
    return elementos[0] if elementos else None


async def _obtener_elemento(redis: Redis, id_sala: str, id_elemento: str, id_participante: str) -> ElementoCola:
    elementos = await _construir_elementos(redis, id_sala, [id_elemento], id_participante)
    if not elementos:
        raise RecursoNoEncontrado("Esa canción ya no está en la cola")
    return elementos[0]


async def _construir_elementos(
    redis: Redis, id_sala: str, ids: list[str], id_participante: str | None
) -> list[ElementoCola]:
    if not ids:
        return []

    async with redis.pipeline(transaction=False) as pipeline:
        pipeline.hmget(claves.elementos(id_sala), ids)
        pipeline.hmget(claves.conteos_votos(id_sala), [f"{i}:{tipo}" for i in ids for tipo in ("favor", "contra")])
        pipeline.hmget(claves.votos(id_sala), [f"{i}:{id_participante}" for i in ids] if id_participante else ids[:1])
        pipeline.hgetall(claves.participantes(id_sala))
        registros, conteos, mis_votos, participantes = await pipeline.execute()

    elementos = []
    for indice, (id_elemento, crudo) in enumerate(zip(ids, registros)):
        if crudo is None:
            continue
        registro = RegistroElemento.model_validate_json(crudo)
        favor = int(conteos[indice * 2] or 0)
        contra = int(conteos[indice * 2 + 1] or 0)
        participante = participantes.get(registro.id_participante)
        elementos.append(
            ElementoCola(
                id_elemento=id_elemento,
                pista=registro.pista,
                agregado_por=(
                    Participante.model_validate_json(participante)
                    if participante
                    else Participante(
                        id_participante=registro.id_participante,
                        apodo=_PARTICIPANTE_DESCONOCIDO,
                        unido_en=registro.agregado_en,
                    )
                ),
                agregado_en=registro.agregado_en,
                votos_favor=favor,
                votos_contra=contra,
                puntaje=favor - contra,
                mi_voto=int(mis_votos[indice] or 0) if id_participante else 0,
            )
        )
    return elementos


async def _publicar_cola(redis: Redis, id_sala: str) -> None:
    cola = await listar_cola(redis, id_sala)
    await publicar_evento(
        redis,
        id_sala,
        "cola.actualizada",
        {"cola": [elemento.model_dump(mode="json", exclude={"mi_voto"}) for elemento in cola]},
    )
