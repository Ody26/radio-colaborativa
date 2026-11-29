import json
import time

import pytest
from fastapi.websockets import WebSocketDisconnect
from radio_comun import claves

from app.configuracion import CAPACIDAD_MAXIMA_SALA, MAXIMO_MENSAJES_GUARDADOS
from tests.conftest import CODIGO, ID_SALA, autenticar, esperar, registrar_participante

RUTA = f"/ws/salas/{CODIGO}"


def codigo_de_cierre(websocket) -> int:
    with pytest.raises(WebSocketDisconnect) as cierre:
        websocket.receive_text()
    return cierre.value.code


def test_al_autenticarse_recibe_el_estado_de_la_sala(cliente, redis):
    token = registrar_participante(redis, "p1", "Odeth")

    with cliente.websocket_connect(RUTA) as websocket:
        autenticar(websocket, token)
        estado = esperar(websocket, "sala.estado")

    assert estado["sala"]["nombre"] == "Previa del viernes"
    assert [p["apodo"] for p in estado["participantes"]] == ["Odeth"]
    assert estado["reproduccion"]["estado"] == "en_espera"
    assert estado["mensajes"] == []


def test_acepta_el_codigo_en_minusculas(cliente, redis):
    token = registrar_participante(redis, "p1", "Odeth")

    with cliente.websocket_connect(RUTA.lower()) as websocket:
        autenticar(websocket, token)
        assert esperar(websocket, "sala.estado")["sala"]["codigo"] == CODIGO


def test_el_primer_mensaje_debe_ser_de_autenticacion(cliente):
    with cliente.websocket_connect(RUTA) as websocket:
        websocket.send_json({"tipo": "chat.enviar", "datos": {"texto": "hola"}})
        assert codigo_de_cierre(websocket) == 4401


def test_rechaza_token_invalido(cliente):
    with cliente.websocket_connect(RUTA) as websocket:
        autenticar(websocket, "no-es-un-token")
        assert codigo_de_cierre(websocket) == 4401


def test_rechaza_token_de_otra_sala(cliente, redis):
    token = registrar_participante(redis, "p1", "Odeth", id_sala="b" * 32)

    with cliente.websocket_connect(RUTA) as websocket:
        autenticar(websocket, token)
        assert codigo_de_cierre(websocket) == 4401


def test_sala_inexistente(cliente, redis):
    token = registrar_participante(redis, "p1", "Odeth")

    with cliente.websocket_connect("/ws/salas/ZZZZZZ") as websocket:
        autenticar(websocket, token)
        assert codigo_de_cierre(websocket) == 4404


def test_sala_llena(cliente, redis):
    redis.hset(claves.conexiones(ID_SALA), mapping={f"c{i}": f"otro{i}" for i in range(CAPACIDAD_MAXIMA_SALA)})
    token = registrar_participante(redis, "p1", "Odeth")

    with cliente.websocket_connect(RUTA) as websocket:
        autenticar(websocket, token)
        assert codigo_de_cierre(websocket) == 4409


def test_avisa_cuando_alguien_entra_y_sale(cliente, redis):
    token_odeth = registrar_participante(redis, "p1", "Odeth")
    token_gera = registrar_participante(redis, "p2", "Gera")

    with cliente.websocket_connect(RUTA) as odeth:
        autenticar(odeth, token_odeth)
        esperar(odeth, "sala.estado")
        with cliente.websocket_connect(RUTA) as gera:
            autenticar(gera, token_gera)
            esperar(gera, "sala.estado")
            assert esperar(odeth, "participante.unido", lambda datos: datos["apodo"] == "Gera")
        assert esperar(odeth, "participante.salio", lambda datos: datos["apodo"] == "Gera")

    assert redis.hlen(claves.conexiones(ID_SALA)) == 0


def test_el_chat_llega_a_todos_y_se_guarda(cliente, redis):
    token_odeth = registrar_participante(redis, "p1", "Odeth")
    token_gera = registrar_participante(redis, "p2", "Gera")

    with cliente.websocket_connect(RUTA) as odeth, cliente.websocket_connect(RUTA) as gera:
        autenticar(odeth, token_odeth)
        autenticar(gera, token_gera)
        esperar(odeth, "sala.estado")
        esperar(gera, "sala.estado")

        odeth.send_json({"tipo": "chat.enviar", "datos": {"texto": "¡súbanle a esa!"}})
        mensaje = esperar(gera, "chat.mensaje")

    assert mensaje["texto"] == "¡súbanle a esa!"
    assert mensaje["participante"]["apodo"] == "Odeth"
    assert redis.llen(claves.chat(ID_SALA)) == 1


