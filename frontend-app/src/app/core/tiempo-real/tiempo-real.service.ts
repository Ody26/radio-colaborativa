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

  private readonly alRecuperarRed = (): void => {
    if (this.estado() === 'reconectando') {
      clearTimeout(this.temporizador);
      this.intentos = 0;
      this.abrir();
    }
  };
}
