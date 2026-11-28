import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { IonIcon } from '@ionic/angular';
import { addIcons } from 'ionicons';
import { chevronDown, chevronUp } from 'ionicons/icons';

import type { ElementoCola } from '../../core/modelos/cola';

export interface SolicitudVoto {
  elemento: ElementoCola;
  valor: 1 | -1;
}

const FONDOS_POSICION = ['var(--rc-menta)', 'var(--rc-coral-suave)', 'var(--rc-violeta-suave)'];

@Component({
  selector: 'app-lista-cola',
  templateUrl: 'lista-cola.component.html',
  styleUrls: ['lista-cola.component.scss'],
  imports: [IonIcon],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ListaColaComponent {
  readonly elementos = input.required<ElementoCola[]>();
  readonly enCurso = input<ReadonlySet<string>>(new Set());
  readonly idParticipante = input<string | null>(null);

  readonly votar = output<SolicitudVoto>();

  protected readonly fondosPosicion = FONDOS_POSICION;

  constructor() {
    addIcons({ chevronDown, chevronUp });
  }

  protected formatearPuntaje(puntaje: number): string {
    return puntaje > 0 ? `+${puntaje}` : `${puntaje}`;
  }
}
