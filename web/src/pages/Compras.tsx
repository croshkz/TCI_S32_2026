import { useCallback, useEffect, useState, type FormEvent } from 'react'
import {
  api,
  mensajeDeError,
  usuarioActual,
  type Compra,
  type EstadoCompra,
} from '../api/client'
import { useRepuesto } from '../api/useRepuesto'

const CODIGO_INICIAL = 'REP-6204'
const ROLES_QUE_SOLICITAN = new Set(['MANTENIMIENTO', 'ENCARGADO'])

const ETIQUETAS_ESTADO: Record<EstadoCompra, string> = {
  PENDIENTE: 'Pendiente',
  RECIBIDA: 'Recibida',
}

function formatearFecha(fecha: string) {
  return new Date(fecha).toLocaleString('es-AR', { dateStyle: 'short', timeStyle: 'short' })
}

export default function Compras() {
  const puedeSolicitar = ROLES_QUE_SOLICITAN.has(usuarioActual()?.rol ?? '')
  const [codigo, setCodigo] = useState(CODIGO_INICIAL)
  const { repuesto, error: errorRepuesto, buscar } = useRepuesto(CODIGO_INICIAL)
  const [cantidad, setCantidad] = useState(1)
  const [motivo, setMotivo] = useState('')
  const [filtro, setFiltro] = useState<'TODAS' | EstadoCompra>('PENDIENTE')
  const [compras, setCompras] = useState<Compra[] | null>(null)
  const [confirmacion, setConfirmacion] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [enviando, setEnviando] = useState(false)

  const cargarCompras = useCallback(async (estadoFiltro: 'TODAS' | EstadoCompra) => {
    const { data, error } = await api.GET('/compras', {
      params: { query: estadoFiltro === 'TODAS' ? {} : { estado: estadoFiltro } },
    })
    if (data) {
      setCompras(data)
    } else {
      setError(mensajeDeError(error, 'No se pudieron cargar las compras.'))
    }
  }, [])

  useEffect(() => {
    cargarCompras(filtro)
  }, [cargarCompras, filtro])

  async function solicitar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    if (!repuesto) return

    setEnviando(true)
    setConfirmacion(null)
    setError(null)

    const { data, error } = await api.POST('/compras', {
      body: {
        repuesto_codigo: repuesto.codigo,
        cantidad,
        motivo: motivo.trim() === '' ? null : motivo.trim(),
      },
    })

    setEnviando(false)
    if (data) {
      setConfirmacion(`Solicitud ${data.id} registrada para ${data.repuesto_nombre} (${data.cantidad} u.).`)
      setCantidad(1)
      setMotivo('')
      await cargarCompras(filtro)
    } else {
      setError(mensajeDeError(error, 'No se pudo registrar la solicitud de compra.'))
    }
  }

  return (
    <section className="vista">
      {puedeSolicitar ? (
        <form onSubmit={solicitar}>
          <div className="campo">
            <label htmlFor="compra-codigo-repuesto">Código del repuesto</label>
            <div className="input-con-boton">
              <input
                type="text"
                id="compra-codigo-repuesto"
                placeholder="Código QR o de barras"
                value={codigo}
                onChange={(evento) => setCodigo(evento.target.value)}
                required
              />
              <button type="button" className="btn-secundario" onClick={() => buscar(codigo)}>
                Buscar
              </button>
            </div>
          </div>

          <div className="campo">
            <span className="etiqueta">Datos del repuesto</span>
            {repuesto ? (
              <dl className="datos-solo-lectura">
                <dt>Nombre:</dt><dd>{repuesto.nombre}</dd>
                <dt>Stock disponible:</dt><dd>{repuesto.stock_disponible}</dd>
                <dt>Stock mínimo:</dt><dd>{repuesto.umbral_minimo}</dd>
              </dl>
            ) : (
              <p className="texto-solo-lectura">{errorRepuesto ?? 'Cargando…'}</p>
            )}
          </div>

          <div className="campo">
            <label htmlFor="compra-cantidad">Cantidad a solicitar</label>
            <input
              type="number"
              id="compra-cantidad"
              min={1}
              value={cantidad}
              onChange={(evento) => setCantidad(Number(evento.target.value))}
              required
            />
          </div>

          <div className="campo">
            <label htmlFor="compra-motivo">Motivo (opcional)</label>
            <input
              type="text"
              id="compra-motivo"
              placeholder="Ej: Reposición preventivo caldera"
              maxLength={500}
              value={motivo}
              onChange={(evento) => setMotivo(evento.target.value)}
            />
          </div>

          <button type="submit" className="btn-principal" disabled={enviando || !repuesto || cantidad < 1}>
            {enviando ? 'Solicitando…' : 'Solicitar compra'}
          </button>
        </form>
      ) : (
        <p className="texto-solo-lectura">Solo Mantenimiento o el Encargado pueden solicitar compras.</p>
      )}

      {confirmacion && <div className="mensaje-confirmacion" role="status">{confirmacion}</div>}
      {error && (
        <div className="mensaje-error" role="alert">
          <p>{error}</p>
        </div>
      )}

      <div className="campo" style={{ marginTop: '20px' }}>
        <label htmlFor="filtro-estado-compras">Solicitudes de compra</label>
        <select
          id="filtro-estado-compras"
          value={filtro}
          onChange={(evento) => setFiltro(evento.target.value as 'TODAS' | EstadoCompra)}
        >
          <option value="PENDIENTE">Pendientes</option>
          <option value="RECIBIDA">Recibidas</option>
          <option value="TODAS">Todas</option>
        </select>
      </div>

      {compras === null ? (
        <p className="texto-solo-lectura" style={{ marginTop: '8px' }}>Cargando solicitudes…</p>
      ) : compras.length === 0 ? (
        <p className="texto-solo-lectura" style={{ marginTop: '8px' }}>No hay solicitudes para el filtro seleccionado.</p>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px', marginTop: '12px' }}>
          {compras.map((compra) => (
            <dl key={compra.id} className="datos-solo-lectura">
              <dt>Código:</dt><dd>{compra.id} · {ETIQUETAS_ESTADO[compra.estado]}</dd>
              <dt>Repuesto:</dt><dd>{compra.repuesto_nombre} ({compra.repuesto_codigo})</dd>
              <dt>Cantidad:</dt><dd>{compra.cantidad}</dd>
              {compra.motivo && (
                <>
                  <dt>Motivo:</dt><dd>{compra.motivo}</dd>
                </>
              )}
              <dt>Solicitada:</dt><dd>{formatearFecha(compra.creada_en)} · {compra.solicitada_por}</dd>
              {compra.recibida_en && (
                <>
                  <dt>Recibida:</dt><dd>{formatearFecha(compra.recibida_en)} · {compra.recibida_por}</dd>
                </>
              )}
            </dl>
          ))}
        </div>
      )}
    </section>
  )
}