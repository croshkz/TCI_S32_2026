import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'
import { cerrarSesion, iniciarSesion, type Maquina, type Rol } from '../api/client'
import { REPUESTO, requestsA, simularApi } from '../test/api'
import Maquinas from './Maquinas'

const CALDERA: Maquina = { codigo: 'MAQ-0001', nombre: 'Caldera 2', tipo: 'caldera', repuestos: [] }

const ENVASADORA: Maquina = {
  codigo: 'MAQ-0004',
  nombre: 'Envasadora 1',
  tipo: 'envasadora',
  repuestos: [
    {
      repuesto_codigo: 'REP-6204',
      repuesto_nombre: 'Rodamiento 6204',
      cantidad: 15,
      stock_disponible: 12,
      faltante: 3,
    },
  ],
}

async function ingresarComo(rol: Rol) {
  simularApi({
    'POST /api/auth/login': {
      body: { access_token: 'token', token_type: 'bearer', expira_en: 28800, usuario: { nombre: `${rol} Demo`, rol } },
    },
  })
  await iniciarSesion(rol.toLowerCase(), 'planta2026')
}

async function completarDatos() {
  await userEvent.type(screen.getByLabelText('Código de la máquina'), 'MAQ-0004')
  await userEvent.type(screen.getByLabelText('Nombre'), 'Envasadora 1')
  await userEvent.type(screen.getByLabelText('Tipo'), 'envasadora')
}

async function agregarRepuesto(codigo: string, cantidad: number) {
  await userEvent.type(screen.getByLabelText('Repuesto a mantener en stock'), codigo)
  const campoCantidad = screen.getByLabelText('Cantidad a mantener')
  await userEvent.clear(campoCantidad)
  await userEvent.type(campoCantidad, String(cantidad))
  await userEvent.click(screen.getByRole('button', { name: 'Agregar a la lista' }))
}

afterEach(() => cerrarSesion())

describe('Máquinas', () => {
  it('muestra las máquinas registradas con su lista de repuestos', async () => {
    await ingresarComo('CONSULTA')
    simularApi({ 'GET /api/maquinas': { body: [CALDERA, ENVASADORA] } })

    render(<Maquinas />)

    expect(await screen.findByText('Envasadora 1')).toBeInTheDocument()
    expect(screen.getByText('Sin lista cargada')).toBeInTheDocument()
    expect(screen.getByText(/mantener 15, disponible 12, faltan 3/)).toBeInTheDocument()
  })

  it('el Encargado registra una máquina con su lista (RN-07)', async () => {
    await ingresarComo('ENCARGADO')
    let registradas = [CALDERA]
    simularApi({
      'GET /api/maquinas': () => ({ body: registradas }),
      'GET /api/repuestos/REP-6204': { body: REPUESTO },
      'POST /api/maquinas': () => {
        registradas = [CALDERA, ENVASADORA]
        return { status: 201, body: ENVASADORA }
      },
    })

    render(<Maquinas />)
    await completarDatos()
    const registrar = screen.getByRole('button', { name: 'Registrar máquina' })
    expect(registrar).toBeDisabled()

    await agregarRepuesto('REP-6204', 15)
    expect(await screen.findByText('Rodamiento 6204 (REP-6204)')).toBeInTheDocument()
    await userEvent.click(registrar)

    const confirmacion = await screen.findByRole('status')
    expect(confirmacion).toHaveTextContent('Máquina MAQ-0004 (Envasadora 1) registrada con 1 repuestos')
    expect(confirmacion).toHaveTextContent('REP-6204 (faltan 3)')
    expect(await screen.findByText('Envasadora 1')).toBeInTheDocument()

    const [request] = requestsA('POST /api/maquinas')
    expect(await request.json()).toEqual({
      codigo: 'MAQ-0004',
      nombre: 'Envasadora 1',
      tipo: 'envasadora',
      repuestos: [{ repuesto_codigo: 'REP-6204', cantidad: 15 }],
    })
  })

  it('no agrega a la lista un repuesto inexistente ni uno repetido', async () => {
    await ingresarComo('ENCARGADO')
    simularApi({
      'GET /api/maquinas': { body: [] },
      'GET /api/repuestos/REP-6204': { body: REPUESTO },
      'GET /api/repuestos/REP-9999': {
        status: 404,
        body: { codigo: 'NO_ENCONTRADO', mensaje: 'No existe un repuesto con código REP-9999.' },
      },
    })

    render(<Maquinas />)
    await agregarRepuesto('REP-9999', 1)
    expect(await screen.findByRole('alert')).toHaveTextContent('No existe un repuesto con código REP-9999.')

    await userEvent.clear(screen.getByLabelText('Repuesto a mantener en stock'))
    await agregarRepuesto('REP-6204', 2)
    await agregarRepuesto('REP-6204', 1)
    expect(await screen.findByRole('alert')).toHaveTextContent('El repuesto REP-6204 ya está en la lista.')
    expect(screen.getAllByRole('button', { name: 'Quitar REP-6204' })).toHaveLength(1)
  })

  it('muestra el rechazo de la API si el código ya existe', async () => {
    await ingresarComo('ENCARGADO')
    simularApi({
      'GET /api/maquinas': { body: [CALDERA] },
      'GET /api/repuestos/REP-6204': { body: REPUESTO },
      'POST /api/maquinas': {
        status: 409,
        body: { codigo: 'MAQUINA_DUPLICADA', mensaje: 'Ya existe una máquina con código MAQ-0004.' },
      },
    })

    render(<Maquinas />)
    await completarDatos()
    await agregarRepuesto('REP-6204', 2)
    await userEvent.click(await screen.findByRole('button', { name: 'Registrar máquina' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Ya existe una máquina con código MAQ-0004.')
  })

  it.each(['MANTENIMIENTO', 'OPERARIO', 'CONSULTA'] as const)('%s consulta las máquinas pero no las da de alta', async (rol) => {
    await ingresarComo(rol)
    simularApi({ 'GET /api/maquinas': { body: [CALDERA] } })

    render(<Maquinas />)

    expect(await screen.findByText('Caldera 2')).toBeInTheDocument()
    expect(screen.getByText('Solo el Encargado puede dar de alta máquinas.')).toBeInTheDocument()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })
})
