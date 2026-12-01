import asyncio
import json
import time

import pytest
from fakeredis import FakeAsyncRedis
from radio_comun import claves

from app.configuracion import MARGEN_INICIO_MS
from app.services.conexiones import GestorConexiones
from app.services.reproduccion import ReproductorSalas, obtener_estado

ID_SALA = "a" * 32


def elemento(id_elemento: str, titulo: str, duracion: int = 30) -> dict:
    return {
        "id_elemento": id_elemento,
        "pista": {
            "id_pista": id_elemento,
            "proveedor": "deezer",
            "titulo": titulo,
            "artista": "Brisa Sur",
            "album": "Marea",
            "portada_url": "https://e-cdns-images.dzcdn.net/images/cover/1/250x250.jpg",
            "duracion": duracion,
            "audio_url": f"https://cdns-preview.dzcdn.net/stream/{id_elemento}.mp3",
        },
        "agregado_por": {"id_participante": "p1", "apodo": "Odeth", "unido_en": "2026-11-29T00:00:00Z"},
        "agregado_en": "2026-11-29T00:00:00Z",
        "votos_favor": 0,
        "votos_contra": 0,
        "puntaje": 0,
    }


class ServiciosSimulados:
    def __init__(self, *elementos: dict) -> None:
        self.pendientes = list(elementos)
        self.llamadas = 0

    async def siguiente_elemento(self, _id_sala: str) -> dict | None:
        self.llamadas += 1
        await asyncio.sleep(0)
        return self.pendientes.pop(0) if self.pendientes else None

    async def refrescar_pista(self, pista: dict) -> dict:
        return {**pista, "audio_url": f"{pista['audio_url']}?fresca"}


@pytest.fixture
async def redis():
    cliente = FakeAsyncRedis(decode_responses=True)
    yield cliente
    await cliente.aclose()


def crear_reproductor(redis, servicios: ServiciosSimulados) -> ReproductorSalas:
    return ReproductorSalas(redis, GestorConexiones(), servicios)


async def poner_en_cola(redis, cantidad: int = 1) -> None:
    await redis.zadd(claves.cola(ID_SALA), {f"e{i}": -i for i in range(cantidad)})


async def guardar_sonando(redis, id_elemento: str, iniciado_en_ms: int, duracion: int = 30) -> None:
    await redis.hset(
        claves.reproduccion(ID_SALA),
        mapping={
            "estado": "reproduciendo",
            "elemento": json.dumps(elemento(id_elemento, "Sonando")),
            "iniciado_en_ms": iniciado_en_ms,
            "duracion": duracion,
        },
    )


async def test_sala_vacia_queda_en_espera(redis):
    servicios = ServiciosSimulados()

    await crear_reproductor(redis, servicios).revisar(ID_SALA)

    assert servicios.llamadas == 0
    assert (await obtener_estado(redis, ID_SALA)).estado == "en_espera"


async def test_la_primera_cancion_empieza_de_inmediato_con_margen(redis):
    await poner_en_cola(redis)
    servicios = ServiciosSimulados(elemento("e0", "Marea alta"))
    antes = int(time.time() * 1000)

    await crear_reproductor(redis, servicios).revisar(ID_SALA)

    estado = await obtener_estado(redis, ID_SALA)
    assert estado.estado == "reproduciendo"
    assert estado.elemento["pista"]["titulo"] == "Marea alta"
    assert estado.duracion == 30
    assert antes + MARGEN_INICIO_MS <= estado.iniciado_en_ms <= antes + MARGEN_INICIO_MS + 1000


async def test_refresca_la_url_del_audio_antes_de_reproducir(redis):
    await poner_en_cola(redis)
    servicios = ServiciosSimulados(elemento("e0", "Marea alta"))

    await crear_reproductor(redis, servicios).revisar(ID_SALA)

    estado = await obtener_estado(redis, ID_SALA)
    assert estado.elemento["pista"]["audio_url"].endswith("?fresca")


