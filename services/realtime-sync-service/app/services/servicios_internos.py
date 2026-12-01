import logging
from typing import Any

import httpx

from app.configuracion import obtener_configuracion_servicios

logger = logging.getLogger(__name__)


class ErrorServicioInterno(Exception):
    pass


class ServiciosInternos:
    def __init__(self, cliente: httpx.AsyncClient) -> None:
        self._cliente = cliente
        self._configuracion = obtener_configuracion_servicios()

    async def siguiente_elemento(self, id_sala: str) -> dict[str, Any] | None:
        url = f"{self._configuracion.url_room_queue}/internal/salas/{id_sala}/siguiente"
        try:
            respuesta = await self._cliente.post(url, headers=self._encabezados())
            respuesta.raise_for_status()
        except httpx.HTTPError as error:
            raise ErrorServicioInterno(f"room-queue-service no respondió: {type(error).__name__}") from error
        return respuesta.json()["elemento"]

    async def refrescar_pista(self, pista: dict[str, Any]) -> dict[str, Any]:
        url = f"{self._configuracion.url_music_catalog}/internal/pistas/{pista['proveedor']}/{pista['id_pista']}"
        try:
            respuesta = await self._cliente.get(url, headers=self._encabezados())
            respuesta.raise_for_status()
            return respuesta.json()
        except httpx.HTTPError as error:
            logger.warning("No se pudo refrescar la pista %s: %s", pista["id_pista"], type(error).__name__)
            return pista

    def _encabezados(self) -> dict[str, str]:
        return {"X-Clave-Interna": self._configuracion.clave_interna}
