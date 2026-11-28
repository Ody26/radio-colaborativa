import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';

import type { Pista } from '../modelos/catalogo';
import type { ElementoCola } from '../modelos/cola';

@Injectable({ providedIn: 'root' })
export class ColaApiService {
  private readonly http = inject(HttpClient);

  listar(codigo: string): Observable<ElementoCola[]> {
    return this.http.get<ElementoCola[]>(this.rutaCola(codigo));
  }

  agregar(codigo: string, pista: Pista): Observable<ElementoCola> {
    return this.http.post<ElementoCola>(this.rutaCola(codigo), {
      proveedor: pista.proveedor,
      id_pista: pista.id_pista,
    });
  }

  votar(codigo: string, idElemento: string, valor: 1 | -1): Observable<ElementoCola> {
    return this.http.put<ElementoCola>(this.rutaVoto(codigo, idElemento), { valor });
  }

  retirarVoto(codigo: string, idElemento: string): Observable<ElementoCola> {
    return this.http.delete<ElementoCola>(this.rutaVoto(codigo, idElemento));
  }

  private rutaCola(codigo: string): string {
    return `/api/salas/${encodeURIComponent(codigo)}/cola`;
  }

  private rutaVoto(codigo: string, idElemento: string): string {
    return `${this.rutaCola(codigo)}/${encodeURIComponent(idElemento)}/voto`;
  }
}
