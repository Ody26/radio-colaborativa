from typing import Annotated

from fastapi import APIRouter, Path, status

from app.dependencias import (
    ClienteCatalogoDep,
    ParticipanteAutenticado,
    ParticipanteQueAgrega,
    ParticipanteQueVota,
    RedisDep,
    SalaSolicitada,
)
from app.schemas.cola import AgregarCancion, ElementoCola, Voto
from app.services import cola

router = APIRouter(prefix="/api/salas/{codigo}/cola", tags=["Cola"])
IdElemento = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$")]


@router.get("", response_model=list[ElementoCola])
async def listar_cola(sala: SalaSolicitada, claims: ParticipanteAutenticado, redis: RedisDep) -> list[ElementoCola]:
    return await cola.listar_cola(redis, sala.id_sala, claims.id_participante)


@router.post("", response_model=ElementoCola, status_code=status.HTTP_201_CREATED)
async def agregar_cancion(
    sala: SalaSolicitada,
    claims: ParticipanteQueAgrega,
    redis: RedisDep,
    catalogo: ClienteCatalogoDep,
    datos: AgregarCancion,
) -> ElementoCola:
    pista = await catalogo.obtener_pista(datos.proveedor, datos.id_pista)
    return await cola.agregar_cancion(redis, sala, claims.id_participante, pista)


@router.put("/{id_elemento}/voto", response_model=ElementoCola)
async def votar(
    sala: SalaSolicitada,
    claims: ParticipanteQueVota,
    redis: RedisDep,
    id_elemento: IdElemento,
    datos: Voto,
) -> ElementoCola:
    return await cola.votar(redis, sala, claims.id_participante, id_elemento, datos.valor)


@router.delete("/{id_elemento}/voto", response_model=ElementoCola)
async def retirar_voto(
    sala: SalaSolicitada,
    claims: ParticipanteQueVota,
    redis: RedisDep,
    id_elemento: IdElemento,
) -> ElementoCola:
    return await cola.votar(redis, sala, claims.id_participante, id_elemento, 0)
