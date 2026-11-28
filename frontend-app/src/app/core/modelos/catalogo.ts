export type Proveedor = 'deezer' | 'jamendo';

export interface Pista {
  id_pista: string;
  proveedor: Proveedor;
  titulo: string;
  artista: string;
  album: string;
  portada_url: string;
  duracion: number;
  audio_url: string;
}

export interface ResultadoBusqueda {
  proveedor_usado: Proveedor;
  resultados: Pista[];
}
