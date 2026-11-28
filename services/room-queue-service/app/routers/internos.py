from typing import Annotated

from fastapi import APIRouter, Depends, Path
from radio_comun.seguridad import verificar_clave_interna

from app.dependencias import RedisDep
from app.schemas.cola import SiguienteElemento
from app.services import cola, salas

router = APIRouter(prefix="/internal", dependencies=[Depends(verificar_clave_interna)], include_in_schema=False)


@router.post("/salas/{id_sala}/siguiente", response_model=SiguienteElemento)
async def avanzar_cola(redis: RedisDep, id_sala: Annotated[str, Path(pattern=r"^[0-9a-f]{32}$")]) -> SiguienteElemento:
    sala = await salas.obtener_sala_por_id(redis, id_sala)
    return SiguienteElemento(elemento=await cola.avanzar(redis, sala))
