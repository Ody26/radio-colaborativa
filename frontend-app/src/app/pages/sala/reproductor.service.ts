import { DestroyRef, Injectable, computed, inject, signal } from '@angular/core';

import { EfectosSonidoService } from '../../core/sonidos/efectos-sonido.service';
import type { EstadoReproduccion } from '../../core/tiempo-real/eventos';
import { SIN_REPRODUCCION } from '../../core/tiempo-real/eventos';
import { RelojServidorService } from '../../core/tiempo-real/reloj-servidor.service';
import { TiempoRealService } from '../../core/tiempo-real/tiempo-real.service';
import { limitar } from '../../core/utilidades/tiempo';

const INTERVALO_SINCRONIZACION_MS = 500;
const TOLERANCIA_SEGUNDOS = 0.08;
const DESFASE_PARA_SALTAR_SEGUNDOS = 0.5;
const AJUSTE_MAXIMO_VELOCIDAD = 0.08;

@Injectable()
export class ReproductorService {
  private readonly reloj = inject(RelojServidorService);
  private readonly tiempoReal = inject(TiempoRealService);
  private readonly sonidos = inject(EfectosSonidoService);
  private readonly audio = new Audio();

  private intervalo?: ReturnType<typeof setInterval>;
  private inicioProgramado?: ReturnType<typeof setTimeout>;
  private falloReportado?: string;

  readonly estado = signal<EstadoReproduccion>(SIN_REPRODUCCION);
  readonly posicion = signal(0);
  readonly bloqueado = signal(false);
  readonly cargando = signal(false);
  readonly silenciado = signal(false);

  readonly elemento = computed(() => this.estado().elemento);
  readonly porcentaje = computed(() => {
    const duracion = this.estado().duracion;
    return duracion ? limitar((this.posicion() / duracion) * 100, 0, 100) : 0;
  });
  readonly porEmpezar = computed(() => {
    const iniciado = this.estado().iniciado_en_ms;
    return iniciado !== null && this.posicion() === 0 && this.reloj.ahora() < iniciado;
  });

  constructor() {
    this.audio.preload = 'auto';
    this.audio.addEventListener('playing', () => this.cargando.set(false));
    this.audio.addEventListener('waiting', () => this.cargando.set(true));
    this.audio.addEventListener('error', () => this.reportarFallo());
    inject(DestroyRef).onDestroy(() => this.detener());
  }

  aplicar(estado: EstadoReproduccion): void {
    const anterior = this.estado();
    this.estado.set(estado);
    if (estado.estado !== 'reproduciendo' || !estado.elemento) {
      this.detener();
      return;
    }
    const mismaCancion =
      anterior.elemento?.id_elemento === estado.elemento.id_elemento &&
      anterior.iniciado_en_ms === estado.iniciado_en_ms;
    if (!mismaCancion) {
      this.iniciar(estado.elemento.pista.audio_url);
    }
  }

  desbloquear(): void {
    this.sonidos.desbloquear();
    this.bloqueado.set(false);
    this.sincronizar(true);
  }

  alternarSilencio(): void {
    this.silenciado.update((silenciado) => !silenciado);
    this.audio.muted = this.silenciado();
  }

  private iniciar(url: string): void {
    this.detenerAudio();
    this.falloReportado = undefined;
    this.cargando.set(true);
    this.audio.src = url;
    this.audio.load();
    this.intervalo = setInterval(() => this.sincronizar(false), INTERVALO_SINCRONIZACION_MS);
    this.sincronizar(false);
  }

  private sincronizar(porGesto: boolean): void {
    const { estado, iniciado_en_ms: iniciado, duracion } = this.estado();
    if (estado !== 'reproduciendo' || iniciado === null || duracion === null) {
      return;
    }
    const esperado = (this.reloj.ahora() - iniciado) / 1000;
    this.posicion.set(limitar(esperado, 0, duracion));

    if (esperado >= duracion) {
      this.audio.pause();
      return;
    }
    if (esperado < 0) {
      this.programarInicio(-esperado * 1000);
      return;
    }
    if (this.audio.paused) {
      if (this.bloqueado() && !porGesto) {
        return;
      }
      this.audio.currentTime = esperado;
      this.audio.play().then(
        () => this.bloqueado.set(false),
        (error: unknown) => this.alFallarReproduccion(error),
      );
      return;
    }
    this.corregirDesfase(this.audio.currentTime - esperado, esperado);
  }

  private corregirDesfase(desfase: number, esperado: number): void {
    if (Math.abs(desfase) > DESFASE_PARA_SALTAR_SEGUNDOS) {
      this.audio.currentTime = esperado;
      this.audio.playbackRate = 1;
    } else if (Math.abs(desfase) > TOLERANCIA_SEGUNDOS) {
      this.audio.playbackRate = limitar(1 - desfase, 1 - AJUSTE_MAXIMO_VELOCIDAD, 1 + AJUSTE_MAXIMO_VELOCIDAD);
    } else {
      this.audio.playbackRate = 1;
    }
  }

  private programarInicio(esperaMs: number): void {
    if (this.inicioProgramado) {
      return;
    }
    this.inicioProgramado = setTimeout(() => {
      this.inicioProgramado = undefined;
      this.sincronizar(false);
    }, esperaMs);
  }

  private alFallarReproduccion(error: unknown): void {
    if (error instanceof DOMException && error.name === 'NotAllowedError') {
      this.bloqueado.set(true);
      this.cargando.set(false);
    } else if (!(error instanceof DOMException && error.name === 'AbortError')) {
      this.reportarFallo();
    }
  }

  private reportarFallo(): void {
    const elemento = this.estado().elemento;
    if (!elemento || !this.audio.getAttribute('src') || this.falloReportado === elemento.id_elemento) {
      return;
    }
    this.falloReportado = elemento.id_elemento;
    this.tiempoReal.enviar('reproduccion.fallo', { id_elemento: elemento.id_elemento });
  }

  private detener(): void {
    this.detenerAudio();
    this.posicion.set(0);
    this.bloqueado.set(false);
  }

  private detenerAudio(): void {
    clearInterval(this.intervalo);
    clearTimeout(this.inicioProgramado);
    this.inicioProgramado = undefined;
    this.audio.pause();
    this.audio.removeAttribute('src');
    this.audio.load();
    this.audio.playbackRate = 1;
    this.cargando.set(false);
  }
}
