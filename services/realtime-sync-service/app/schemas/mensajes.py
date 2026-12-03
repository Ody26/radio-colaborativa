from datetime import datetime
from functools import partial
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel
from radio_comun.texto import validar_texto_plano

from app.configuracion import LONGITUD_MAXIMA_MENSAJE

TextoChat = Annotated[
    str,
    AfterValidator(
        partial(validar_texto_plano, campo="mensaje", minimo=1, maximo=LONGITUD_MAXIMA_MENSAJE, colapsar_espacios=False)
    ),
]


class Sobre(BaseModel):
    tipo: str
    datos: dict[str, Any] = {}


class Autenticar(BaseModel):
    token: str


class EnviarChat(BaseModel):
    texto: TextoChat


class EnviarEfecto(BaseModel):
    id_efecto: str


class Ping(BaseModel):
    cliente_ms: int


class ReporteFallo(BaseModel):
    id_elemento: str


class Participante(BaseModel):
    id_participante: str
    apodo: str
    unido_en: datetime


class MensajeChat(BaseModel):
    id_mensaje: str
    participante: Participante
    texto: str
    enviado_en: datetime


class SalaResumen(BaseModel):
    id_sala: str
    codigo: str
    nombre: str
    participantes_conectados: int


class EstadoReproduccion(BaseModel):
    estado: Literal["reproduciendo", "en_espera"] = "en_espera"
    elemento: dict[str, Any] | None = None
    iniciado_en_ms: int | None = None
    duracion: int | None = None


def sobre(tipo: str, datos: dict[str, Any]) -> dict[str, Any]:
    return {"tipo": tipo, "datos": datos}
