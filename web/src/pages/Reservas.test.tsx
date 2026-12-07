import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'
import { cerrarSesion, iniciarSesion, type Rol } from '../api/client'
import { REPUESTO, requestsA, simularApi } from '../test/api'
import Reservas from './Reservas'

const RESERVA = { id: 'RES-0001', repuesto_codigo: 'REP-6204', cantidad: 4, motivo: 'Preventivo Caldera 2', estado: 'ACTIVA' }

async function ingresarComo(rol: Rol) {
  simularApi({
    'POST /api/auth/login': {
      body: { access_token: 'token', token_type: 'bearer', expira_en: 28800, usuario: { nombre: `${rol} Demo`, rol } },
    },
  })
  await iniciarSesion(rol.toLowerCase(), 'planta2026')
}

afterEach(() => cerrarSesion())

describe('Reservas', () => {
  it('muestra las reservas activas', async () => {
    await ingresarComo('MANTENIMIENTO')
    simularApi({ 'GET /api/reservas': { body: [RESERVA] }, 'GET /api/repuestos/REP-6204': { body: REPUESTO } })

    render(<Reservas />)

    expect(await screen.findByText('RES-0001')).toBeInTheDocument()
    expect(screen.getByText('Preventivo Caldera 2')).toBeInTheDocument()
  })

  it('Mantenimiento ejecuta una reserva y ve cómo queda el stock (RN-10)', async () => {
    await ingresarComo('MANTENIMIENTO')
    simularApi({
      'GET /api/reservas': { body: [RESERVA] },
      'GET /api/repuestos/REP-6204': { body: REPUESTO },
      'POST /api/reservas/RES-0001/ejecucion': {
        body: {
          reserva: { ...RESERVA, estado: 'EJECUTADA' },
          stock: { stock_fisico: 8, stock_reservado: 0, stock_disponible: 8 },
          alerta_umbral: false,
        },
      },
    })

    render(<Reservas />)
    await userEvent.click(await screen.findByRole('button', { name: 'Ejecutar RES-0001' }))

    expect(await screen.findByRole('status')).toHaveTextContent('físico 8 · reservado 0 · disponible 8')
    expect(requestsA('POST /api/reservas/RES-0001/ejecucion')).toHaveLength(1)
  })

  it('solo el Encargado ve el botón para liberar', async () => {
    await ingresarComo('MANTENIMIENTO')
    simularApi({ 'GET /api/reservas': { body: [RESERVA] }, 'GET /api/repuestos/REP-6204': { body: REPUESTO } })

    render(<Reservas />)

    expect(await screen.findByRole('button', { name: 'Ejecutar RES-0001' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Liberar RES-0001' })).not.toBeInTheDocument()
  })

  it('Gerencia consulta las reservas pero no puede crear, ejecutar ni liberar', async () => {
    await ingresarComo('CONSULTA')
    simularApi({ 'GET /api/reservas': { body: [RESERVA] }, 'GET /api/repuestos/REP-6204': { body: REPUESTO } })

    render(<Reservas />)

    expect(await screen.findByText('RES-0001')).toBeInTheDocument()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })

  it('muestra el error de la API si la ejecución se rechaza', async () => {
    await ingresarComo('ENCARGADO')
    simularApi({
      'GET /api/reservas': { body: [RESERVA] },
      'GET /api/repuestos/REP-6204': { body: REPUESTO },
      'POST /api/reservas/RES-0001/ejecucion': {
        status: 409,
        body: { codigo: 'RESERVA_NO_ACTIVA', mensaje: 'La reserva RES-0001 ya está EJECUTADA.' },
      },
    })

    render(<Reservas />)
    await userEvent.click(await screen.findByRole('button', { name: 'Ejecutar RES-0001' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('ya está EJECUTADA')
  })
})
