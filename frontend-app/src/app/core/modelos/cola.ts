import type { Pista } from './catalogo';
import type { Participante } from './sala';

export type ValorVoto = -1 | 0 | 1;

export interface ElementoCola {
  id_elemento: string;
  pista: Pista;
  agregado_por: Participante;
  agregado_en: string;
  votos_favor: number;
  votos_contra: number;
  puntaje: number;
  mi_voto: ValorVoto;
}

export function ordenarCola(elementos: ElementoCola[]): ElementoCola[] {
  return [...elementos].sort((a, b) => b.puntaje - a.puntaje || Date.parse(a.agregado_en) - Date.parse(b.agregado_en));
}
