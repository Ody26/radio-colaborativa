from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache
from decouple import config
from radio_comun.limite_frecuencia import LimiteFrecuencia

CAPACIDAD_MAXIMA_SALA = 50
MAXIMO_CANCIONES_EN_COLA = 50
MAXIMO_PENDIENTES_POR_PARTICIPANTE = 5
LIMITE_VOTOS = LimiteFrecuencia(accion="voto", maximo=10, ventana_segundos=10)
LIMITE_ALTAS = LimiteFrecuencia(accion="alta", maximo=5, ventana_segundos=60)
@dataclass(frozen=True)
class ConfiguracionSalas:
    ttl_inactividad: timedelta
    duracion_maxima: timedelta

@lru_cache
def obtener_configuracion_salas() -> ConfiguracionSalas:
    horas_inactividad = config("TTL_SALA_INACTIVA_HORAS", default=2, cast=int)
    horas_maximas = config("TTL_SALA_MAXIMA_HORAS", default=24, cast=int)
    if not 0 < horas_inactividad <= horas_maximas:
        raise ValueError("TTL_SALA_INACTIVA_HORAS debe ser positivo y no mayor que TTL_SALA_MAXIMA_HORAS")
    return ConfiguracionSalas(timedelta(hours=horas_inactividad), timedelta(hours=horas_maximas))


@dataclass(frozen=True)
class ConfiguracionCatalogo:
    url: str
    clave_interna: str


@lru_cache
def obtener_configuracion_catalogo() -> ConfiguracionCatalogo:
    url = config("URL_MUSIC_CATALOG_SERVICE", default="http://localhost:8001").rstrip("/")
    clave = config("CLAVE_SERVICIOS_INTERNOS", default="")
    if not clave:
        raise ValueError("Configure CLAVE_SERVICIOS_INTERNOS en .env")
    return ConfiguracionCatalogo(url, clave)
