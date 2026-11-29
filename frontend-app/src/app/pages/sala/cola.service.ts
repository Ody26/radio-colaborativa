import { Injectable, inject, signal } from '@angular/core';
import type { Observable } from 'rxjs';
import { finalize, tap } from 'rxjs';

import { ColaApiService } from '../../core/api/cola-api.service';
import type { Pista } from '../../core/modelos/catalogo';
import type { ElementoCola } from '../../core/modelos/cola';
import { ordenarCola } from '../../core/modelos/cola';

@Injectable()
export class ColaService {
  private readonly colaApi = inject(ColaApiService);
  private readonly elementosActuales = signal<ElementoCola[]>([]);
  private readonly votosEnCurso = signal<ReadonlySet<string>>(new Set());

  readonly elementos = this.elementosActuales.asReadonly();
  readonly enCurso = this.votosEnCurso.asReadonly();

  cargar(codigo: string): Observable<ElementoCola[]> {
    return this.colaApi.listar(codigo).pipe(tap((elementos) => this.elementosActuales.set(elementos)));
  }

  agregar(codigo: string, pista: Pista): Observable<ElementoCola> {
    return this.colaApi.agregar(codigo, pista).pipe(tap((elemento) => this.reemplazar(elemento)));
  }

  votar(codigo: string, elemento: ElementoCola, valor: 1 | -1): Observable<ElementoCola> {
    const id = elemento.id_elemento;
    const peticion =
      elemento.mi_voto === valor ? this.colaApi.retirarVoto(codigo, id) : this.colaApi.votar(codigo, id, valor);

    this.marcarEnCurso(id, true);
    return peticion.pipe(
      tap((actualizado) => this.reemplazar(actualizado)),
      finalize(() => this.marcarEnCurso(id, false)),
    );
  }

  aplicarCola(cola: ElementoCola[]): void {
    const misVotos = new Map(this.elementosActuales().map((elemento) => [elemento.id_elemento, elemento.mi_voto]));
    this.elementosActuales.set(
      ordenarCola(cola.map((elemento) => ({ ...elemento, mi_voto: misVotos.get(elemento.id_elemento) ?? 0 }))),
    );
  }

  private reemplazar(elemento: ElementoCola): void {
    this.elementosActuales.update((elementos) =>
      ordenarCola([...elementos.filter((actual) => actual.id_elemento !== elemento.id_elemento), elemento]),
    );
  }

  private marcarEnCurso(id: string, activo: boolean): void {
    this.votosEnCurso.update((actuales) => {
      const siguientes = new Set(actuales);
      if (activo) {
        siguientes.add(id);
      } else {
        siguientes.delete(id);
      }
      return siguientes;
    });
  }
}
