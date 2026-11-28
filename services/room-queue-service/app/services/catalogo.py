import logging

import httpx
from radio_comun.errores import RecursoNoEncontrado, ServicioNoDisponible
from radio_comun.modelos import Pista, Proveedor

from app.configuracion import obtener_configuracion_catalogo

logger = logging.getLogger(__name__)


class ClienteCatalogo:
    def __init__(self, cliente: httpx.AsyncClient) -> None:
        self._cliente = cliente
        self._configuracion = obtener_configuracion_catalogo()

    async def obtener_pista(self, proveedor: Proveedor, id_pista: str) -> Pista:
        url = f"{self._configuracion.url}/internal/pistas/{proveedor}/{id_pista}"
        try:
            respuesta = await self._cliente.get(url, headers={"X-Clave-Interna": self._configuracion.clave_interna})
        except httpx.HTTPError as error:
            logger.warning("music-catalog-service no disponible: %s", type(error).__name__)
            raise ServicioNoDisponible("No pudimos consultar el catálogo. Intenta de nuevo en unos segundos.") from error

        if respuesta.status_code == httpx.codes.NOT_FOUND:
            raise RecursoNoEncontrado("La canción no existe o no se puede reproducir")
        if respuesta.is_error:
            logger.warning("music-catalog-service respondió %s", respuesta.status_code)
            raise ServicioNoDisponible("No pudimos consultar el catálogo. Intenta de nuevo en unos segundos.")
        return Pista.model_validate_json(respuesta.content)
