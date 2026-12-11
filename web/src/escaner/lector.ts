/**
 * Lectura de códigos QR y de barras con la cámara del dispositivo.
 *
 * La librería se carga recién cuando se abre la cámara, así no suma peso a la carga inicial.
 * Se pide la cámara trasera, que es la que apunta al envase o a la máquina.
 */
export type DetenerLectura = () => void

export class CamaraNoDisponible extends Error {}

export async function iniciarLectura(
  video: HTMLVideoElement,
  alDetectar: (codigo: string) => void,
): Promise<DetenerLectura> {
  if (!navigator.mediaDevices?.getUserMedia) {
    throw new CamaraNoDisponible()
  }
  const { BrowserMultiFormatReader } = await import('@zxing/browser')
  const lector = new BrowserMultiFormatReader()
  const controles = await lector.decodeFromConstraints(
    { video: { facingMode: { ideal: 'environment' } }, audio: false },
    video,
    (resultado, _error, controlesActivos) => {
      const texto = resultado?.getText().trim()
      if (!texto) return
      controlesActivos.stop()
      alDetectar(texto)
    },
  )
  return () => controles.stop()
}
