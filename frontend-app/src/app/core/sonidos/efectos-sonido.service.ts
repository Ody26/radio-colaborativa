import { Injectable } from '@angular/core';

export type IdEfecto = 'aplausos' | 'risas' | 'bocina' | 'redoble' | 'campana' | 'abucheo' | 'grillos';

export interface Efecto {
  id: IdEfecto;
  etiqueta: string;
  icono: string;
}

export const EFECTOS: readonly Efecto[] = [
  { id: 'aplausos', etiqueta: 'Aplausos', icono: 'hand-left-outline' },
  { id: 'risas', etiqueta: 'Risas', icono: 'happy-outline' },
  { id: 'bocina', etiqueta: 'Bocina', icono: 'megaphone-outline' },
  { id: 'redoble', etiqueta: 'Redoble', icono: 'pulse-outline' },
  { id: 'campana', etiqueta: 'Campana', icono: 'notifications-outline' },
  { id: 'abucheo', etiqueta: 'Abucheo', icono: 'thumbs-down-outline' },
  { id: 'grillos', etiqueta: 'Grillos', icono: 'bug-outline' },
];

const RUTA_SONIDOS = 'assets/sonidos';
const VOLUMEN_EFECTOS = 0.8;

type ConstructorAudio = typeof AudioContext;

@Injectable({ providedIn: 'root' })
export class EfectosSonidoService {
  private contexto?: AudioContext;
  private readonly sonidos = new Map<IdEfecto, Promise<AudioBuffer | null>>();

  desbloquear(): void {
    const contexto = this.obtenerContexto();
    if (!contexto) {
      return;
    }
    if (contexto.state === 'suspended') {
      void contexto.resume();
    }
    EFECTOS.forEach((efecto) => void this.cargar(efecto.id));
  }

  async reproducir(id: IdEfecto): Promise<void> {
    const contexto = this.obtenerContexto();
    if (!contexto || contexto.state !== 'running') {
      return;
    }
    const sonido = await this.cargar(id);
    if (!sonido) {
      return;
    }
    const fuente = contexto.createBufferSource();
    const volumen = contexto.createGain();
    fuente.buffer = sonido;
    volumen.gain.value = VOLUMEN_EFECTOS;
    fuente.connect(volumen).connect(contexto.destination);
    fuente.start();
  }

  private cargar(id: IdEfecto): Promise<AudioBuffer | null> {
    const contexto = this.obtenerContexto();
    if (!contexto) {
      return Promise.resolve(null);
    }
    let sonido = this.sonidos.get(id);
    if (!sonido) {
      sonido = fetch(`${RUTA_SONIDOS}/${id}.mp3`)
        .then((respuesta) => {
          if (!respuesta.ok) {
            throw new Error(`No se encontró el sonido ${id}`);
          }
          return respuesta.arrayBuffer();
        })
        .then((datos) => contexto.decodeAudioData(datos))
        .catch(() => {
          this.sonidos.delete(id);
          return null;
        });
      this.sonidos.set(id, sonido);
    }
    return sonido;
  }

  private obtenerContexto(): AudioContext | null {
    if (!this.contexto) {
      const constructor =
        window.AudioContext ?? (window as unknown as { webkitAudioContext?: ConstructorAudio }).webkitAudioContext;
      if (!constructor) {
        return null;
      }
      this.contexto = new constructor();
    }
    return this.contexto;
  }
}
