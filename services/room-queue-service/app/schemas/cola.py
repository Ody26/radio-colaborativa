from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field
from radio_comun.modelos import Pista, Proveedor

from app.schemas.participante import Participante

ValorVoto = Literal[-1, 0, 1]


class AgregarCancion(BaseModel):
    proveedor: Proveedor
    id_pista: Annotated[str, Field(pattern=r"^\d{1,20}$")]


class Voto(BaseModel):
    valor: Literal[-1, 1]


class ElementoCola(BaseModel):
    id_elemento: str
    pista: Pista
    agregado_por: Participante
    agregado_en: datetime
    votos_favor: int
    votos_contra: int
    puntaje: int
    mi_voto: ValorVoto = 0


class SiguienteElemento(BaseModel):
    elemento: ElementoCola | None


class RegistroElemento(BaseModel):
    id_elemento: str
    pista: Pista
    id_participante: str
    agregado_en: datetime
