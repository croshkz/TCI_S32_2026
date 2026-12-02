import { useCallback, useEffect, useState, type FormEvent } from 'react'
import {
  api,
  mensajeDeError,
  usuarioActual,
  type IncidenciaDetalle,
  type IncidenciaResumen,
} from '../api/client'

const ESTADOS_ABIERTOS = new Set(['REPORTADA', 'EN_REPARACION'])
const ROLES_QUE_GESTIONAN = new Set(['MANTENIMIENTO', 'ENCARGADO'])
const INFORME_LARGO_MINIMO = 10

const ETIQUETAS_ESTADO: Record<IncidenciaResumen['estado'], string> = {
  REPORTADA: 'Reportada',
  EN_REPARACION: 'En reparación',
  RESUELTA: 'Resuelta',
}

function formatearFecha(fecha: string) {
  return new Date(fecha).toLocaleString('es-AR', { dateStyle: 'short', timeStyle: 'short' })
}

export default function SeguimientoIncidencia() {
  const puedeGestionar = ROLES_QUE_GESTIONAN.has(usuarioActual()?.rol ?? '')
  const [abiertas, setAbiertas] = useState<IncidenciaResumen[] | null>(null)
  const [codigo, setCodigo] = useState('')
  const [detalle, setDetalle] = useState<IncidenciaDetalle | null>(null)
  const [informe, setInforme] = useState('')
  const [confirmacion, setConfirmacion] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [enviando, setEnviando] = useState(false)

  const cargarAbiertas = useCallback(async (seleccion?: string) => {
    const { data, error } = await api.GET('/incidencias')
    if (!data) {
      setError(mensajeDeError(error, 'No se pudieron cargar las incidencias.'))
      return
    }
    const lista = data.filter((item) => ESTADOS_ABIERTOS.has(item.estado))
    setAbiertas(lista)
    setCodigo(seleccion && lista.some((item) => item.id === seleccion) ? seleccion : (lista[0]?.id ?? ''))
  }, [])

  useEffect(() => {
    cargarAbiertas()
  }, [cargarAbiertas])

  useEffect(() => {
    setDetalle(null)
    setInforme('')
    if (!codigo) return
    let vigente = true
    api.GET('/incidencias/{codigo}', { params: { path: { codigo } } }).then(({ data, error }) => {
      if (!vigente) return
      if (data) setDetalle(data)
      else setError(mensajeDeError(error, 'No se pudo cargar la incidencia.'))
    })
    return () => {
      vigente = false
    }
  }, [codigo])

  async function iniciarReparacion() {
    setEnviando(true)
    setConfirmacion(null)
    setError(null)
    const { data, error } = await api.POST('/incidencias/{codigo}/reparacion', { params: { path: { codigo } } })
    setEnviando(false)
    if (data) {
      setConfirmacion(`Incidencia ${data.id} en reparación.`)
      await cargarAbiertas(data.id)
      const recargada = await api.GET('/incidencias/{codigo}', { params: { path: { codigo: data.id } } })
      if (recargada.data) setDetalle(recargada.data)
    } else {
      setError(mensajeDeError(error, 'No se pudo iniciar la reparación.'))
    }
  }

  async function resolver(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    setEnviando(true)
    setConfirmacion(null)
    setError(null)
    const { data, error } = await api.POST('/incidencias/{codigo}/resolucion', {
      params: { path: { codigo } },
      body: { informe },
    })
    setEnviando(false)
    if (data) {
      setConfirmacion(`Incidencia ${data.id} resuelta por ${data.informe?.resuelta_por}. Ya no admite usos de repuestos.`)
      await cargarAbiertas()
    } else {
      setError(mensajeDeError(error, 'No se pudo resolver la incidencia.'))
    }
  }

  const informeCorto = informe.trim().length < INFORME_LARGO_MINIMO

  return (
    <section className="vista">
      <div className="campo">
        <label htmlFor="seguimiento-incidencia">Incidencia abierta</label>
        {abiertas && abiertas.length === 0 ? (
          <p className="texto-solo-lectura">No hay incidencias abiertas.</p>
        ) : (
          <select
            id="seguimiento-incidencia"
            value={codigo}
            onChange={(evento) => {
              setConfirmacion(null)
              setError(null)
              setCodigo(evento.target.value)
            }}
          >
            {(abiertas ?? []).map((item) => (
              <option key={item.id} value={item.id}>
                {item.id} · {item.maquina} · {ETIQUETAS_ESTADO[item.estado]}
              </option>
            ))}
          </select>
        )}
      </div>

      {detalle && (
        <div className="campo">
          <span className="etiqueta">Datos de la incidencia</span>
          <dl className="datos-solo-lectura">
            <dt>Máquina:</dt><dd>{detalle.maquina}</dd>
            <dt>Problema:</dt><dd>{detalle.descripcion}</dd>
            <dt>Estado:</dt><dd>{ETIQUETAS_ESTADO[detalle.estado]}</dd>
            <dt>Reportada:</dt><dd>{formatearFecha(detalle.creada_en)} · {detalle.reportada_por}</dd>
            <dt>Repuestos usados:</dt>
            <dd>
              {detalle.repuestos_usados.length === 0
                ? 'Ninguno'
                : detalle.repuestos_usados
                    .map((uso) => `${uso.cantidad} × ${uso.repuesto_nombre} (${uso.repuesto_codigo})`)
                    .join(', ')}
            </dd>
          </dl>
        </div>
      )}

      {detalle && puedeGestionar && detalle.estado === 'REPORTADA' && (
        <button type="button" className="btn-principal" disabled={enviando} onClick={iniciarReparacion}>
          {enviando ? 'Enviando…' : 'Iniciar reparación'}
        </button>
      )}

      {detalle && puedeGestionar && detalle.estado === 'EN_REPARACION' && (
        <form onSubmit={resolver}>
          <div className="campo">
            <label htmlFor="informe-resolucion">Informe de resolución</label>
            <textarea
              id="informe-resolucion"
              rows={4}
              placeholder="Qué se hizo para resolver la falla…"
              value={informe}
              onChange={(evento) => setInforme(evento.target.value)}
              maxLength={2000}
              required
            />
          </div>
          <button type="submit" className="btn-principal" disabled={enviando || informeCorto}>
            {enviando ? 'Enviando…' : 'Resolver incidencia'}
          </button>
        </form>
      )}

      {detalle && !puedeGestionar && (
        <p className="texto-solo-lectura">Solo Mantenimiento o el Encargado pueden avanzar la incidencia.</p>
      )}

      {confirmacion && <div className="mensaje-confirmacion" role="status">{confirmacion}</div>}
      {error && (
        <div className="mensaje-error" role="alert">
          <p>{error}</p>
        </div>
      )}
    </section>
  )
}
