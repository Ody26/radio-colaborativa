import { ChangeDetectionStrategy, Component, DestroyRef, computed, effect, inject, input, signal } from '@angular/core';
import { IonIcon, IonSpinner } from '@ionic/angular';
import { addIcons } from 'ionicons';
import { checkmarkCircle, cloudOfflineOutline } from 'ionicons/icons';

import { RedService } from '../../core/red/red.service';
import type { EstadoConexion } from '../../core/tiempo-real/tiempo-real.service';

type TipoAviso = 'sin-internet' | 'reconectando' | 'recuperado';

const DURACION_RECUPERADO_MS = 2500;

@Component({
  selector: 'app-aviso-conexion',
  template: `
    @switch (aviso()) {
      @case ('sin-internet') {
        <div class="aviso sin-internet" role="alert">
          <ion-icon name="cloud-offline-outline" aria-hidden="true"></ion-icon>
          Sin conexión a internet. Seguimos intentando…
        </div>
      }
      @case ('reconectando') {
        <div class="aviso reconectando" role="status">
          <ion-spinner name="dots" aria-hidden="true"></ion-spinner>
          Reconectando con la sala…
        </div>
      }
      @case ('recuperado') {
        <div class="aviso recuperado" role="status">
          <ion-icon name="checkmark-circle" aria-hidden="true"></ion-icon>
          ¡De vuelta en vivo!
        </div>
      }
    }
  `,
  styles: `
    :host {
      position: fixed;
      bottom: calc(96px + var(--ion-safe-area-bottom, 0px));
      left: 50%;
      z-index: 20;
      transform: translateX(-50%);
      pointer-events: none;
    }
    .aviso {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 10px 16px;
      border-radius: 999px;
      box-shadow: 0 10px 30px rgba(27, 21, 48, 0.2);
      font-size: 14px;
      font-weight: 700;
      white-space: nowrap;
      animation: entrar 0.25s ease-out;
    }
    .sin-internet {
      background: var(--ion-color-dark);
      color: #ffffff;
    }
    .reconectando {
      background: var(--rc-coral-suave);
      color: var(--ion-color-dark);
    }
    .recuperado {
      background: var(--rc-menta);
      color: var(--ion-color-dark);
    }
    ion-icon {
      font-size: 18px;
    }
    ion-spinner {
      width: 20px;
      height: 20px;
    }
    @keyframes entrar {
      from {
        opacity: 0;
        transform: translateY(12px);
      }
    }
    @media (min-width: 992px) {
      :host {
        bottom: 24px;
      }
    }
  `,
  imports: [IonIcon, IonSpinner],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AvisoConexionComponent {
  private readonly red = inject(RedService);
  private readonly recienRecuperada = signal(false);
  private temporizador?: ReturnType<typeof setTimeout>;

  readonly conexionSala = input<EstadoConexion | null>(null);

  readonly aviso = computed<TipoAviso | null>(() => {
    if (!this.red.enLinea()) {
      return 'sin-internet';
    }
    if (this.conexionSala() === 'reconectando') {
      return 'reconectando';
    }
    return this.recienRecuperada() ? 'recuperado' : null;
  });

  constructor() {
    addIcons({ checkmarkCircle, cloudOfflineOutline });
    let estuvoCaida = false;
    effect(() => {
      const caida = !this.red.enLinea() || this.conexionSala() === 'reconectando';
      if (caida) {
        estuvoCaida = true;
        this.recienRecuperada.set(false);
      } else if (estuvoCaida && this.conexionSala() !== 'conectando') {
        estuvoCaida = false;
        this.mostrarRecuperacion();
      }
    });
    inject(DestroyRef).onDestroy(() => clearTimeout(this.temporizador));
  }

  private mostrarRecuperacion(): void {
    clearTimeout(this.temporizador);
    this.recienRecuperada.set(true);
    this.temporizador = setTimeout(() => this.recienRecuperada.set(false), DURACION_RECUPERADO_MS);
  }
}
