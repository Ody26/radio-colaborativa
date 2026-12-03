import os
os.environ["JWT_SECRET_KEY"] = "clave-de-pruebas-con-longitud-suficiente-para-hs256"
os.environ["CLAVE_SERVICIOS_INTERNOS"] = "clave-interna-de-pruebas"
import pytest
from fakeredis import FakeAsyncRedis
from httpx import ASGITransport, AsyncClient
from radio_comun.errores import RecursoNoEncontrado
from radio_comun.modelos import Pista

from app.dependencias import obtener_cliente_catalogo, obtener_redis
from app.main import app

@pytest.fixture
async def redis():
    cliente = FakeAsyncRedis(decode_responses=True)
    yield cliente
    await cliente.aclose()

class CatalogoSimulado:
    async def obtener_pista(self, proveedor: str, id_pista: str) -> Pista:
        if id_pista == "404":
            raise RecursoNoEncontrado("La canción no existe o no se puede reproducir")
        return Pista(
            id_pista=id_pista,
            proveedor=proveedor,
            titulo=f"Canción {id_pista}",
            artista="Brisa Sur",
            album="Marea",
            portada_url="https://e-cdns-images.dzcdn.net/images/cover/1/250x250.jpg",
            duracion=30,
            audio_url=f"https://cdns-preview.dzcdn.net/stream/{id_pista}.mp3",
        )


@pytest.fixture
async def cliente(redis):
    app.dependency_overrides[obtener_redis] = lambda: redis
    app.dependency_overrides[obtener_cliente_catalogo] = CatalogoSimulado
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://pruebas") as cliente:
        yield cliente
    app.dependency_overrides.clear()

@pytest.fixture
async def sala(cliente):
    respuesta = await cliente.post("/api/salas", json={"nombre": "Viernes de rock"})
    return respuesta.json()

def autorizacion(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}