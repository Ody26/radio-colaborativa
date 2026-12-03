import { DestroyRef, Injectable, effect, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

import { TiempoRealService } from './tiempo-real.service';

interface Muestra {
  ida_y_vuelta_ms: number;
  desfase_ms: number;
}

const MEDICIONES_AL_CONECTAR = 5;
const SEPARACION_MEDICIONES_MS = 300;
const INTERVALO_REMEDICION_MS = 30_000;
const MUESTRAS_GUARDADAS = 8;
const MEDICIONES_AL_VOLVER = 3;

@Injectable()
export class RelojServidorService {
  private readonly tiempoReal = inject(TiempoRealService);
  private muestras: Muestra[] = [];
  private readonly temporizadores = new Set<ReturnType<typeof setTimeout>>();

  readonly desfase = signal(0);

  constructor() {
    this.tiempoReal.eventos$.pipe(takeUntilDestroyed()).subscribe((evento) => {
      if (evento.tipo === 'tiempo.pong') {
        this.registrar(evento.datos.cliente_ms, evento.datos.servidor_ms);
      }
    });
    effect(() => {
      if (this.tiempoReal.estado() === 'conectado') {
        this.medir(MEDICIONES_AL_CONECTAR);
      }
    });
    const remedicion = setInterval(() => this.medir(1), INTERVALO_REMEDICION_MS);
    const alVolver = () => {
      if (document.visibilityState === 'visible') {
        this.muestras = [];
        this.medir(MEDICIONES_AL_VOLVER);
      }
    };
    document.addEventListener('visibilitychange', alVolver);
    inject(DestroyRef).onDestroy(() => {
      document.removeEventListener('visibilitychange', alVolver);
      clearInterval(remedicion);
      this.temporizadores.forEach(clearTimeout);
    });
  }

  ahora(): number {
    return Date.now() + this.desfase();
  }

  private medir(veces: number): void {
    for (let medicion = 0; medicion < veces; medicion++) {
      const temporizador = setTimeout(() => {
        this.temporizadores.delete(temporizador);
        this.tiempoReal.enviar('tiempo.ping', { cliente_ms: Date.now() });
      }, medicion * SEPARACION_MEDICIONES_MS);
      this.temporizadores.add(temporizador);
    }
  }

  // Estimación tipo NTP: se asume que la respuesta tardó la mitad del viaje de ida y vuelta,
  // y se usa la muestra con menor latencia porque es la menos afectada por la red.
  private registrar(clienteMs: number, servidorMs: number): void {
    const recibido = Date.now();
    const idaYVuelta = recibido - clienteMs;
    this.muestras = [
      ...this.muestras,
      { ida_y_vuelta_ms: idaYVuelta, desfase_ms: servidorMs + idaYVuelta / 2 - recibido },
    ].slice(-MUESTRAS_GUARDADAS);
    const mejor = this.muestras.reduce((a, b) => (b.ida_y_vuelta_ms < a.ida_y_vuelta_ms ? b : a));
    this.desfase.set(mejor.desfase_ms);
  }
}
