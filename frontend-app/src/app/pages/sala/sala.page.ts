import type { OnInit } from '@angular/core';
import { Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import {
  AlertController,
  IonButton,
  IonButtons,
  IonContent,
  IonFooter,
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
import {
  add,
  chatbubblesOutline,
  createOutline,
  exitOutline,
  musicalNotesOutline,
  playCircle,
  shareSocialOutline,
  volumeHighOutline,
  volumeMuteOutline,
} from 'ionicons/icons';

import { AvisoConexionComponent } from '../../componentes/aviso-conexion/aviso-conexion.component';
import {
  AvataresParticipantesComponent,
  obtenerIniciales,
} from '../../componentes/avatares-participantes/avatares-participantes.component';
import { BuscadorCancionesComponent } from '../../componentes/buscador-canciones/buscador-canciones.component';
import type { SolicitudVoto } from '../../componentes/lista-cola/lista-cola.component';
import { ListaColaComponent } from '../../componentes/lista-cola/lista-cola.component';
import { PanelChatComponent } from '../../componentes/panel-chat/panel-chat.component';
import { SoundboardComponent } from '../../componentes/soundboard/soundboard.component';
import { ViniloComponent } from '../../componentes/vinilo/vinilo.component';
import { obtenerMensajeError } from '../../core/api/mensaje-error';
import { SalasApiService } from '../../core/api/salas-api.service';
import { AvisosService } from '../../core/avisos/avisos.service';
import type { Pista } from '../../core/modelos/catalogo';
import { SesionService } from '../../core/sesion/sesion.service';
import { RelojServidorService } from '../../core/tiempo-real/reloj-servidor.service';
import { TiempoRealService } from '../../core/tiempo-real/tiempo-real.service';
import { formatearDuracion } from '../../core/utilidades/tiempo';
import { APODO_MAXIMO, APODO_MINIMO } from '../../core/validacion/reglas';

import { ColaService } from './cola.service';
import { ReproductorService } from './reproductor.service';
import { SalaEnVivoService } from './sala-en-vivo.service';

const CONSULTA_PANTALLA_GRANDE = '(min-width: 992px)';
const ETIQUETAS_CONEXION = {
  conectado: 'En vivo',
  conectando: 'Conectando…',
  reconectando: 'Reconectando…',
  desconectado: 'Sin conexión',
} as const;

@Component({
  selector: 'app-sala',
  providers: [ColaService, TiempoRealService, RelojServidorService, ReproductorService, SalaEnVivoService],
  templateUrl: 'sala.page.html',
  styleUrls: ['sala.page.scss'],
  imports: [
    IonContent,
    IonFooter,
    IonButton,
    IonButtons,
    IonIcon,
    IonModal,
    IonHeader,
    IonToolbar,
    IonTitle,
    IonList,
    IonItem,
    IonLabel,
    IonNote,
    AvataresParticipantesComponent,
    AvisoConexionComponent,
    BuscadorCancionesComponent,
    ListaColaComponent,
    PanelChatComponent,
    SoundboardComponent,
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
  protected readonly enVivo = inject(SalaEnVivoService);
  protected readonly reproductor = inject(ReproductorService);
  protected readonly formatearDuracion = formatearDuracion;
  protected readonly obtenerIniciales = obtenerIniciales;

  readonly participantesAbiertos = signal(false);
  readonly busquedaAbierta = signal(false);
  readonly chatAbierto = signal(false);
  readonly pantallaGrande = signal(window.matchMedia(CONSULTA_PANTALLA_GRANDE).matches);
  private readonly mensajesLeidos = signal(0);

  protected readonly pantallaAncha = window.matchMedia('(min-width: 768px)').matches;
  protected readonly etiquetaConexion = computed(() => ETIQUETAS_CONEXION[this.enVivo.conexion()]);
  protected readonly porcentajeEntero = computed(() => Math.round(this.reproductor.porcentaje()));
  protected readonly estadoSonando = computed(() => {
    if (this.reproductor.bloqueado()) {
      return 'Toca para escuchar';
    }
    if (this.reproductor.porEmpezar()) {
      return 'Empieza en un momento…';
    }
    return this.reproductor.cargando() ? 'Cargando…' : 'Sonando · sincronizado';
  });
  protected readonly ultimoMensaje = computed(() => this.enVivo.mensajes().at(-1) ?? null);
  protected readonly mensajesNuevos = computed(() =>
    this.chatAbierto() ? 0 : Math.max(this.enVivo.mensajes().length - this.mensajesLeidos(), 0),
  );

  constructor() {
    addIcons({
      add,
      chatbubblesOutline,
      createOutline,
      exitOutline,
      musicalNotesOutline,
      playCircle,
      shareSocialOutline,
      volumeHighOutline,
      volumeMuteOutline,
    });
    const consulta = window.matchMedia(CONSULTA_PANTALLA_GRANDE);
    const alCambiar = (evento: MediaQueryListEvent) => this.pantallaGrande.set(evento.matches);
    consulta.addEventListener('change', alCambiar);
    inject(DestroyRef).onDestroy(() => consulta.removeEventListener('change', alCambiar));
  }

  ngOnInit(): void {
    this.cargarCola();
    this.enVivo.iniciar();
  }

  abrirChat(): void {
    this.chatAbierto.set(true);
  }

  cerrarChat(): void {
    this.mensajesLeidos.set(this.enVivo.mensajes().length);
    this.chatAbierto.set(false);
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
        this.enVivo.actualizarToken(sesion.token);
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
}
