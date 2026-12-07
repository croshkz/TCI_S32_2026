import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { simularApi } from '../test/api'
import Panel from './Panel'

const INCIDENCIAS = [
  { id: 'INC-0001', estado: 'REPORTADA', maquina: 'Caldera 2', descripcion: 'Pierde presión', creada_en: '2026-12-01T10:00:00Z' },
  { id: 'INC-0002', estado: 'EN_REPARACION', maquina: 'Banda 3', descripcion: 'Vibra', creada_en: '2026-12-01T11:00:00Z' },
  { id: 'INC-0003', estado: 'RESUELTA', maquina: 'Fraccionador 1', descripcion: 'Ruido', creada_en: '2026-12-01T12:00:00Z' },
]

const COMPRA = {
  id: 'CMP-0001',
  repuesto_codigo: 'REP-6204',
  repuesto_nombre: 'Rodamiento 6204',
  cantidad: 10,
  motivo: null,
  estado: 'PENDIENTE',
  solicitada_por: 'Mantenimiento Demo',
  creada_en: '2026-12-01T12:00:00Z',
  recibida_por: null,
  recibida_en: null,
}

function indicador(nombre: string) {
  return screen.getByText(nombre, { selector: 'dt' }).nextElementSibling
}

describe('Panel de Gerencia', () => {
  it('resume incidencias por estado, compras pendientes y reservas activas', async () => {
    simularApi({
      'GET /api/incidencias': { body: INCIDENCIAS },
      'GET /api/compras': { body: [COMPRA] },
      'GET /api/reservas': { body: [] },
    })

    render(<Panel />)

    expect(await screen.findByText('Incidencias reportadas')).toBeInTheDocument()
    expect(indicador('Incidencias reportadas')).toHaveTextContent('1')
    expect(indicador('En reparación')).toHaveTextContent('1')
    expect(indicador('Resueltas')).toHaveTextContent('1')
    expect(indicador('Compras pendientes')).toHaveTextContent('1')
    expect(indicador('Reservas activas')).toHaveTextContent('0')
  })

  it('lista solo las incidencias abiertas y no ofrece acciones de escritura', async () => {
    simularApi({
      'GET /api/incidencias': { body: INCIDENCIAS },
      'GET /api/compras': { body: [COMPRA] },
      'GET /api/reservas': { body: [] },
    })

    render(<Panel />)

    expect(await screen.findByText(/INC-0001 · Caldera 2/)).toBeInTheDocument()
    expect(screen.queryByText(/INC-0003 · Fraccionador 1/)).not.toBeInTheDocument()
    expect(screen.getByText(/CMP-0001 · Rodamiento 6204/)).toBeInTheDocument()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })

  it('avisa si no se pudo cargar', async () => {
    simularApi({ 'GET /api/incidencias': { status: 500, body: {} } })

    render(<Panel />)

    expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo cargar el panel.')
  })
})
