from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache

from decouple import config
from radio_comun.limite_frecuencia import LimiteFrecuencia

CAPACIDAD_MAXIMA_SALA = 50
MAXIMO_MENSAJES_GUARDADOS = 100
LONGITUD_MAXIMA_MENSAJE = 280
SEGUNDOS_PARA_AUTENTICAR = 5
SEGUNDOS_ENTRE_REINTENTOS_PUBSUB = 2

EFECTOS_DISPONIBLES = frozenset({"aplausos", "risas", "bocina", "redoble", "campana", "abucheo", "grillos"})

LIMITE_CHAT = LimiteFrecuencia(accion="chat", maximo=5, ventana_segundos=10)
LIMITE_EFECTOS = LimiteFrecuencia(accion="efecto", maximo=1, ventana_segundos=3)

CIERRE_NO_AUTORIZADO = 4401
CIERRE_SALA_INEXISTENTE = 4404
CIERRE_SALA_LLENA = 4409

INTERVALO_VIGILANCIA_SEGUNDOS = 1.0
INTERVALO_VIGENCIA_SEGUNDOS = 30.0
LATIDO_PERDIDO_MS = 90_000
MARGEN_INICIO_MS = 1500
DURACION_BLOQUEO_AVANCE_MS = 5000


@dataclass(frozen=True)
class ConfiguracionServicios:
    url_room_queue: str
    url_music_catalog: str
    clave_interna: str


@lru_cache
def obtener_configuracion_servicios() -> ConfiguracionServicios:
    clave = config("CLAVE_SERVICIOS_INTERNOS", default="")
    if not clave:
        raise ValueError("Configure CLAVE_SERVICIOS_INTERNOS en .env")
    return ConfiguracionServicios(
        url_room_queue=config("URL_ROOM_QUEUE_SERVICE", default="http://localhost:8002").rstrip("/"),
        url_music_catalog=config("URL_MUSIC_CATALOG_SERVICE", default="http://localhost:8001").rstrip("/"),
        clave_interna=clave,
    )


@lru_cache
def obtener_ttl_inactividad() -> timedelta:
    horas = config("TTL_SALA_INACTIVA_HORAS", default=2, cast=int)
    if horas <= 0:
        raise ValueError("TTL_SALA_INACTIVA_HORAS debe ser positivo")
    return timedelta(hours=horas)
