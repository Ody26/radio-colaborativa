import type { OnDestroy } from '@angular/core';
import { Injectable, inject, signal } from '@angular/core';
import { Subject } from 'rxjs';

import { ConfiguracionService } from '../configuracion/configuracion.service';

import type { EventoServidor, MotivoCierre } from './eventos';

export type EstadoConexion = 'desconectado' | 'conectando' | 'conectado' | 'reconectando';

const CIERRES_DEFINITIVOS = new Map<number, MotivoCierre>([
  [4401, 'sesion'],
  [4404, 'sala'],
  [4409, 'llena'],
]);
const ESPERA_INICIAL_MS = 1000;
const ESPERA_MAXIMA_MS = 15000;
const INTERVALO_LATIDO_MS = 15_000;
const SILENCIO_MAXIMO_MS = 35_000;

@Injectable()
export class TiempoRealService implements OnDestroy {
  private readonly configuracion = inject(ConfiguracionService);
  private readonly eventosRecibidos = new Subject<EventoServidor>();
  private readonly cierresDefinitivos = new Subject<MotivoCierre>();

  private socket?: WebSocket;
  private codigo = '';
  private token = '';
  private intentos = 0;
  private temporizador?: ReturnType<typeof setTimeout>;
  private latido?: ReturnType<typeof setInterval>;
  private ultimoMensaje = 0;
  private cerradoAProposito = false;

  readonly estado = signal<EstadoConexion>('desconectado');
  readonly eventos$ = this.eventosRecibidos.asObservable();
  readonly cierres$ = this.cierresDefinitivos.asObservable();

  conectar(codigo: string, token: string): void {
    this.codigo = codigo;
    this.token = token;
    this.cerradoAProposito = false;
    this.intentos = 0;
    window.addEventListener('online', this.alRecuperarRed);
    document.addEventListener('visibilitychange', this.alVolverALaPestana);
    this.latido = setInterval(() => this.vigilarLatido(), INTERVALO_LATIDO_MS);
    this.abrir();
  }

  actualizarToken(token: string): void {
    this.token = token;
  }

  enviar(tipo: string, datos: Record<string, unknown>): boolean {
    if (this.socket?.readyState !== WebSocket.OPEN || this.estado() !== 'conectado') {
      return false;
    }
    this.socket.send(JSON.stringify({ tipo, datos }));
    return true;
  }

  desconectar(): void {
    this.cerradoAProposito = true;
    clearTimeout(this.temporizador);
    window.removeEventListener('online', this.alRecuperarRed);
    document.removeEventListener('visibilitychange', this.alVolverALaPestana);
    clearInterval(this.latido);
    this.socket?.close(1000);
    this.socket = undefined;
    this.estado.set('desconectado');
  }

  ngOnDestroy(): void {
    this.desconectar();
    this.eventosRecibidos.complete();
    this.cierresDefinitivos.complete();
  }

  private abrir(): void {
    const url = `${this.configuracion.servicios.urlRealtimeSync}/ws/salas/${encodeURIComponent(this.codigo)}`;
    const socket = new WebSocket(url);
    this.socket = socket;
    this.ultimoMensaje = Date.now();
    this.estado.set(this.intentos === 0 ? 'conectando' : 'reconectando');

    socket.onopen = () => socket.send(JSON.stringify({ tipo: 'autenticar', datos: { token: this.token } }));
    socket.onmessage = (mensaje: MessageEvent<string>) => this.recibir(mensaje.data);
    socket.onclose = (cierre: CloseEvent) => {
      if (socket !== this.socket || this.cerradoAProposito) {
        return;
      }
      const motivo = CIERRES_DEFINITIVOS.get(cierre.code);
      if (motivo) {
        this.estado.set('desconectado');
        this.cierresDefinitivos.next(motivo);
        return;
      }
      this.programarReconexion();
    };
  }

  private recibir(texto: string): void {
    this.ultimoMensaje = Date.now();
    let evento: EventoServidor;
    try {
      evento = JSON.parse(texto) as EventoServidor;
    } catch {
      return;
    }
    if (evento.tipo === 'sala.estado') {
      this.intentos = 0;
      this.estado.set('conectado');
    }
    this.eventosRecibidos.next(evento);
  }

  private programarReconexion(): void {
    this.estado.set('reconectando');
    const espera = Math.min(ESPERA_INICIAL_MS * 2 ** this.intentos, ESPERA_MAXIMA_MS);
    this.intentos++;
    this.temporizador = setTimeout(() => this.abrir(), espera);
  }

  // Un WebSocket puede quedar abierto sin red real (celular dormido, cambio de Wi-Fi) y el navegador
  // no lo nota por minutos; si el servidor no responde a los pings, se fuerza el cierre y la reconexión.
  private vigilarLatido(): void {
    if (this.estado() !== 'conectado') {
      return;
    }
    if (Date.now() - this.ultimoMensaje > SILENCIO_MAXIMO_MS) {
      this.reconectarAhora();
      return;
    }
    this.enviar('tiempo.ping', { cliente_ms: Date.now() });
  }

  private reconectarAhora(): void {
    clearTimeout(this.temporizador);
    const anterior = this.socket;
    this.socket = undefined;
    anterior?.close();
    this.intentos = 1;
    this.abrir();
  }

  private readonly alRecuperarRed = (): void => {
    if (this.estado() === 'reconectando') {
      this.reconectarAhora();
    }
  };

  private readonly alVolverALaPestana = (): void => {
    if (document.visibilityState !== 'visible') {
      return;
    }
    if (this.estado() === 'reconectando' || Date.now() - this.ultimoMensaje > SILENCIO_MAXIMO_MS) {
      this.reconectarAhora();
    }
  };
}
