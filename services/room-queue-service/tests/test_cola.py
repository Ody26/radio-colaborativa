import pytest
from radio_comun import claves

from app.configuracion import MAXIMO_CANCIONES_EN_COLA
from tests.conftest import autorizacion

CLAVE_INTERNA = {"X-Clave-Interna": "clave-interna-de-pruebas"}


@pytest.fixture
async def ruta(sala) -> str:
    return f"/api/salas/{sala['codigo']}"


async def unirse(cliente, ruta: str, apodo: str) -> dict[str, str]:
    sesion = (await cliente.post(f"{ruta}/unirse", json={"apodo": apodo})).json()
    return autorizacion(sesion["token"])


async def agregar(cliente, ruta: str, encabezados: dict[str, str], id_pista: str):
    return await cliente.post(f"{ruta}/cola", json={"proveedor": "deezer", "id_pista": id_pista}, headers=encabezados)


async def titulos(cliente, ruta: str, encabezados: dict[str, str]) -> list[str]:
    respuesta = await cliente.get(f"{ruta}/cola", headers=encabezados)
    return [elemento["pista"]["titulo"] for elemento in respuesta.json()]


async def test_agregar_cancion_usa_los_datos_del_catalogo(cliente, ruta):
    odeth = await unirse(cliente, ruta, "Odeth")

    respuesta = await agregar(cliente, ruta, odeth, "101")

    assert respuesta.status_code == 201
    elemento = respuesta.json()
    assert elemento["pista"]["titulo"] == "Canción 101"
    assert elemento["agregado_por"]["apodo"] == "Odeth"
    assert (elemento["votos_favor"], elemento["votos_contra"], elemento["puntaje"], elemento["mi_voto"]) == (0, 0, 0, 0)


async def test_cancion_inexistente_en_catalogo_devuelve_404(cliente, ruta):
    odeth = await unirse(cliente, ruta, "Odeth")

    respuesta = await agregar(cliente, ruta, odeth, "404")

    assert respuesta.status_code == 404


async def test_no_permite_canciones_duplicadas(cliente, ruta):
    odeth = await unirse(cliente, ruta, "Odeth")
    gera = await unirse(cliente, ruta, "Gera")
    await agregar(cliente, ruta, odeth, "101")

    respuesta = await agregar(cliente, ruta, gera, "101")

    assert respuesta.status_code == 409
    assert respuesta.json()["detail"] == "Esa canción ya está en la cola"


async def test_maximo_cinco_pendientes_por_participante(cliente, redis, ruta):
    odeth = await unirse(cliente, ruta, "Odeth")
    for id_pista in ("1", "2", "3", "4", "5"):
        await agregar(cliente, ruta, odeth, id_pista)
    await redis.delete(*await redis.keys("limite:*"))

    respuesta = await agregar(cliente, ruta, odeth, "6")

    assert respuesta.status_code == 409
    assert "5 canciones pendientes" in respuesta.json()["detail"]


async def test_cola_llena(cliente, redis, sala, ruta):
    await redis.zadd(claves.cola(sala["id_sala"]), {f"relleno-{i}": -i for i in range(MAXIMO_CANCIONES_EN_COLA)})
    odeth = await unirse(cliente, ruta, "Odeth")

    respuesta = await agregar(cliente, ruta, odeth, "101")

    assert respuesta.status_code == 409
    assert "llena" in respuesta.json()["detail"]


async def test_limite_de_altas_por_minuto(cliente, ruta):
    odeth = await unirse(cliente, ruta, "Odeth")
    for id_pista in ("1", "2", "3", "4", "5"):
        await agregar(cliente, ruta, odeth, id_pista)

    respuesta = await agregar(cliente, ruta, odeth, "6")

    assert respuesta.status_code == 429


async def test_votos_reordenan_la_cola(cliente, ruta):
    odeth = await unirse(cliente, ruta, "Odeth")
    gera = await unirse(cliente, ruta, "Gera")
    await agregar(cliente, ruta, odeth, "1")
    segunda = (await agregar(cliente, ruta, odeth, "2")).json()

    respuesta = await cliente.put(f"{ruta}/cola/{segunda['id_elemento']}/voto", json={"valor": 1}, headers=gera)

    assert respuesta.json()["puntaje"] == 1
    assert respuesta.json()["mi_voto"] == 1
    assert await titulos(cliente, ruta, odeth) == ["Canción 2", "Canción 1"]


async def test_en_empate_gana_la_agregada_primero(cliente, ruta):
    odeth = await unirse(cliente, ruta, "Odeth")
    gera = await unirse(cliente, ruta, "Gera")
    primera = (await agregar(cliente, ruta, odeth, "1")).json()
    segunda = (await agregar(cliente, ruta, odeth, "2")).json()

    await cliente.put(f"{ruta}/cola/{segunda['id_elemento']}/voto", json={"valor": 1}, headers=gera)
    await cliente.put(f"{ruta}/cola/{primera['id_elemento']}/voto", json={"valor": 1}, headers=odeth)

    assert await titulos(cliente, ruta, odeth) == ["Canción 1", "Canción 2"]


