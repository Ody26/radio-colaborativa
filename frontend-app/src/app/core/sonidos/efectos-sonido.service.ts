import { Injectable } from '@angular/core';

export type IdEfecto = 'aplausos' | 'risas' | 'bocina' | 'redoble' | 'campana' | 'abucheo';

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
];

const VOLUMEN_GENERAL = 0.5;
const SILENCIO = 0.001;

type ConstructorAudio = typeof AudioContext;

@Injectable({ providedIn: 'root' })
export class EfectosSonidoService {
  private contexto?: AudioContext;

  desbloquear(): void {
    const contexto = this.obtenerContexto();
    if (contexto?.state === 'suspended') {
      void contexto.resume();
    }
  }

  reproducir(id: IdEfecto): void {
    const contexto = this.obtenerContexto();
    if (!contexto || contexto.state !== 'running') {
      return;
    }
    const salida = contexto.createGain();
    salida.gain.value = VOLUMEN_GENERAL;
    salida.connect(contexto.destination);
    const inicio = contexto.currentTime + 0.02;

    switch (id) {
      case 'aplausos':
        for (let golpe = 0; golpe < 14; golpe++) {
          const momento = inicio + golpe * 0.09 + Math.random() * 0.04;
          this.golpeDeRuido(contexto, salida, momento, 0.08, 1200 + Math.random() * 800, 0.6);
        }
        break;
      case 'risas':
        for (let silaba = 0; silaba < 5; silaba++) {
          const tono = 420 - silaba * 25;
          this.tono(contexto, salida, 'triangle', inicio + silaba * 0.17, 0.12, tono, tono - 60, 0.35);
        }
        break;
      case 'bocina':
        for (const desfase of [0, 0.35]) {
          this.tono(contexto, salida, 'square', inicio + desfase, 0.28, 392, 392, 0.18);
          this.tono(contexto, salida, 'square', inicio + desfase, 0.28, 494, 494, 0.18);
        }
        break;
      case 'redoble':
        for (let golpe = 0; golpe < 16; golpe++) {
          this.golpeDeRuido(contexto, salida, inicio + golpe * 0.06, 0.05, 260, 0.2 + golpe * 0.03);
        }
        this.golpeDeRuido(contexto, salida, inicio + 1, 0.4, 180, 0.9);
        this.tono(contexto, salida, 'sine', inicio + 1, 0.4, 120, 60, 0.6);
        break;
      case 'campana':
        for (const multiplo of [1, 2.76, 5.4]) {
          this.tono(contexto, salida, 'sine', inicio, 2.2, 660 * multiplo, 660 * multiplo, 0.3 / multiplo);
        }
        break;
      case 'abucheo':
        this.tono(contexto, salida, 'sawtooth', inicio, 1.4, 200, 120, 0.2);
        this.tono(contexto, salida, 'triangle', inicio, 1.4, 150, 95, 0.3);
        break;
    }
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

  private golpeDeRuido(
    contexto: AudioContext,
    salida: AudioNode,
    inicio: number,
    duracion: number,
    frecuencia: number,
    volumen: number,
  ): void {
    const muestras = Math.ceil(contexto.sampleRate * duracion);
    const memoria = contexto.createBuffer(1, muestras, contexto.sampleRate);
    const canal = memoria.getChannelData(0);
    for (let indice = 0; indice < muestras; indice++) {
      canal[indice] = Math.random() * 2 - 1;
    }

    const fuente = contexto.createBufferSource();
    fuente.buffer = memoria;
    const filtro = contexto.createBiquadFilter();
    filtro.type = 'bandpass';
    filtro.frequency.value = frecuencia;
    const envolvente = this.envolvente(contexto, inicio, duracion, volumen);

    fuente.connect(filtro).connect(envolvente).connect(salida);
    fuente.start(inicio);
    fuente.stop(inicio + duracion);
  }

  private tono(
    contexto: AudioContext,
    salida: AudioNode,
    forma: OscillatorType,
    inicio: number,
    duracion: number,
    frecuenciaInicial: number,
    frecuenciaFinal: number,
    volumen: number,
  ): void {
    const oscilador = contexto.createOscillator();
    oscilador.type = forma;
    oscilador.frequency.setValueAtTime(frecuenciaInicial, inicio);
    oscilador.frequency.exponentialRampToValueAtTime(frecuenciaFinal, inicio + duracion);
    const envolvente = this.envolvente(contexto, inicio, duracion, volumen);

    oscilador.connect(envolvente).connect(salida);
    oscilador.start(inicio);
    oscilador.stop(inicio + duracion);
  }

  private envolvente(contexto: AudioContext, inicio: number, duracion: number, volumen: number): GainNode {
    const ganancia = contexto.createGain();
    ganancia.gain.setValueAtTime(SILENCIO, inicio);
    ganancia.gain.exponentialRampToValueAtTime(volumen, inicio + 0.01);
    ganancia.gain.exponentialRampToValueAtTime(SILENCIO, inicio + duracion);
    return ganancia;
  }
}
