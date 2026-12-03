import logging
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from fastapi import WebSocket

logger = logging.getLogger(__name__)


@dataclass(eq=False)
class Conexion:
    websocket: WebSocket
    id_sala: str
    id_participante: str
    id_conexion: str = field(default_factory=lambda: uuid4().hex)

    async def enviar(self, mensaje: dict[str, Any]) -> None:
        await self.websocket.send_json(mensaje)


class GestorConexiones:
    def __init__(self) -> None:
        self._por_sala: dict[str, dict[str, Conexion]] = defaultdict(dict)

    def agregar(self, conexion: Conexion) -> None:
        self._por_sala[conexion.id_sala][conexion.id_conexion] = conexion

    def quitar(self, conexion: Conexion) -> None:
        conexiones = self._por_sala.get(conexion.id_sala)
        if conexiones is None:
            return
        conexiones.pop(conexion.id_conexion, None)
        if not conexiones:
            del self._por_sala[conexion.id_sala]

    def salas_activas(self) -> list[str]:
        return list(self._por_sala)

    def conexiones_de(self, id_sala: str) -> list[Conexion]:
        return list(self._por_sala.get(id_sala, {}).values())

    async def cerrar_sala(self, id_sala: str, codigo_cierre: int, motivo: str) -> None:
        for conexion in self.conexiones_de(id_sala):
            try:
                await conexion.websocket.close(code=codigo_cierre, reason=motivo)
            except Exception:  # noqa: BLE001 - el cliente pudo haberse ido antes del cierre
                logger.info("La conexión %s ya estaba cerrada", conexion.id_conexion)
            self.quitar(conexion)

    async def difundir(self, id_sala: str, mensaje: str) -> None:
        for conexion in list(self._por_sala.get(id_sala, {}).values()):
            try:
                await conexion.websocket.send_text(mensaje)
            except Exception:  # noqa: BLE001 - un cliente caído no debe frenar la difusión al resto
                logger.info("No se pudo enviar a la conexión %s", conexion.id_conexion)
