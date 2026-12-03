import { DestroyRef, Injectable, inject, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class RedService {
  readonly enLinea = signal(navigator.onLine);

  constructor() {
    const alConectar = () => this.enLinea.set(true);
    const alDesconectar = () => this.enLinea.set(false);
    window.addEventListener('online', alConectar);
    window.addEventListener('offline', alDesconectar);
    inject(DestroyRef).onDestroy(() => {
      window.removeEventListener('online', alConectar);
      window.removeEventListener('offline', alDesconectar);
    });
  }
}
