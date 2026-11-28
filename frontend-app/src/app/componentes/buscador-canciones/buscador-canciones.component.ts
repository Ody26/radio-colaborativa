import type { OnDestroy } from '@angular/core';
import { ChangeDetectionStrategy, Component, DestroyRef, computed, inject, output, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { IonButton, IonIcon, IonSearchbar, IonSkeletonText } from '@ionic/angular';
import { addIcons } from 'ionicons';
import { add, pause, play, searchOutline } from 'ionicons/icons';
import { Subject, catchError, map, of, startWith, switchMap } from 'rxjs';

import { CatalogoApiService } from '../../core/api/catalogo-api.service';
import { obtenerMensajeError } from '../../core/api/mensaje-error';
import type { Pista, Proveedor } from '../../core/modelos/catalogo';
import { BUSQUEDA_MAXIMA, BUSQUEDA_MINIMA } from '../../core/validacion/reglas';

type EstadoBusqueda =
  | { tipo: 'inicial' }
  | { tipo: 'cargando' }
  | { tipo: 'error'; mensaje: string }
  | { tipo: 'resultados'; pistas: Pista[]; proveedor: Proveedor };

const NOMBRES_PROVEEDOR: Record<Proveedor, string> = { deezer: 'Deezer', jamendo: 'Jamendo' };

export function formatearDuracion(segundos: number): string {
  const minutos = Math.floor(segundos / 60);
  return `${minutos}:${String(segundos % 60).padStart(2, '0')}`;
}

@Component({
  selector: 'app-buscador-canciones',
  templateUrl: 'buscador-canciones.component.html',
  styleUrls: ['buscador-canciones.component.scss'],
  imports: [IonSearchbar, IonButton, IonIcon, IonSkeletonText],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BuscadorCancionesComponent implements OnDestroy {
  private readonly catalogoApi = inject(CatalogoApiService);
  private readonly consultas = new Subject<string>();
  private readonly audio = new Audio();

  readonly seleccionar = output<Pista>();

  readonly estado = signal<EstadoBusqueda>({ tipo: 'inicial' });
  readonly escuchando = signal<string | null>(null);
  readonly pistas = computed(() => {
    const estado = this.estado();
    return estado.tipo === 'resultados' ? estado.pistas : [];
  });
  readonly proveedor = computed(() => {
    const estado = this.estado();
    return estado.tipo === 'resultados' ? NOMBRES_PROVEEDOR[estado.proveedor] : '';
  });
  readonly mensajeError = computed(() => {
    const estado = this.estado();
    return estado.tipo === 'error' ? estado.mensaje : '';
  });
  protected readonly formatearDuracion = formatearDuracion;

  constructor() {
    addIcons({ add, pause, play, searchOutline });
    this.audio.addEventListener('ended', () => this.escuchando.set(null));

    this.consultas
      .pipe(
        map((consulta) => consulta.trim().slice(0, BUSQUEDA_MAXIMA)),
        switchMap((consulta) => {
          if (consulta.length < BUSQUEDA_MINIMA) {
            return of<EstadoBusqueda>({ tipo: 'inicial' });
          }
          return this.catalogoApi.buscar(consulta).pipe(
            map((respuesta): EstadoBusqueda => ({
              tipo: 'resultados',
              pistas: respuesta.resultados,
              proveedor: respuesta.proveedor_usado,
            })),
            catchError((error: unknown) => of<EstadoBusqueda>({ tipo: 'error', mensaje: obtenerMensajeError(error) })),
            startWith<EstadoBusqueda>({ tipo: 'cargando' }),
          );
        }),
        takeUntilDestroyed(inject(DestroyRef)),
      )
      .subscribe((estado) => this.estado.set(estado));
  }

  buscar(evento: CustomEvent<{ value?: string | null }>): void {
    this.consultas.next(evento.detail.value ?? '');
  }

  alternarPreview(pista: Pista): void {
    const clave = this.clave(pista);
    if (this.escuchando() === clave) {
      this.detenerPreview();
      return;
    }
    this.audio.src = pista.audio_url;
    this.audio.play().then(
      () => this.escuchando.set(clave),
      () => this.escuchando.set(null),
    );
  }

  agregar(pista: Pista): void {
    this.detenerPreview();
    this.seleccionar.emit(pista);
  }

  clave(pista: Pista): string {
    return `${pista.proveedor}:${pista.id_pista}`;
  }

  ngOnDestroy(): void {
    this.detenerPreview();
  }

  private detenerPreview(): void {
    this.audio.pause();
    this.escuchando.set(null);
  }
}
