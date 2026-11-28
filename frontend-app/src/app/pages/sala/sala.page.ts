import type { OnInit } from '@angular/core';
import { Component, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import {
  AlertController,
  IonButton,
  IonButtons,
  IonContent,
  IonHeader,
  IonIcon,
  IonItem,
  IonLabel,
  IonList,
  IonModal,
  IonNote,
  IonTitle,
  IonToolbar,
} from '@ionic/angular';
import { addIcons } from 'ionicons';
import { add, createOutline, exitOutline, musicalNotesOutline, shareSocialOutline } from 'ionicons/icons';

import { BuscadorCancionesComponent } from '../../componentes/buscador-canciones/buscador-canciones.component';
import type { SolicitudVoto } from '../../componentes/lista-cola/lista-cola.component';
import { ListaColaComponent } from '../../componentes/lista-cola/lista-cola.component';
import {
  AvataresParticipantesComponent,
  obtenerIniciales,
} from '../../componentes/avatares-participantes/avatares-participantes.component';
import { ViniloComponent } from '../../componentes/vinilo/vinilo.component';
import { obtenerMensajeError } from '../../core/api/mensaje-error';
import { SalasApiService } from '../../core/api/salas-api.service';
import { AvisosService } from '../../core/avisos/avisos.service';
import type { Pista } from '../../core/modelos/catalogo';
import type { Participante } from '../../core/modelos/sala';
import { SesionService } from '../../core/sesion/sesion.service';
import { APODO_MAXIMO, APODO_MINIMO } from '../../core/validacion/reglas';

import { ColaService } from './cola.service';

@Component({
  selector: 'app-sala',
  providers: [ColaService],
  templateUrl: 'sala.page.html',
  styleUrls: ['sala.page.scss'],
  imports: [
    IonContent,
    IonButton,
    IonIcon,
    IonModal,
    IonHeader,
    IonToolbar,
    IonTitle,
    IonList,
    IonItem,
    IonLabel,
    IonNote,
    IonButtons,
    AvataresParticipantesComponent,
    BuscadorCancionesComponent,
    ListaColaComponent,
    ViniloComponent,
  ],
})
export class SalaPage implements OnInit {
  private readonly salasApi = inject(SalasApiService);
  private readonly avisos = inject(AvisosService);
  private readonly alertController = inject(AlertController);
  private readonly router = inject(Router);
  protected readonly sesion = inject(SesionService);
  protected readonly cola = inject(ColaService);
  protected readonly obtenerIniciales = obtenerIniciales;

  readonly participantes = signal<Participante[]>([]);
  readonly participantesAbiertos = signal(false);
  readonly busquedaAbierta = signal(false);
  protected readonly pantallaAncha = window.matchMedia('(min-width: 768px)').matches;

  constructor() {
    addIcons({ add, createOutline, exitOutline, musicalNotesOutline, shareSocialOutline });
  }

  ngOnInit(): void {
    this.cargarParticipantes();
    this.cargarCola();
  }

  abrirParticipantes(): void {
    this.cargarParticipantes();
    this.participantesAbiertos.set(true);
  }

  async compartir(): Promise<void> {
    const sala = this.sesion.sala();
    if (!sala) {
      return;
    }
    const enlace = `${window.location.origin}/sala/${sala.codigo}`;
    if (navigator.share) {
      try {
        await navigator.share({
          title: sala.nombre,
          text: `Únete a mi sala de radio (código ${sala.codigo})`,
          url: enlace,
        });
      } catch {
        // El usuario canceló el diálogo de compartir.
      }
      return;
    }
    try {
      await navigator.clipboard.writeText(enlace);
      await this.avisos.informar('Enlace copiado. Compártelo con tus amigos.');
    } catch {
      await this.avisos.informar(`Comparte este enlace: ${enlace}`);
    }
  }

  agregarCancion(): void {
    this.busquedaAbierta.set(true);
  }

  seleccionarPista(pista: Pista): void {
    const sala = this.sesion.sala();
    if (!sala) {
      return;
    }
    this.busquedaAbierta.set(false);
    this.cola.agregar(sala.codigo, pista).subscribe({
      next: () => void this.avisos.informar(`«${pista.titulo}» se agregó a la cola`),
      error: (error: unknown) => void this.avisos.advertir(obtenerMensajeError(error)),
    });
  }

  votar({ elemento, valor }: SolicitudVoto): void {
    const sala = this.sesion.sala();
    if (!sala) {
      return;
    }
    this.cola.votar(sala.codigo, elemento, valor).subscribe({
      error: (error: unknown) => {
        void this.avisos.advertir(obtenerMensajeError(error));
        this.cargarCola();
      },
    });
  }

  async editarApodo(): Promise<void> {
    const alerta = await this.alertController.create({
      header: 'Cambiar apodo',
      inputs: [
        {
          name: 'apodo',
          type: 'text',
          value: this.sesion.participante()?.apodo,
          attributes: { minlength: APODO_MINIMO, maxlength: APODO_MAXIMO },
        },
      ],
      buttons: [
        { text: 'Cancelar', role: 'cancel' },
        { text: 'Guardar', handler: (datos: { apodo: string }) => this.guardarApodo(datos.apodo) },
      ],
    });
    await alerta.present();
  }

  salir(): void {
    this.sesion.cerrar();
    void this.router.navigate(['/'], { replaceUrl: true });
  }

  private guardarApodo(apodo: string): boolean {
    const limpio = apodo.trim();
    const sala = this.sesion.sala();
    if (!sala || limpio.length < APODO_MINIMO || limpio.length > APODO_MAXIMO) {
      void this.avisos.advertir(`El apodo debe tener entre ${APODO_MINIMO} y ${APODO_MAXIMO} caracteres`);
      return false;
    }
    this.salasApi.cambiarApodo(sala.codigo, limpio).subscribe({
      next: (sesion) => {
        this.sesion.guardar(sesion);
        this.cargarParticipantes();
        void this.avisos.informar(`Ahora eres ${sesion.participante.apodo}`);
      },
      error: (error: unknown) => void this.avisos.advertir(obtenerMensajeError(error)),
    });
    return true;
  }

  private cargarCola(): void {
    const sala = this.sesion.sala();
    if (!sala) {
      return;
    }
    this.cola.cargar(sala.codigo).subscribe({
      error: (error: unknown) => void this.avisos.advertir(obtenerMensajeError(error)),
    });
  }

  private cargarParticipantes(): void {
    const sala = this.sesion.sala();
    if (!sala) {
      return;
    }
    this.salasApi.listarParticipantes(sala.codigo).subscribe({
      next: (participantes) => this.participantes.set(participantes),
      error: (error: unknown) => void this.avisos.advertir(obtenerMensajeError(error)),
    });
  }
}
