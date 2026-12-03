import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'
import { cerrarSesion, iniciarSesion, type Rol } from '../api/client'
import { requestsA, simularApi } from '../test/api'
import SeguimientoIncidencia from './SeguimientoIncidencia'

const INFORME = 'Se reemplazó el rodamiento y se verificó la presión.'

const EN_REPARACION = {
  id: 'INC-0004',
  estado: 'EN_REPARACION',
  maquina: 'Banda 3',
  descripcion: 'Vibración anormal en el motor',
  creada_en: '2026-12-01T13:00:00Z',
}

const REPORTADA = { ...EN_REPARACION, id: 'INC-0005', estado: 'REPORTADA', descripcion: 'Correa floja' }

function detalle(resumen: typeof EN_REPARACION, extra: Record<string, unknown> = {}) {
  return {
    ...resumen,
    turno: 'manana',
    reportada_por: 'Operario Demo',
    repuestos_usados: [
      {
        repuesto_codigo: 'REP-6204',
        repuesto_nombre: 'Rodamiento 6204',
        cantidad: 2,
        usuario: 'Mantenimiento Demo',
        fecha: '2026-12-01T13:30:00Z',
      },
    ],
    informe: null,
    ...extra,
  }
}

const RESUELTA = detalle(EN_REPARACION, {
  estado: 'RESUELTA',
  informe: { texto: INFORME, resuelta_por: 'Mantenimiento Demo', resuelta_en: '2026-12-01T14:00:00Z' },
})

async function ingresarComo(rol: Rol) {
  simularApi({
    'POST /api/auth/login': {
      body: { access_token: 'token', token_type: 'bearer', expira_en: 28800, usuario: { nombre: `${rol} Demo`, rol } },
    },
  })
  await iniciarSesion(rol.toLowerCase(), 'planta2026')
}

afterEach(() => cerrarSesion())

describe('Seguimiento de incidencias', () => {
  it('resuelve una incidencia en reparación enviando el informe y la saca de las abiertas (CR-02)', async () => {
    await ingresarComo('MANTENIMIENTO')
    let resuelta = false
    simularApi({
      'GET /api/incidencias': () => ({ body: resuelta ? [{ ...EN_REPARACION, estado: 'RESUELTA' }] : [EN_REPARACION] }),
      'GET /api/incidencias/INC-0004': { body: detalle(EN_REPARACION) },
      'POST /api/incidencias/INC-0004/resolucion': () => {
        resuelta = true
        return { body: RESUELTA }
      },
    })

    render(<SeguimientoIncidencia />)
    expect(await screen.findByText('2 × Rodamiento 6204 (REP-6204)')).toBeInTheDocument()

    await userEvent.type(screen.getByLabelText('Informe de resolución'), INFORME)
    await userEvent.click(screen.getByRole('button', { name: 'Resolver incidencia' }))

    expect(
      await screen.findByText('Incidencia INC-0004 resuelta por Mantenimiento Demo. Ya no admite usos de repuestos.'),
    ).toBeInTheDocument()
    const [resolucion] = requestsA('POST /api/incidencias/INC-0004/resolucion')
    expect(await resolucion.json()).toEqual({ informe: INFORME })
    expect(await screen.findByText('No hay incidencias abiertas.')).toBeInTheDocument()
  })

  it('no deja resolver sin un informe que describa el trabajo', async () => {
    await ingresarComo('ENCARGADO')
    simularApi({
      'GET /api/incidencias': { body: [EN_REPARACION] },
      'GET /api/incidencias/INC-0004': { body: detalle(EN_REPARACION) },
    })

    render(<SeguimientoIncidencia />)
    await userEvent.type(await screen.findByLabelText('Informe de resolución'), 'Listo')

    expect(screen.getByRole('button', { name: 'Resolver incidencia' })).toBeDisabled()
  })

  it('muestra el mensaje de la API cuando rechaza el cierre', async () => {
    await ingresarComo('MANTENIMIENTO')
    simularApi({
      'GET /api/incidencias': { body: [EN_REPARACION] },
      'GET /api/incidencias/INC-0004': { body: detalle(EN_REPARACION) },
      'POST /api/incidencias/INC-0004/resolucion': {
        status: 409,
        body: { codigo: 'TRANSICION_INVALIDA', mensaje: 'Solo una incidencia EN_REPARACION se puede resolver.' },
      },
    })

    render(<SeguimientoIncidencia />)
    await userEvent.type(await screen.findByLabelText('Informe de resolución'), INFORME)
    await userEvent.click(screen.getByRole('button', { name: 'Resolver incidencia' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Solo una incidencia EN_REPARACION se puede resolver.')
  })

  it('inicia la reparación de una incidencia reportada', async () => {
    await ingresarComo('MANTENIMIENTO')
    let enReparacion = false
    simularApi({
      'GET /api/incidencias': () => ({ body: [enReparacion ? { ...REPORTADA, estado: 'EN_REPARACION' } : REPORTADA] }),
      'GET /api/incidencias/INC-0005': () => ({
        body: detalle(enReparacion ? { ...REPORTADA, estado: 'EN_REPARACION' } : REPORTADA, { repuestos_usados: [] }),
      }),
      'POST /api/incidencias/INC-0005/reparacion': () => {
        enReparacion = true
        return { body: { id: 'INC-0005', estado: 'EN_REPARACION' } }
      },
    })

    render(<SeguimientoIncidencia />)
    await userEvent.click(await screen.findByRole('button', { name: 'Iniciar reparación' }))

    expect(await screen.findByText('Incidencia INC-0005 en reparación.')).toBeInTheDocument()
    expect(await screen.findByLabelText('Informe de resolución')).toBeInTheDocument()
  })

  it('Gerencia ve la incidencia pero no puede avanzarla', async () => {
    await ingresarComo('CONSULTA')
    simularApi({
      'GET /api/incidencias': { body: [EN_REPARACION] },
      'GET /api/incidencias/INC-0004': { body: detalle(EN_REPARACION) },
    })

    render(<SeguimientoIncidencia />)

    expect(await screen.findByText('Solo Mantenimiento o el Encargado pueden avanzar la incidencia.')).toBeInTheDocument()
    expect(screen.queryByLabelText('Informe de resolución')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Iniciar reparación' })).not.toBeInTheDocument()
  })
})