async def test_cambiar_y_retirar_el_voto(cliente, ruta):
    odeth = await unirse(cliente, ruta, "Odeth")
    elemento = (await agregar(cliente, ruta, odeth, "1")).json()
    ruta_voto = f"{ruta}/cola/{elemento['id_elemento']}/voto"

    a_favor = (await cliente.put(ruta_voto, json={"valor": 1}, headers=odeth)).json()
    en_contra = (await cliente.put(ruta_voto, json={"valor": -1}, headers=odeth)).json()
    retirado = (await cliente.delete(ruta_voto, headers=odeth)).json()

    assert (a_favor["votos_favor"], a_favor["votos_contra"], a_favor["puntaje"]) == (1, 0, 1)
    assert (en_contra["votos_favor"], en_contra["votos_contra"], en_contra["puntaje"]) == (0, 1, -1)
    assert (retirado["votos_favor"], retirado["votos_contra"], retirado["puntaje"], retirado["mi_voto"]) == (0, 0, 0, 0)


async def test_cada_participante_ve_su_propio_voto(cliente, ruta):
    odeth = await unirse(cliente, ruta, "Odeth")
    gera = await unirse(cliente, ruta, "Gera")
    elemento = (await agregar(cliente, ruta, odeth, "1")).json()
    await cliente.put(f"{ruta}/cola/{elemento['id_elemento']}/voto", json={"valor": -1}, headers=gera)

    vista_odeth = (await cliente.get(f"{ruta}/cola", headers=odeth)).json()[0]
    vista_gera = (await cliente.get(f"{ruta}/cola", headers=gera)).json()[0]

    assert vista_odeth["mi_voto"] == 0
    assert vista_gera["mi_voto"] == -1


async def test_votar_cancion_inexistente_devuelve_404(cliente, ruta):
    odeth = await unirse(cliente, ruta, "Odeth")

    respuesta = await cliente.put(f"{ruta}/cola/{'a' * 32}/voto", json={"valor": 1}, headers=odeth)

    assert respuesta.status_code == 404


async def test_limite_de_votos(cliente, ruta):
    odeth = await unirse(cliente, ruta, "Odeth")
    elemento = (await agregar(cliente, ruta, odeth, "1")).json()
    ruta_voto = f"{ruta}/cola/{elemento['id_elemento']}/voto"
    for indice in range(10):
        await cliente.put(ruta_voto, json={"valor": 1 if indice % 2 == 0 else -1}, headers=odeth)

    respuesta = await cliente.put(ruta_voto, json={"valor": 1}, headers=odeth)

    assert respuesta.status_code == 429


async def test_siguiente_entrega_la_de_mayor_puntaje_y_la_saca_de_la_cola(cliente, sala, ruta):
    odeth = await unirse(cliente, ruta, "Odeth")
    await agregar(cliente, ruta, odeth, "1")
    segunda = (await agregar(cliente, ruta, odeth, "2")).json()
    await cliente.put(f"{ruta}/cola/{segunda['id_elemento']}/voto", json={"valor": 1}, headers=odeth)

    respuesta = await cliente.post(f"/internal/salas/{sala['id_sala']}/siguiente", headers=CLAVE_INTERNA)

    assert respuesta.status_code == 200
    assert respuesta.json()["elemento"]["pista"]["titulo"] == "Canción 2"
    assert await titulos(cliente, ruta, odeth) == ["Canción 1"]
    votar_sonando = await cliente.put(f"{ruta}/cola/{segunda['id_elemento']}/voto", json={"valor": -1}, headers=odeth)
    assert votar_sonando.status_code == 404


async def test_cancion_vuelve_a_agregarse_solo_despues_de_sonar(cliente, sala, ruta):
    odeth = await unirse(cliente, ruta, "Odeth")
    await agregar(cliente, ruta, odeth, "1")
    siguiente = f"/internal/salas/{sala['id_sala']}/siguiente"

    await cliente.post(siguiente, headers=CLAVE_INTERNA)
    mientras_suena = await agregar(cliente, ruta, odeth, "1")
    await cliente.post(siguiente, headers=CLAVE_INTERNA)
    despues_de_sonar = await agregar(cliente, ruta, odeth, "1")

    assert mientras_suena.status_code == 409
    assert despues_de_sonar.status_code == 201


async def test_siguiente_con_cola_vacia_devuelve_nulo(cliente, sala):
    respuesta = await cliente.post(f"/internal/salas/{sala['id_sala']}/siguiente", headers=CLAVE_INTERNA)

    assert respuesta.json() == {"elemento": None}


async def test_siguiente_requiere_clave_interna(cliente, sala):
    respuesta = await cliente.post(f"/internal/salas/{sala['id_sala']}/siguiente")

    assert respuesta.status_code == 403


async def test_agregar_publica_la_cola_actualizada(cliente, redis, sala, ruta):
    odeth = await unirse(cliente, ruta, "Odeth")
    suscripcion = redis.pubsub()
    await suscripcion.subscribe(claves.canal_eventos(sala["id_sala"]))
    await suscripcion.get_message(timeout=1)

    await agregar(cliente, ruta, odeth, "1")

    mensaje = await suscripcion.get_message(ignore_subscribe_messages=True, timeout=1)
    assert mensaje is not None
    assert '"cola.actualizada"' in mensaje["data"]
    assert '"mi_voto"' not in mensaje["data"]
    await suscripcion.aclose()
