import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';

import type { ResultadoBusqueda } from '../modelos/catalogo';

@Injectable({ providedIn: 'root' })
export class CatalogoApiService {
  private readonly http = inject(HttpClient);

  buscar(consulta: string, limite = 20): Observable<ResultadoBusqueda> {
    const parametros = new HttpParams().set('q', consulta).set('limite', limite);
    return this.http.get<ResultadoBusqueda>('/api/catalogo/buscar', { params: parametros });
  }
}