async def test_publica_el_nuevo_estado_a_la_sala(redis):
    await poner_en_cola(redis)
    suscripcion = redis.pubsub()
    await suscripcion.subscribe(claves.canal_eventos(ID_SALA))
    await suscripcion.get_message(timeout=1)

    await crear_reproductor(redis, ServiciosSimulados(elemento("e0", "Marea alta"))).revisar(ID_SALA)

    mensaje = await suscripcion.get_message(ignore_subscribe_messages=True, timeout=1)
    assert json.loads(mensaje["data"])["tipo"] == "reproduccion.estado"
    await suscripcion.aclose()


async def test_no_avanza_antes_de_que_termine_la_cancion(redis):
    await guardar_sonando(redis, "e0", int(time.time() * 1000))
    await poner_en_cola(redis)
    servicios = ServiciosSimulados(elemento("e1", "Siguiente"))

    await crear_reproductor(redis, servicios).revisar(ID_SALA)

    assert servicios.llamadas == 0


async def test_al_terminar_pasa_a_la_siguiente(redis):
    await guardar_sonando(redis, "e0", int(time.time() * 1000) - 31_000)
    servicios = ServiciosSimulados(elemento("e1", "Siguiente"))

    await crear_reproductor(redis, servicios).revisar(ID_SALA)

    assert (await obtener_estado(redis, ID_SALA)).elemento["id_elemento"] == "e1"


async def test_al_terminar_sin_cola_queda_en_espera(redis):
    await guardar_sonando(redis, "e0", int(time.time() * 1000) - 31_000)

    await crear_reproductor(redis, ServiciosSimulados()).revisar(ID_SALA)

    assert (await obtener_estado(redis, ID_SALA)).estado == "en_espera"


async def test_ignora_fallos_de_una_cancion_que_ya_no_suena(redis):
    await guardar_sonando(redis, "e0", int(time.time() * 1000))
    servicios = ServiciosSimulados(elemento("e1", "Siguiente"))

    await crear_reproductor(redis, servicios).reportar_fallo(ID_SALA, "p1", "otro")

    assert servicios.llamadas == 0


async def test_omite_la_cancion_cuando_falla_a_la_mitad_de_la_sala(redis):
    await guardar_sonando(redis, "e0", int(time.time() * 1000))
    await redis.hset(claves.conexiones(ID_SALA), mapping={"c1": "p1", "c2": "p2", "c3": "p3", "c4": "p4"})
    servicios = ServiciosSimulados(elemento("e1", "Siguiente"))
    reproductor = crear_reproductor(redis, servicios)

    await reproductor.reportar_fallo(ID_SALA, "p1", "e0")
    await reproductor.reportar_fallo(ID_SALA, "p1", "e0")
    assert servicios.llamadas == 0

    await reproductor.reportar_fallo(ID_SALA, "p2", "e0")
    assert (await obtener_estado(redis, ID_SALA)).elemento["id_elemento"] == "e1"
    assert await redis.scard(claves.reportes_fallo(ID_SALA)) == 0


async def test_un_solo_oyente_puede_omitir_su_cancion(redis):
    await guardar_sonando(redis, "e0", int(time.time() * 1000))
    await redis.hset(claves.conexiones(ID_SALA), "c1", "p1")
    servicios = ServiciosSimulados(elemento("e1", "Siguiente"))

    await crear_reproductor(redis, servicios).reportar_fallo(ID_SALA, "p1", "e0")

    assert servicios.llamadas == 1


async def test_dos_avances_simultaneos_solo_piden_una_cancion(redis):
    servicios = ServiciosSimulados(elemento("e0", "Primera"), elemento("e1", "Segunda"))
    reproductor = crear_reproductor(redis, servicios)

    await asyncio.gather(reproductor.avanzar(ID_SALA), reproductor.avanzar(ID_SALA))

    assert servicios.llamadas == 1