def test_el_chat_conserva_solo_los_ultimos_mensajes(cliente, redis):
    redis.rpush(claves.chat(ID_SALA), *[json.dumps({"relleno": i}) for i in range(MAXIMO_MENSAJES_GUARDADOS)])
    token = registrar_participante(redis, "p1", "Odeth")

    with cliente.websocket_connect(RUTA) as websocket:
        autenticar(websocket, token)
        esperar(websocket, "sala.estado")
        websocket.send_json({"tipo": "chat.enviar", "datos": {"texto": "nuevo"}})
        esperar(websocket, "chat.mensaje")

    assert redis.llen(claves.chat(ID_SALA)) == MAXIMO_MENSAJES_GUARDADOS
    assert json.loads(redis.lindex(claves.chat(ID_SALA), -1))["texto"] == "nuevo"


def test_el_chat_rechaza_html(cliente, redis):
    token = registrar_participante(redis, "p1", "Odeth")

    with cliente.websocket_connect(RUTA) as websocket:
        autenticar(websocket, token)
        esperar(websocket, "sala.estado")
        websocket.send_json({"tipo": "chat.enviar", "datos": {"texto": "<script>alert(1)</script>"}})
        error = esperar(websocket, "error")

    assert "etiquetas HTML" in error["detalle"]
    assert redis.llen(claves.chat(ID_SALA)) == 0


def test_limite_de_mensajes_de_chat(cliente, redis):
    token = registrar_participante(redis, "p1", "Odeth")

    with cliente.websocket_connect(RUTA) as websocket:
        autenticar(websocket, token)
        esperar(websocket, "sala.estado")
        for indice in range(5):
            websocket.send_json({"tipo": "chat.enviar", "datos": {"texto": f"mensaje {indice}"}})
            esperar(websocket, "chat.mensaje")
        websocket.send_json({"tipo": "chat.enviar", "datos": {"texto": "uno más"}})
        error = esperar(websocket, "error")

    assert error["reintentar_en"] >= 1


def test_efectos_de_sonido(cliente, redis):
    token = registrar_participante(redis, "p1", "Odeth")

    with cliente.websocket_connect(RUTA) as websocket:
        autenticar(websocket, token)
        esperar(websocket, "sala.estado")

        websocket.send_json({"tipo": "efecto.enviar", "datos": {"id_efecto": "aplausos"}})
        efecto = esperar(websocket, "efecto.reproducir")
        websocket.send_json({"tipo": "efecto.enviar", "datos": {"id_efecto": "risas"}})
        limite = esperar(websocket, "error")
        websocket.send_json({"tipo": "efecto.enviar", "datos": {"id_efecto": "explosion"}})
        desconocido = esperar(websocket, "error")

    assert efecto == {"id_efecto": "aplausos", "participante": efecto["participante"]}
    assert efecto["participante"]["apodo"] == "Odeth"
    assert "reintentar_en" in limite
    assert desconocido["detalle"] == "Ese efecto de sonido no existe"


def test_responde_al_ping_con_la_hora_del_servidor(cliente, redis):
    token = registrar_participante(redis, "p1", "Odeth")

    with cliente.websocket_connect(RUTA) as websocket:
        autenticar(websocket, token)
        esperar(websocket, "sala.estado")
        websocket.send_json({"tipo": "tiempo.ping", "datos": {"cliente_ms": 123}})
        pong = esperar(websocket, "tiempo.pong")

    assert pong["cliente_ms"] == 123
    assert abs(pong["servidor_ms"] - time.time() * 1000) < 5000


def test_retransmite_eventos_de_otros_servicios(cliente, redis):
    token = registrar_participante(redis, "p1", "Odeth")

    with cliente.websocket_connect(RUTA) as websocket:
        autenticar(websocket, token)
        esperar(websocket, "sala.estado")
        redis.publish(claves.canal_eventos(ID_SALA), json.dumps({"tipo": "cola.actualizada", "datos": {"cola": []}}))
        assert esperar(websocket, "cola.actualizada") == {"cola": []}


def test_mensaje_desconocido_devuelve_error(cliente, redis):
    token = registrar_participante(redis, "p1", "Odeth")

    with cliente.websocket_connect(RUTA) as websocket:
        autenticar(websocket, token)
        esperar(websocket, "sala.estado")
        websocket.send_json({"tipo": "bailar", "datos": {}})
        assert esperar(websocket, "error")["detalle"] == "Mensaje no reconocido"
