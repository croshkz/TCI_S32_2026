import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { api, mensajeDeError, usuarioActual, type OperacionReserva, type Reserva } from '../api/client'
import { useRepuesto } from '../api/useRepuesto'

const CODIGO_INICIAL = 'REP-6204'
const ROLES_QUE_OPERAN = new Set(['MANTENIMIENTO', 'ENCARGADO'])

export default function Reservas() {
  const rol = usuarioActual()?.rol ?? ''
  const puedeOperar = ROLES_QUE_OPERAN.has(rol)
  const puedeLiberar = rol === 'ENCARGADO'

  const [codigo, setCodigo] = useState(CODIGO_INICIAL)
  const { repuesto, error: errorRepuesto, buscar } = useRepuesto(CODIGO_INICIAL)
  const [cantidad, setCantidad] = useState(1)
  const [motivo, setMotivo] = useState('')
  const [reservas, setReservas] = useState<Reserva[] | null>(null)
  const [resultado, setResultado] = useState<{ mensaje: string; operacion: OperacionReserva } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [enviando, setEnviando] = useState(false)

  const cargarReservas = useCallback(async () => {
    const { data, error } = await api.GET('/reservas')
    if (data) setReservas(data)
    else setError(mensajeDeError(error, 'No se pudieron cargar las reservas.'))
  }, [])

  useEffect(() => {
    cargarReservas()
  }, [cargarReservas])

  async function despuesDeOperar(data: OperacionReserva | undefined, falla: unknown, mensaje: string, porDefecto: string) {
    setEnviando(false)
    if (data) {
      setResultado({ mensaje, operacion: data })
      await cargarReservas()
      buscar(data.reserva.repuesto_codigo)
    } else {
      setError(mensajeDeError(falla, porDefecto))
    }
  }

  function empezar() {
    setEnviando(true)
    setResultado(null)
    setError(null)
  }

  async function reservar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    if (!repuesto) return
    empezar()
    const { data, error } = await api.POST('/reservas', {
      body: { repuesto_codigo: repuesto.codigo, cantidad, motivo: motivo.trim() },
    })
    if (data) {
      setCantidad(1)
      setMotivo('')
    }
    await despuesDeOperar(data, error, `Reserva ${data?.reserva.id} creada.`, 'No se pudo crear la reserva.')
  }

  async function ejecutar(reserva: Reserva) {
    empezar()
    const { data, error } = await api.POST('/reservas/{codigo}/ejecucion', {
      params: { path: { codigo: reserva.id } },
    })
    await despuesDeOperar(
      data,
      error,
      `Reserva ${reserva.id} ejecutada: se descontaron ${reserva.cantidad} u. del stock físico (RN-10).`,
      'No se pudo ejecutar la reserva.',
    )
  }

  async function liberar(reserva: Reserva) {
    empezar()
    const { data, error } = await api.POST('/reservas/{codigo}/liberacion', {
      params: { path: { codigo: reserva.id } },
    })
    await despuesDeOperar(
      data,
      error,
      `Reserva ${reserva.id} liberada: ${reserva.cantidad} u. vuelven a estar disponibles.`,
      'No se pudo liberar la reserva.',
    )
  }

  return (
    <section className="vista">
      {puedeOperar ? (
        <form onSubmit={reservar}>
          <div className="campo">
            <label htmlFor="reserva-codigo-repuesto">Código del repuesto</label>
            <div className="input-con-boton">
              <input
                type="text"
                id="reserva-codigo-repuesto"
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
            <span className="etiqueta">Stock del repuesto</span>
            {repuesto ? (
              <dl className="datos-solo-lectura">
                <dt>Nombre:</dt><dd>{repuesto.nombre}</dd>
                <dt>Stock físico:</dt><dd>{repuesto.stock_fisico}</dd>
                <dt>Stock reservado:</dt><dd>{repuesto.stock_reservado}</dd>
                <dt>Stock disponible:</dt><dd>{repuesto.stock_disponible}</dd>
              </dl>
            ) : (
              <p className="texto-solo-lectura">{errorRepuesto ?? 'Cargando…'}</p>
            )}
          </div>

          <div className="campo">
            <label htmlFor="reserva-cantidad">Cantidad a reservar</label>
            <input
              type="number"
              id="reserva-cantidad"
              min={1}
              value={cantidad}
              onChange={(evento) => setCantidad(Number(evento.target.value))}
              required
            />
          </div>

          <div className="campo">
            <label htmlFor="reserva-motivo">Motivo (mantenimiento preventivo)</label>
            <input
              type="text"
              id="reserva-motivo"
              placeholder="Ej: Preventivo mensual Caldera 2"
              value={motivo}
              onChange={(evento) => setMotivo(evento.target.value)}
              required
            />
          </div>

          <button
            type="submit"
            className="btn-principal"
            disabled={enviando || !repuesto || cantidad < 1 || motivo.trim() === ''}
          >
            {enviando ? 'Reservando…' : 'Reservar'}
          </button>
        </form>
      ) : (
        <p className="texto-solo-lectura">Solo Mantenimiento o el Encargado pueden crear o ejecutar reservas.</p>
      )}

      {resultado && (
        <div className="mensaje-confirmacion" role="status">
          <p>{resultado.mensaje}</p>
          <p>
            {resultado.operacion.reserva.repuesto_codigo}: físico {resultado.operacion.stock.stock_fisico} · reservado{' '}
            {resultado.operacion.stock.stock_reservado} · disponible {resultado.operacion.stock.stock_disponible}
          </p>
          {resultado.operacion.alerta_umbral && <p>El disponible quedó en el mínimo o por debajo.</p>}
        </div>
      )}
      {error && (
        <div className="mensaje-error" role="alert">
          <p>{error}</p>
        </div>
      )}

      <h2 className="subtitulo">Reservas activas</h2>
      {reservas === null ? (
        <p className="texto-solo-lectura">Cargando reservas…</p>
      ) : reservas.length === 0 ? (
        <p className="texto-solo-lectura">No hay reservas activas.</p>
      ) : (
        <ul className="lista-tarjetas">
          {reservas.map((reserva) => (
            <li key={reserva.id}>
              <dl className="datos-solo-lectura">
                <dt>Código:</dt><dd>{reserva.id}</dd>
                <dt>Repuesto:</dt><dd>{reserva.repuesto_codigo}</dd>
                <dt>Cantidad:</dt><dd>{reserva.cantidad}</dd>
                <dt>Motivo:</dt><dd>{reserva.motivo}</dd>
              </dl>
              {puedeOperar && (
                <div className="acciones">
                  <button type="button" className="btn-principal" disabled={enviando} onClick={() => ejecutar(reserva)}>
                    Ejecutar {reserva.id}
                  </button>
                  {puedeLiberar && (
                    <button
                      type="button"
                      className="btn-secundario"
                      disabled={enviando}
                      onClick={() => liberar(reserva)}
                    >
                      Liberar {reserva.id}
                    </button>
                  )}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
