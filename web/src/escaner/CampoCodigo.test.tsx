import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import CampoCodigo from './CampoCodigo'
import { CamaraNoDisponible, iniciarLectura } from './lector'

vi.mock('./lector', async (original) => ({
  ...(await original<typeof import('./lector')>()),
  iniciarLectura: vi.fn(),
}))

const detener = vi.fn()

/** Simula la cámara: devuelve una función que "muestra" un código frente al lector. */
function simularCamara() {
  let alDetectar: ((codigo: string) => void) | null = null
  vi.mocked(iniciarLectura).mockImplementation(async (_video, callback) => {
    alDetectar = callback
    return detener
  })
  return (codigo: string) => act(() => alDetectar?.(codigo))
}

function Campo({ onEscaneado = vi.fn(), onBuscar }: { onEscaneado?: (c: string) => void; onBuscar?: (c: string) => void }) {
  const [valor, setValor] = useState('')
  return (
    <CampoCodigo
      id="codigo"
      etiqueta="Código del repuesto"
      valor={valor}
      onCambio={setValor}
      onBuscar={onBuscar}
      onEscaneado={(codigo) => {
        setValor(codigo)
        onEscaneado(codigo)
      }}
    />
  )
}

afterEach(() => {
  vi.mocked(iniciarLectura).mockReset()
  detener.mockReset()
})

describe('CampoCodigo', () => {
  it('lee el código con la cámara, lo carga en el campo y cierra la cámara', async () => {
    const mostrar = simularCamara()
    const onEscaneado = vi.fn()
    render(<Campo onEscaneado={onEscaneado} />)

    await userEvent.click(screen.getByRole('button', { name: 'Escanear código del repuesto' }))
    expect(screen.getByLabelText('Vista de la cámara')).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Apuntá la cámara')

    await vi.waitFor(() => expect(iniciarLectura).toHaveBeenCalled())
    mostrar('REP-6204')

    expect(await screen.findByLabelText('Código del repuesto')).toHaveValue('REP-6204')
    expect(onEscaneado).toHaveBeenCalledWith('REP-6204')
    expect(screen.queryByLabelText('Vista de la cámara')).not.toBeInTheDocument()
  })

  it('cerrar la cámara detiene la lectura sin cambiar el campo', async () => {
    simularCamara()
    const onEscaneado = vi.fn()
    render(<Campo onEscaneado={onEscaneado} />)

    await userEvent.click(screen.getByRole('button', { name: 'Escanear código del repuesto' }))
    await vi.waitFor(() => expect(iniciarLectura).toHaveBeenCalled())
    await userEvent.click(screen.getByRole('button', { name: 'Cerrar cámara: Código del repuesto' }))

    expect(detener).toHaveBeenCalled()
    expect(onEscaneado).not.toHaveBeenCalled()
    expect(screen.queryByLabelText('Vista de la cámara')).not.toBeInTheDocument()
  })

  it.each([
    [new CamaraNoDisponible(), 'la página no se abrió por HTTPS'],
    [new DOMException('denegado', 'NotAllowedError'), 'No se dio permiso para usar la cámara'],
    [new DOMException('sin cámara', 'NotFoundError'), 'No se encontró una cámara'],
  ])('si la cámara falla avisa y deja el ingreso manual (%s)', async (falla, mensaje) => {
    vi.mocked(iniciarLectura).mockRejectedValue(falla)
    render(<Campo />)

    await userEvent.click(screen.getByRole('button', { name: 'Escanear código del repuesto' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(mensaje)
    expect(screen.queryByLabelText('Vista de la cámara')).not.toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Código del repuesto'), 'REP-0100')
    expect(screen.getByLabelText('Código del repuesto')).toHaveValue('REP-0100')
  })

  it('el código escrito a mano se busca con el botón Buscar', async () => {
    const onBuscar = vi.fn()
    render(<Campo onBuscar={onBuscar} />)

    await userEvent.type(screen.getByLabelText('Código del repuesto'), 'REP-0100')
    await userEvent.click(screen.getByRole('button', { name: 'Buscar' }))

    expect(onBuscar).toHaveBeenCalledWith('REP-0100')
  })
})
