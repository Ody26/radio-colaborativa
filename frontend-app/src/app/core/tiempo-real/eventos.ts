import type { ElementoCola } from '../modelos/cola';
import type { Participante } from '../modelos/sala';
import type { IdEfecto } from '../sonidos/efectos-sonido.service';

export interface MensajeChat {
  id_mensaje: string;
  participante: Participante;
  texto: string;
  enviado_en: string;
}

export interface ResumenSala {
  id_sala: string;
  codigo: string;
  nombre: string;
  participantes_conectados: number;
}

export interface EstadoReproduccion {
  estado: 'reproduciendo' | 'en_espera';
  elemento: ElementoCola | null;
  iniciado_en_ms: number | null;
  duracion: number | null;
}

export type EventoServidor =
  | {
      tipo: 'sala.estado';
      datos: {
        sala: ResumenSala;
        participantes: Participante[];
        reproduccion: EstadoReproduccion;
        mensajes: MensajeChat[];
      };
    }
  | { tipo: 'participante.unido' | 'participante.salio' | 'participante.actualizado'; datos: Participante }
  | { tipo: 'cola.actualizada'; datos: { cola: ElementoCola[] } }
  | { tipo: 'chat.mensaje'; datos: MensajeChat }
  | { tipo: 'efecto.reproducir'; datos: { id_efecto: IdEfecto; participante: Participante } }
  | { tipo: 'reproduccion.estado'; datos: EstadoReproduccion }
  | { tipo: 'reproduccion.omitida'; datos: { id_elemento: string; motivo: string } }
  | { tipo: 'tiempo.pong'; datos: { cliente_ms: number; servidor_ms: number } }
  | { tipo: 'error'; datos: { detalle: string; reintentar_en?: number } };

export type MotivoCierre = 'sesion' | 'sala' | 'llena';

export const SIN_REPRODUCCION: EstadoReproduccion = {
  estado: 'en_espera',
  elemento: null,
  iniciado_en_ms: null,
  duracion: null,
};
