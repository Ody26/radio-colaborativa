import { DestroyRef, Injectable, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Router } from '@angular/router';

import { AvisosService } from '../../core/avisos/avisos.service';
import type { Participante } from '../../core/modelos/sala';
import { SesionService } from '../../core/sesion/sesion.service';
import type { IdEfecto } from '../../core/sonidos/efectos-sonido.service';
import { EFECTOS, EfectosSonidoService } from '../../core/sonidos/efectos-sonido.service';
import type { EventoServidor, MensajeChat, MotivoCierre } from '../../core/tiempo-real/eventos';
import { TiempoRealService } from '../../core/tiempo-real/tiempo-real.service';

import { ColaService } from './cola.service';
import { ReproductorService } from './reproductor.service';

const MAXIMO_MENSAJES = 100;
const DURACION_AVISO_EFECTO_MS = 2500;

export interface EfectoReciente {
  etiqueta: string;
  apodo: string;
}

@Injectable()
export class SalaEnVivoService {
  private readonly tiempoReal = inject(TiempoRealService);
  private readonly cola = inject(ColaService);
  private readonly reproductor = inject(ReproductorService);
  private readonly sonidos = inject(EfectosSonidoService);
  private readonly sesion = inject(SesionService);
  private readonly avisos = inject(AvisosService);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  private estadosRecibidos = 0;
  private temporizadorEfecto?: ReturnType<typeof setTimeout>;

  readonly conexion = this.tiempoReal.estado;
  readonly participantes = signal<Participante[]>([]);
  readonly mensajes = signal<MensajeChat[]>([]);
  readonly efectoReciente = signal<EfectoReciente | null>(null);

  iniciar(): void {
    const sesion = this.sesion.sesion();
    if (!sesion) {
      return;
    }
    this.tiempoReal.eventos$.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((evento) => this.atender(evento));
    this.tiempoReal.cierres$.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((motivo) => this.cerrar(motivo));
    this.destroyRef.onDestroy(() => clearTimeout(this.temporizadorEfecto));
    this.tiempoReal.conectar(sesion.sala.codigo, sesion.token);
  }

  actualizarToken(token: string): void {
    this.tiempoReal.actualizarToken(token);
  }

  enviarMensaje(texto: string): boolean {
    return this.enviarOAvisar('chat.enviar', { texto });
  }

  lanzarEfecto(id: IdEfecto): void {
    this.sonidos.desbloquear();
    this.enviarOAvisar('efecto.enviar', { id_efecto: id });
  }

  private enviarOAvisar(tipo: string, datos: Record<string, unknown>): boolean {
    const enviado = this.tiempoReal.enviar(tipo, datos);
    if (!enviado) {
      void this.avisos.advertir('Sin conexión con la sala. Estamos reconectando…');
    }
    return enviado;
  }

  private atender(evento: EventoServidor): void {
    switch (evento.tipo) {
      case 'sala.estado':
        this.participantes.set(evento.datos.participantes);
        this.mensajes.set(evento.datos.mensajes);
        this.reproductor.aplicar(evento.datos.reproduccion);
        if (this.estadosRecibidos++ > 0) {
          this.recargarCola();
        }
        break;
      case 'participante.unido':
        this.participantes.update((actuales) =>
          actuales.some((p) => p.id_participante === evento.datos.id_participante)
            ? actuales
            : [...actuales, evento.datos],
        );
        break;
      case 'participante.salio':
        this.participantes.update((actuales) =>
          actuales.filter((p) => p.id_participante !== evento.datos.id_participante),
        );
        break;
      case 'participante.actualizado':
        this.participantes.update((actuales) =>
          actuales.map((p) => (p.id_participante === evento.datos.id_participante ? evento.datos : p)),
        );
        break;
      case 'cola.actualizada':
        this.cola.aplicarCola(evento.datos.cola);
        break;
      case 'chat.mensaje':
        this.mensajes.update((actuales) => [...actuales, evento.datos].slice(-MAXIMO_MENSAJES));
        break;
      case 'efecto.reproducir':
        this.mostrarEfecto(evento.datos.id_efecto, evento.datos.participante.apodo);
        break;
      case 'reproduccion.estado':
        this.reproductor.aplicar(evento.datos);
        break;
      case 'reproduccion.omitida':
        void this.avisos.informar(evento.datos.motivo);
        break;
      case 'error':
        void this.avisos.advertir(evento.datos.detalle);
        break;
    }
  }

  private mostrarEfecto(id: IdEfecto, apodo: string): void {
    void this.sonidos.reproducir(id);
    const efecto = EFECTOS.find((candidato) => candidato.id === id);
    if (!efecto) {
      return;
    }
    clearTimeout(this.temporizadorEfecto);
    this.efectoReciente.set({ etiqueta: efecto.etiqueta, apodo });
    this.temporizadorEfecto = setTimeout(() => this.efectoReciente.set(null), DURACION_AVISO_EFECTO_MS);
  }

  private recargarCola(): void {
    const sala = this.sesion.sala();
    if (sala) {
      this.cola.cargar(sala.codigo).subscribe({ error: () => undefined });
    }
  }

  private cerrar(motivo: MotivoCierre): void {
    const codigo = this.sesion.sala()?.codigo ?? '';
    switch (motivo) {
      case 'sesion':
        this.sesion.cerrar();
        void this.avisos.advertir('Tu sesión venció. Vuelve a unirte a la sala.');
        void this.router.navigate(['/unirse', codigo], { replaceUrl: true });
        break;
      case 'sala':
        this.sesion.cerrar();
        void this.avisos.advertir('Esta sala ya no existe.');
        void this.router.navigate(['/'], { replaceUrl: true });
        break;
      case 'llena':
        void this.avisos.advertir('La sala está llena. Intenta de nuevo más tarde.');
        void this.router.navigate(['/'], { replaceUrl: true });
        break;
    }
  }
}
