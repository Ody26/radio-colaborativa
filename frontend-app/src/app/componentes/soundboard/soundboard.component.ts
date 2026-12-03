import type { OnDestroy } from '@angular/core';
import { ChangeDetectionStrategy, Component, output, signal } from '@angular/core';
import { IonIcon } from '@ionic/angular';
import { addIcons } from 'ionicons';
import {
  bugOutline,
  handLeftOutline,
  happyOutline,
  megaphoneOutline,
  notificationsOutline,
  pulseOutline,
  thumbsDownOutline,
} from 'ionicons/icons';

import type { IdEfecto } from '../../core/sonidos/efectos-sonido.service';
import { EFECTOS } from '../../core/sonidos/efectos-sonido.service';

const ESPERA_ENTRE_EFECTOS_MS = 3000;

@Component({
  selector: 'app-soundboard',
  template: `
    @for (efecto of efectos; track efecto.id) {
      <button type="button" class="efecto" [disabled]="enEspera()" (click)="lanzar(efecto.id)">
        <ion-icon [name]="efecto.icono" aria-hidden="true"></ion-icon>
        {{ efecto.etiqueta }}
      </button>
    }
  `,
  styles: `
    :host {
      display: flex;
      gap: 8px;
      overflow-x: auto;
      scrollbar-width: none;
    }
    .efecto {
      display: flex;
      flex: none;
      align-items: center;
      gap: 6px;
      min-height: 44px;
      padding: 0 14px;
      border: 1px solid var(--rc-borde);
      border-radius: 999px;
      background: var(--rc-tarjeta);
      color: var(--ion-color-dark);
      font-size: 13px;
      font-weight: 500;
      cursor: pointer;
      transition: transform 0.1s ease;
    }
    .efecto:active {
      transform: scale(0.94);
    }
    .efecto:disabled {
      opacity: 0.5;
      cursor: wait;
    }
    ion-icon {
      font-size: 16px;
      color: var(--ion-color-primary);
    }
    @media (min-width: 992px) {
      :host {
        flex-wrap: wrap;
        overflow: visible;
      }
    }
  `,
  imports: [IonIcon],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SoundboardComponent implements OnDestroy {
  private temporizador?: ReturnType<typeof setTimeout>;

  readonly lanzado = output<IdEfecto>();
  readonly enEspera = signal(false);
  protected readonly efectos = EFECTOS;

  constructor() {
    addIcons({
      bugOutline,
      handLeftOutline,
      happyOutline,
      megaphoneOutline,
      notificationsOutline,
      pulseOutline,
      thumbsDownOutline,
    });
  }

  lanzar(id: IdEfecto): void {
    this.lanzado.emit(id);
    this.enEspera.set(true);
    this.temporizador = setTimeout(() => this.enEspera.set(false), ESPERA_ENTRE_EFECTOS_MS);
  }

  ngOnDestroy(): void {
    clearTimeout(this.temporizador);
  }
}
