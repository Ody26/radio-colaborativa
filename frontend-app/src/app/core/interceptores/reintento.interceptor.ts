import type { HttpInterceptorFn } from '@angular/common/http';
import { HttpErrorResponse } from '@angular/common/http';
import { retry, throwError, timer } from 'rxjs';

const REINTENTOS = 2;
const ESPERA_BASE_MS = 600;
const ESTADOS_TRANSITORIOS = new Set([0, 502, 503, 504]);

export const reintentoInterceptor: HttpInterceptorFn = (peticion, siguiente) => {
  if (peticion.method !== 'GET') {
    return siguiente(peticion);
  }
  return siguiente(peticion).pipe(
    retry({
      count: REINTENTOS,
      delay: (error: unknown, intento: number) =>
        error instanceof HttpErrorResponse && ESTADOS_TRANSITORIOS.has(error.status)
          ? timer(ESPERA_BASE_MS * 2 ** (intento - 1))
          : throwError(() => error),
    }),
  );
};
