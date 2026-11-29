from radio_comun.limite_frecuencia import LimiteFrecuencia

CAPACIDAD_MAXIMA_SALA = 50
MAXIMO_MENSAJES_GUARDADOS = 100
LONGITUD_MAXIMA_MENSAJE = 280
SEGUNDOS_PARA_AUTENTICAR = 5
SEGUNDOS_ENTRE_REINTENTOS_PUBSUB = 2

EFECTOS_DISPONIBLES = frozenset({"aplausos", "risas", "bocina", "redoble", "campana", "abucheo"})

LIMITE_CHAT = LimiteFrecuencia(accion="chat", maximo=5, ventana_segundos=10)
LIMITE_EFECTOS = LimiteFrecuencia(accion="efecto", maximo=1, ventana_segundos=3)

CIERRE_NO_AUTORIZADO = 4401
CIERRE_SALA_INEXISTENTE = 4404
CIERRE_SALA_LLENA = 4409
