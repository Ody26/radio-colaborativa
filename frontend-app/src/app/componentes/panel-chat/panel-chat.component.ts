import { ChangeDetectionStrategy, Component, ElementRef, effect, input, output, viewChild } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { IonButton, IonIcon, IonInput } from '@ionic/angular';
import { addIcons } from 'ionicons';
import { chatbubblesOutline, send } from 'ionicons/icons';

import type { MensajeChat } from '../../core/tiempo-real/eventos';
import { LONGITUD_MAXIMA_MENSAJE } from '../../core/validacion/reglas';

@Component({
  selector: 'app-panel-chat',
  templateUrl: 'panel-chat.component.html',
  styleUrls: ['panel-chat.component.scss'],
  imports: [ReactiveFormsModule, IonInput, IonButton, IonIcon],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PanelChatComponent {
  private readonly contenedor = viewChild<ElementRef<HTMLElement>>('contenedor');

  readonly mensajes = input.required<MensajeChat[]>();
  readonly idParticipante = input<string | null>(null);
  readonly enviar = output<string>();

  protected readonly longitudMaxima = LONGITUD_MAXIMA_MENSAJE;
  protected readonly formulario = new FormGroup({
    texto: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.maxLength(LONGITUD_MAXIMA_MENSAJE)],
    }),
  });

  constructor() {
    addIcons({ chatbubblesOutline, send });
    effect(() => {
      this.mensajes();
      setTimeout(() => {
        const elemento = this.contenedor()?.nativeElement;
        elemento?.scrollTo({ top: elemento.scrollHeight, behavior: 'smooth' });
      });
    });
  }

  enviarMensaje(): void {
    const control = this.formulario.controls.texto;
    const texto = control.value.trim();
    if (!texto || control.invalid) {
      return;
    }
    this.enviar.emit(texto);
    control.reset();
  }

  protected hora(fecha: string): string {
    return new Date(fecha).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  }
}
