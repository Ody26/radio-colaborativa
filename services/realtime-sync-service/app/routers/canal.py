from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.services import canal

router = APIRouter()


@router.websocket("/ws/salas/{codigo}")
async def canal_sala(websocket: WebSocket, codigo: str) -> None:
    await websocket.accept()
    redis = websocket.app.state.redis
    gestor = websocket.app.state.gestor
    reproductor = websocket.app.state.reproductor

    try:
        conexion = await canal.autenticar(websocket, redis, codigo.upper())
    except canal.CierreCanal as cierre:
        await websocket.close(code=cierre.codigo, reason=cierre.motivo)
        return

    gestor.agregar(conexion)
    try:
        await canal.registrar(redis, conexion)
        await conexion.enviar(await canal.estado_inicial(redis, conexion.id_sala))
        reproductor.programar_revision(conexion.id_sala)
        while True:
            await canal.atender(redis, reproductor, conexion, await websocket.receive_text())
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        gestor.quitar(conexion)
        await canal.desregistrar(redis, conexion)
