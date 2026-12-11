import { useEffect, useRef, useState } from 'react'
import { CamaraNoDisponible, iniciarLectura } from './lector'

type Props = {
  id: string
  etiqueta: string
  valor: string
  onCambio: (valor: string) => void
  onEscaneado: (codigo: string) => void
  onBuscar?: (codigo: string) => void
  name?: string
  placeholder?: string
  required?: boolean
}

function mensajeDeCamara(error: unknown): string {
  if (error instanceof CamaraNoDisponible) {
    return 'La cámara no está disponible: el navegador no la soporta o la página no se abrió por HTTPS. Ingresá el código a mano.'
  }
  const nombre = error && typeof error === 'object' && 'name' in error ? String(error.name) : ''
  if (nombre === 'NotAllowedError' || nombre === 'SecurityError') {
    return 'No se dio permiso para usar la cámara. Ingresá el código a mano.'
  }
  if (nombre === 'NotFoundError' || nombre === 'OverconstrainedError') {
    return 'No se encontró una cámara en este dispositivo. Ingresá el código a mano.'
  }
  if (nombre === 'NotReadableError') {
    return 'La cámara está siendo usada por otra aplicación. Ingresá el código a mano.'
  }
  return 'No se pudo abrir la cámara. Ingresá el código a mano.'
}

/**
 * Campo de código con lectura por cámara (QR o código de barras) y, si se pasa onBuscar,
 * botón para buscar el código escrito a mano. El ingreso manual queda siempre disponible
 * como alternativa (CU-01, escenario 3a).
 */
export default function CampoCodigo({
  id,
  etiqueta,
  valor,
  onCambio,
  onEscaneado,
  onBuscar,
  name,
  placeholder = 'Código QR o de barras',
  required = true,
}: Props) {
  const [escaneando, setEscaneando] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const video = useRef<HTMLVideoElement>(null)
  const alEscanear = useRef(onEscaneado)
  alEscanear.current = onEscaneado

  useEffect(() => {
    if (!escaneando || !video.current) return
    let detener: (() => void) | null = null
    let vigente = true

    iniciarLectura(video.current, (codigo) => {
      if (!vigente) return
      setEscaneando(false)
      alEscanear.current(codigo)
    })
      .then((detenerLectura) => {
        if (vigente) detener = detenerLectura
        else detenerLectura()
      })
      .catch((falla: unknown) => {
        if (!vigente) return
        setEscaneando(false)
        setError(mensajeDeCamara(falla))
      })

    return () => {
      vigente = false
      detener?.()
    }
  }, [escaneando])

  function alternarCamara() {
    setError(null)
    setEscaneando((actual) => !actual)
  }

  return (
    <div className="campo">
      <label htmlFor={id}>{etiqueta}</label>
      <div className="input-con-boton">
        <input
          type="text"
          id={id}
          name={name}
          placeholder={placeholder}
          value={valor}
          onChange={(evento) => onCambio(evento.target.value)}
          required={required}
        />
        <button
          type="button"
          className="btn-secundario"
          aria-label={escaneando ? `Cerrar cámara: ${etiqueta}` : `Escanear ${etiqueta.toLowerCase()}`}
          onClick={alternarCamara}
        >
          {escaneando ? 'Cerrar' : 'Escanear'}
        </button>
        {onBuscar && (
          <button type="button" className="btn-secundario" onClick={() => onBuscar(valor)}>
            Buscar
          </button>
        )}
      </div>
      {escaneando && (
        <div className="escaner">
          <video ref={video} muted playsInline aria-label="Vista de la cámara" />
          <p className="texto-solo-lectura" role="status">
            Apuntá la cámara al código QR o de barras.
          </p>
        </div>
      )}
      {error && (
        <p className="mensaje-error" role="alert">
          {error}
        </p>
      )}
    </div>
  )
}
