import os

os.environ["JWT_SECRET_KEY"] = "clave-de-pruebas-con-longitud-suficiente-para-hs256"
os.environ["CLAVE_SERVICIOS_INTERNOS"] = "clave-interna-de-pruebas"

import json
import time
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

import pytest
from fakeredis import FakeAsyncRedis, FakeRedis, FakeServer
from fastapi.testclient import TestClient
from radio_comun import claves
from radio_comun.seguridad import crear_token

import app.main as modulo_principal

CODIGO = "K7M4QX"
ID_SALA = "a" * 32


@pytest.fixture
def servidor() -> FakeServer:
    return FakeServer()


@pytest.fixture
def redis(servidor) -> FakeRedis:
    return FakeRedis(server=servidor, decode_responses=True)


@pytest.fixture
def cliente(servidor, redis, monkeypatch):
    monkeypatch.setattr(
        modulo_principal, "crear_cliente_redis", lambda _url: FakeAsyncRedis(server=servidor, decode_responses=True)
    )
    redis.hset(claves.sala(ID_SALA), mapping={"id_sala": ID_SALA, "codigo": CODIGO, "nombre": "Previa del viernes"})
    redis.expire(claves.sala(ID_SALA), 3600)
    redis.set(claves.codigo_sala(CODIGO), ID_SALA)
    with TestClient(modulo_principal.app) as cliente:
        limite = time.monotonic() + 3
        while redis.execute_command("PUBSUB", "NUMPAT") < 1 and time.monotonic() < limite:
            time.sleep(0.02)
        yield cliente


def registrar_participante(redis: FakeRedis, id_participante: str, apodo: str, id_sala: str = ID_SALA) -> str:
    participante = {
        "id_participante": id_participante,
        "apodo": apodo,
        "unido_en": datetime.now(timezone.utc).isoformat(),
    }
    redis.hset(claves.participantes(id_sala), id_participante, json.dumps(participante))
    return crear_token(id_sala, id_participante, apodo).token


def autenticar(websocket, token: str) -> None:
    websocket.send_json({"tipo": "autenticar", "datos": {"token": token}})


def esperar(
    websocket,
    tipo: str,
    condicion: Callable[[dict[str, Any]], bool] = lambda _datos: True,
    intentos: int = 10,
) -> dict[str, Any]:
    for _ in range(intentos):
        mensaje = websocket.receive_json()
        if mensaje["tipo"] == tipo and condicion(mensaje["datos"]):
            return mensaje["datos"]
    raise AssertionError(f"No llegó un mensaje de tipo {tipo}")
