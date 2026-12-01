def sala(id_sala: str) -> str:
    return f"sala:{id_sala}"

def codigo_sala(codigo: str) -> str:
    return f"sala:codigo:{codigo}"

def participantes(id_sala: str) -> str:
    return f"sala:{id_sala}:participantes"

def apodos(id_sala: str) -> str:
    return f"sala:{id_sala}:apodos"

def conexiones(id_sala: str) -> str:
    return f"sala:{id_sala}:conexiones"

def canal_eventos(id_sala: str) -> str:
    return f"sala:{id_sala}:eventos"

def cola(id_sala: str) -> str:
    return f"sala:{id_sala}:cola"


def elementos(id_sala: str) -> str:
    return f"sala:{id_sala}:elementos"


def origen_elementos(id_sala: str) -> str:
    return f"sala:{id_sala}:origen_elementos"


def conteos_votos(id_sala: str) -> str:
    return f"sala:{id_sala}:conteos_votos"


def votos(id_sala: str) -> str:
    return f"sala:{id_sala}:votos"


def pistas_en_cola(id_sala: str) -> str:
    return f"sala:{id_sala}:pistas_en_cola"


def pendientes_por_participante(id_sala: str) -> str:
    return f"sala:{id_sala}:pendientes"


def secuencia(id_sala: str) -> str:
    return f"sala:{id_sala}:secuencia"


def elemento_sonando(id_sala: str) -> str:
    return f"sala:{id_sala}:sonando"


def chat(id_sala: str) -> str:
    return f"sala:{id_sala}:chat"


def reproduccion(id_sala: str) -> str:
    return f"sala:{id_sala}:reproduccion"


def reportes_fallo(id_sala: str) -> str:
    return f"sala:{id_sala}:reportes_fallo"


def bloqueo_avance(id_sala: str) -> str:
    return f"sala:{id_sala}:bloqueo_avance"


def latidos(id_sala: str) -> str:
    return f"sala:{id_sala}:latidos"


def claves_de_sala(id_sala: str, codigo: str) -> list[str]:
    return [
        sala(id_sala),
        codigo_sala(codigo),
        participantes(id_sala),
        apodos(id_sala),
        cola(id_sala),
        elementos(id_sala),
        origen_elementos(id_sala),
        conteos_votos(id_sala),
        votos(id_sala),
        pistas_en_cola(id_sala),
        pendientes_por_participante(id_sala),
        secuencia(id_sala),
        elemento_sonando(id_sala),
        chat(id_sala),
        conexiones(id_sala),
        reproduccion(id_sala),
        reportes_fallo(id_sala),
        latidos(id_sala),
    ]
