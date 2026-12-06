import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { api, mensajeDeError, type Compra } from '../api/client'
import { useRepuesto } from '../api/useRepuesto'

const CODIGO_INICIAL = 'REP-6204'

export default function CargarStock() {
  const [codigo, setCodigo] = useState(CODIGO_INICIAL)
  const { repuesto, setRepuesto, error: errorRepuesto, buscar } = useRepuesto(CODIGO_INICIAL)
  const [ubicaciones, setUbicaciones] = useState<string[]>([])
  const [pendientes, setPendientes] = useState<Compra[]>([])
  const [compraId, setCompraId] = useState('')
  const [cantidad, setCantidad] = useState(1)
  const [confirmacion, setConfirmacion] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [enviando, setEnviando] = useState(false)
  const [lote, setLote] = useState('')

  const cargarPendientes = useCallback(async (codigoRepuesto: string) => {
    const { data } = await api.GET('/compras', { params: { query: { estado: 'PENDIENTE' } } })
    if (data) {
      setPendientes(data.filter((c) => c.repuesto_codigo === codigoRepuesto))
    }
  }, [])

  useEffect(() => {
    api.GET('/ubicaciones').then(({ data }) => {
      if (data) setUbicaciones(data)
    })
  }, [])

  useEffect(() => {
    setCompraId('')
    if (repuesto) {
      cargarPendientes(repuesto.codigo)
    } else {
      setPendientes([])
    }
  }, [repuesto, cargarPendientes])

  function seleccionarCompra(id: string) {
    setCompraId(id)
    const encontrada = pendientes.find((c) => c.id === id)
    if (encontrada) {
      setCantidad(encontrada.cantidad)
    }
  }

  async function cargar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    if (!repuesto) return

    const formulario = evento.currentTarget
    const datos = new FormData(formulario)
    if (compraId) {
      datos.set('compra_id', compraId)
    } else {
      datos.delete('compra_id')
    }

    setEnviando(true)
    setConfirmacion(null)
    setError(null)

    const { data, error } = await api.POST('/repuestos/{codigo}/recepciones', {
      params: { path: { codigo: repuesto.codigo } },
      body: {
        lote: String(datos.get('lote')),
        cantidad: Number(datos.get('cantidad')),
        ubicacion: String(datos.get('ubicacion')),
        ...(compraId ? { compra_id: compraId } : {}),
      },
      bodySerializer: () => datos,
    })

    setEnviando(false)
    if (data) {
      const detalleCompra = compraId ? ` (compra ${compraId} recibida)` : ''
      setConfirmacion(`Stock cargado${detalleCompra}. Stock resultante: ${data.stock_disponible}`)
      setRepuesto({ ...repuesto, stock_disponible: data.stock_disponible })
      formulario.reset()
      setLote('')
      setCantidad(1)
      setCompraId('')
      await cargarPendientes(repuesto.codigo)
    } else {
      setError(mensajeDeError(error, 'No se pudo cargar el stock.'))
    }
  }

  return (
    <section className="vista">
      <form onSubmit={cargar}>
        <div className="campo">
          <label htmlFor="stock-codigo-repuesto">Código del repuesto</label>
          <div className="input-con-boton">
            <input
              type="text"
              id="stock-codigo-repuesto"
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
              <dt>Stock actual:</dt><dd>{repuesto.stock_disponible}</dd>
              <dt>Stock mínimo:</dt><dd>{repuesto.umbral_minimo}</dd>
            </dl>
          ) : (
            <p className="texto-solo-lectura">{errorRepuesto ?? 'Cargando…'}</p>
          )}
        </div>

        {repuesto && pendientes.length > 0 && (
          <div className="campo">
            <label htmlFor="compra-pendiente">Compra pendiente asociada (opcional)</label>
            <select
              id="compra-pendiente"
              value={compraId}
              onChange={(evento) => seleccionarCompra(evento.target.value)}
            >
              <option value="">Sin compra asociada</option>
              {pendientes.map((compra) => (
                <option key={compra.id} value={compra.id}>
                  {compra.id} · {compra.cantidad} u.{compra.motivo ? ` · ${compra.motivo}` : ''}
                </option>
              ))}
            </select>
          </div>
        )}

        <div className="campo">
          <label htmlFor="lote">Lote</label>
          <input
            type="text"
            id="lote"
            name="lote"
            placeholder="Ej: L-2026-045"
            value={lote}
            onChange={(evento) => setLote(evento.target.value)}
            required
          />
        </div>

        <div className="campo">
          <label htmlFor="stock-cantidad">Cantidad recibida</label>
          <input
            type="number"
            id="stock-cantidad"
            name="cantidad"
            min={1}
            value={cantidad}
            onChange={(evento) => setCantidad(Number(evento.target.value))}
            required
          />
        </div>

        <div className="campo">
          <label htmlFor="ubicacion">Ubicación en depósito</label>
          <select id="ubicacion" name="ubicacion" required>
            {ubicaciones.map((ubicacion) => (
              <option key={ubicacion} value={ubicacion}>
                {ubicacion}
              </option>
            ))}
          </select>
        </div>

        <div className="campo">
          <label htmlFor="remito">Remito</label>
          <input type="file" id="remito" name="remito" accept="image/*,application/pdf" />
        </div>

        <button type="submit" className="btn-principal" disabled={enviando || !repuesto || lote.trim() === ''}>
          {enviando ? 'Cargando…' : 'Cargar stock'}
        </button>
      </form>

      {confirmacion && <div className="mensaje-confirmacion" role="status">{confirmacion}</div>}
      {error && (
        <div className="mensaje-error" role="alert">
          <p>{error}</p>
        </div>
      )}
    </section>
  )
}