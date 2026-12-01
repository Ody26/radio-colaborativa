export function formatearDuracion(segundos: number): string {
  const enteros = Math.max(Math.floor(segundos), 0);
  return `${Math.floor(enteros / 60)}:${String(enteros % 60).padStart(2, '0')}`;
}

export function limitar(valor: number, minimo: number, maximo: number): number {
  return Math.min(Math.max(valor, minimo), maximo);
}
