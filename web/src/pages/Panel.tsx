import { useEffect, useState } from 'react'
import { api, type Compra, type IncidenciaResumen, type Reserva } from '../api/client'

type Datos = { incidencias: IncidenciaResumen[]; compras: Compra[]; reservas: Reserva[] }

const ETIQUETAS_ESTADO: Record<IncidenciaResumen['estado'], string> = {
  REPORTADA: 'Reportada',
  EN_REPARACION: 'En reparación',
  RESUELTA: 'Resuelta',
}

/** Tablero de consulta para Gerencia: solo lee, no ofrece ninguna acción de escritura. */
export default function Panel() {
  const [datos, setDatos] = useState<Datos | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    Promise.all([
      api.GET('/incidencias'),
      api.GET('/compras', { params: { query: { estado: 'PENDIENTE' } } }),
      api.GET('/reservas'),
    ]).then(([incidencias, compras, reservas]) => {
      if (incidencias.data && compras.data && reservas.data) {
        setDatos({ incidencias: incidencias.data, compras: compras.data, reservas: reservas.data })
      } else {
        setError('No se pudo cargar el panel.')
      }
    })
  }, [])

  if (error) {
    return (
      <section className="vista">
        <div className="mensaje-error" role="alert">
          <p>{error}</p>
        </div>
      </section>
    )
  }

  if (!datos) {
    return (
      <section className="vista">
        <p className="texto-solo-lectura">Cargando panel…</p>
      </section>
    )
  }

  const contar = (estado: IncidenciaResumen['estado']) =>
    datos.incidencias.filter((incidencia) => incidencia.estado === estado).length
  const abiertas = datos.incidencias.filter((incidencia) => incidencia.estado !== 'RESUELTA')

  return (
    <section className="vista">
      <dl className="indicadores">
        <div>
          <dt>Incidencias reportadas</dt>
          <dd>{contar('REPORTADA')}</dd>
        </div>
        <div>
          <dt>En reparación</dt>
          <dd>{contar('EN_REPARACION')}</dd>
        </div>
        <div>
          <dt>Resueltas</dt>
          <dd>{contar('RESUELTA')}</dd>
        </div>
        <div>
          <dt>Compras pendientes</dt>
          <dd>{datos.compras.length}</dd>
        </div>
        <div>
          <dt>Reservas activas</dt>
          <dd>{datos.reservas.length}</dd>
        </div>
      </dl>

      <h2 className="subtitulo">Incidencias abiertas</h2>
      {abiertas.length === 0 ? (
        <p className="texto-solo-lectura">No hay incidencias abiertas.</p>
      ) : (
        <ul className="lista-tarjetas">
          {abiertas.map((incidencia) => (
            <li key={incidencia.id} className="texto-solo-lectura">
              {incidencia.id} · {incidencia.maquina} · {ETIQUETAS_ESTADO[incidencia.estado]} — {incidencia.descripcion}
            </li>
          ))}
        </ul>
      )}

      <h2 className="subtitulo">Compras pendientes</h2>
      {datos.compras.length === 0 ? (
        <p className="texto-solo-lectura">No hay compras pendientes.</p>
      ) : (
        <ul className="lista-tarjetas">
          {datos.compras.map((compra) => (
            <li key={compra.id} className="texto-solo-lectura">
              {compra.id} · {compra.repuesto_nombre} ({compra.repuesto_codigo}) · {compra.cantidad} u.
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
