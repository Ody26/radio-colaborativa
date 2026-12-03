import json
import time
from datetime import datetime, timedelta, timezone

import pytest
from fakeredis import FakeAsyncRedis
from radio_comun import claves

from app.configuracion import CIERRE_SALA_INEXISTENTE, LATIDO_PERDIDO_MS
from app.services.conexiones import Conexion, GestorConexiones
from app.services.vigencia import GuardianSalas

ID_SALA = "a" * 32
CODIGO = "K7M4QX"
DOS_HORAS = 2 * 3600


class WebSocketSimulado:
    def __init__(self) -> None:
        self.codigo_cierre: int | None = None

    async def close(self, code: int, reason: str = "") -> None:
        self.codigo_cierre = code

    async def send_text(self, _mensaje: str) -> None:
        return None


@pytest.fixture
async def redis():
    cliente = FakeAsyncRedis(decode_responses=True)
    yield cliente
    await cliente.aclose()


async def crear_sala(redis, expira_en: timedelta = timedelta(hours=24)) -> None:
    await redis.hset(
        claves.sala(ID_SALA),
        mapping={
            "codigo": CODIGO,
            "nombre": "Previa del viernes",
            "fecha_expiracion": (datetime.now(timezone.utc) + expira_en).isoformat(),
        },
    )
    await redis.set(claves.codigo_sala(CODIGO), ID_SALA)
    for clave in (claves.sala(ID_SALA), claves.codigo_sala(CODIGO)):
        await redis.expire(clave, 60)


async def registrar_participante(redis, id_participante: str, apodo: str) -> None:
    participante = {"id_participante": id_participante, "apodo": apodo, "unido_en": "2026-11-30T00:00:00Z"}
    await redis.hset(claves.participantes(ID_SALA), id_participante, json.dumps(participante))


def gestor_con_oyente(id_participante: str = "p1") -> tuple[GestorConexiones, Conexion]:
    gestor = GestorConexiones()
    conexion = Conexion(websocket=WebSocketSimulado(), id_sala=ID_SALA, id_participante=id_participante)
    gestor.agregar(conexion)
    return gestor, conexion


async def test_con_oyentes_la_sala_se_renueva_dos_horas(redis):
    await crear_sala(redis)
    gestor, _ = gestor_con_oyente()

    await GuardianSalas(redis, gestor).revisar(ID_SALA)

    assert DOS_HORAS - 60 <= await redis.ttl(claves.sala(ID_SALA)) <= DOS_HORAS
    assert await redis.ttl(claves.codigo_sala(CODIGO)) > DOS_HORAS - 60


async def test_nunca_pasa_del_maximo_de_vida_de_la_sala(redis):
    await crear_sala(redis, expira_en=timedelta(minutes=10))
    gestor, _ = gestor_con_oyente()

    await GuardianSalas(redis, gestor).revisar(ID_SALA)

    assert await redis.ttl(claves.sala(ID_SALA)) <= 600


async def test_cierra_las_conexiones_de_una_sala_que_expiro(redis):
    gestor, conexion = gestor_con_oyente()

    await GuardianSalas(redis, gestor).revisar(ID_SALA)

    assert conexion.websocket.codigo_cierre == CIERRE_SALA_INEXISTENTE
    assert gestor.salas_activas() == []


async def test_registra_el_latido_de_las_conexiones_propias(redis):
    await crear_sala(redis)
    gestor, conexion = gestor_con_oyente()
    await redis.hset(claves.conexiones(ID_SALA), conexion.id_conexion, "p1")

    await GuardianSalas(redis, gestor).revisar(ID_SALA)

    latido = await redis.zscore(claves.latidos(ID_SALA), conexion.id_conexion)
    assert latido is not None and latido > time.time() * 1000 - 5000
    assert await redis.hexists(claves.conexiones(ID_SALA), conexion.id_conexion)


async def test_limpia_conexiones_perdidas_y_avisa_la_salida(redis):
    await crear_sala(redis)
    await registrar_participante(redis, "p9", "Gera")
    await redis.hset(claves.conexiones(ID_SALA), "perdida", "p9")
    await redis.zadd(claves.latidos(ID_SALA), {"perdida": int(time.time() * 1000) - LATIDO_PERDIDO_MS - 1000})
    gestor, _ = gestor_con_oyente()
    suscripcion = redis.pubsub()
    await suscripcion.subscribe(claves.canal_eventos(ID_SALA))
    await suscripcion.get_message(timeout=1)

    await GuardianSalas(redis, gestor).revisar(ID_SALA)

    assert not await redis.hexists(claves.conexiones(ID_SALA), "perdida")
    mensaje = await suscripcion.get_message(ignore_subscribe_messages=True, timeout=1)
    assert json.loads(mensaje["data"]) == {
        "tipo": "participante.salio",
        "datos": {"id_participante": "p9", "apodo": "Gera", "unido_en": "2026-11-30T00:00:00Z"},
    }
    await suscripcion.aclose()


async def test_limpia_conexiones_sin_latido(redis):
    await crear_sala(redis)
    await redis.hset(claves.conexiones(ID_SALA), "huerfana", "p9")
    gestor, _ = gestor_con_oyente()

    await GuardianSalas(redis, gestor).revisar(ID_SALA)

    assert not await redis.hexists(claves.conexiones(ID_SALA), "huerfana")


async def test_no_avisa_salida_si_el_participante_sigue_en_otra_pestana(redis):
    await crear_sala(redis)
    await registrar_participante(redis, "p1", "Odeth")
    gestor, conexion = gestor_con_oyente("p1")
    await redis.hset(claves.conexiones(ID_SALA), mapping={conexion.id_conexion: "p1", "vieja": "p1"})
    await redis.zadd(claves.latidos(ID_SALA), {"vieja": 0})
    suscripcion = redis.pubsub()
    await suscripcion.subscribe(claves.canal_eventos(ID_SALA))
    await suscripcion.get_message(timeout=1)

    await GuardianSalas(redis, gestor).revisar(ID_SALA)

    assert await suscripcion.get_message(ignore_subscribe_messages=True, timeout=0.2) is None
    await suscripcion.aclose()
