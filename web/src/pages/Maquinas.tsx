import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { api, mensajeDeError, usuarioActual, type Maquina } from '../api/client'

type LineaLista = { codigo: string; nombre: string; cantidad: number }

function resumenDeFaltantes(maquina: Maquina) {
  const conFaltante = maquina.repuestos.filter((linea) => linea.faltante > 0)
  if (conFaltante.length === 0) return 'El stock disponible cubre toda la lista.'
  const detalle = conFaltante.map((linea) => `${linea.repuesto_codigo} (faltan ${linea.faltante})`).join(', ')
  return `Sin stock suficiente para: ${detalle}.`
}

export default function Maquinas() {
  const puedeRegistrar = usuarioActual()?.rol === 'ENCARGADO'

  const [codigo, setCodigo] = useState('')
  const [nombre, setNombre] = useState('')
  const [tipo, setTipo] = useState('')
  const [lista, setLista] = useState<LineaLista[]>([])
  const [codigoRepuesto, setCodigoRepuesto] = useState('')
  const [cantidadRepuesto, setCantidadRepuesto] = useState(1)
  const [errorLista, setErrorLista] = useState<string | null>(null)
  const [agregando, setAgregando] = useState(false)

  const [maquinas, setMaquinas] = useState<Maquina[] | null>(null)
  const [confirmacion, setConfirmacion] = useState<{ mensaje: string; detalle: string } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [enviando, setEnviando] = useState(false)

  const incompleto = codigo.trim() === '' || nombre.trim() === '' || tipo.trim() === '' || lista.length === 0

  const cargarMaquinas = useCallback(async () => {
    const { data, error } = await api.GET('/maquinas')
    if (data) setMaquinas(data)
    else setError(mensajeDeError(error, 'No se pudieron cargar las máquinas.'))
  }, [])

  useEffect(() => {
    cargarMaquinas()
  }, [cargarMaquinas])

  async function agregarALista() {
    const buscado = codigoRepuesto.trim()
    setErrorLista(null)
    if (buscado === '' || cantidadRepuesto < 1) return
    if (lista.some((linea) => linea.codigo === buscado)) {
      setErrorLista(`El repuesto ${buscado} ya está en la lista.`)
      return
    }

    setAgregando(true)
    const { data, error } = await api.GET('/repuestos/{codigo}', { params: { path: { codigo: buscado } } })
    setAgregando(false)
    if (data) {
      setLista((actual) => [...actual, { codigo: data.codigo, nombre: data.nombre, cantidad: cantidadRepuesto }])
      setCodigoRepuesto('')
      setCantidadRepuesto(1)
    } else {
      setErrorLista(mensajeDeError(error, 'No se pudo obtener el repuesto.'))
    }
  }

  function quitarDeLista(codigoAQuitar: string) {
    setLista((actual) => actual.filter((linea) => linea.codigo !== codigoAQuitar))
  }

  async function registrar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    if (incompleto) return

    setEnviando(true)
    setConfirmacion(null)
    setError(null)

    const { data, error } = await api.POST('/maquinas', {
      body: {
        codigo: codigo.trim(),
        nombre: nombre.trim(),
        tipo: tipo.trim(),
        repuestos: lista.map((linea) => ({ repuesto_codigo: linea.codigo, cantidad: linea.cantidad })),
      },
    })

    setEnviando(false)
    if (data) {
      setConfirmacion({
        mensaje: `Máquina ${data.codigo} (${data.nombre}) registrada con ${data.repuestos.length} repuestos a mantener en stock.`,
        detalle: resumenDeFaltantes(data),
      })
      setCodigo('')
      setNombre('')
      setTipo('')
      setLista([])
      await cargarMaquinas()
    } else {
      setError(mensajeDeError(error, 'No se pudo registrar la máquina.'))
    }
  }

  return (
    <section className="vista">
      {puedeRegistrar ? (
        <form onSubmit={registrar}>
          <div className="campo">
            <label htmlFor="maquina-codigo">Código de la máquina</label>
            <input
              type="text"
              id="maquina-codigo"
              placeholder="Ej: MAQ-0004"
              maxLength={50}
              value={codigo}
              onChange={(evento) => setCodigo(evento.target.value)}
              required
            />
          </div>

          <div className="campo">
            <label htmlFor="maquina-nombre">Nombre</label>
            <input
              type="text"
              id="maquina-nombre"
              placeholder="Ej: Envasadora 1"
              maxLength={200}
              value={nombre}
              onChange={(evento) => setNombre(evento.target.value)}
              required
            />
          </div>

          <div className="campo">
            <label htmlFor="maquina-tipo">Tipo</label>
            <input
              type="text"
              id="maquina-tipo"
              placeholder="Ej: envasadora"
              maxLength={100}
              value={tipo}
              onChange={(evento) => setTipo(evento.target.value)}
              required
            />
          </div>

          <div className="campo">
            <label htmlFor="maquina-repuesto-codigo">Repuesto a mantener en stock</label>
            <input
              type="text"
              id="maquina-repuesto-codigo"
              placeholder="Código del repuesto"
              value={codigoRepuesto}
              onChange={(evento) => setCodigoRepuesto(evento.target.value)}
            />
          </div>

          <div className="campo">
            <label htmlFor="maquina-repuesto-cantidad">Cantidad a mantener</label>
            <div className="input-con-boton">
              <input
                type="number"
                id="maquina-repuesto-cantidad"
                min={1}
                value={cantidadRepuesto}
                onChange={(evento) => setCantidadRepuesto(Number(evento.target.value))}
              />
              <button
                type="button"
                className="btn-secundario"
                disabled={agregando || codigoRepuesto.trim() === '' || cantidadRepuesto < 1}
                onClick={agregarALista}
              >
                Agregar a la lista
              </button>
            </div>
            {errorLista && (
              <p className="mensaje-error" role="alert">
                {errorLista}
              </p>
            )}
          </div>

          <div className="campo">
            <span className="etiqueta">Lista de repuestos</span>
            {lista.length === 0 ? (
              <p className="texto-solo-lectura">Agregá al menos un repuesto.</p>
            ) : (
              <ul className="lista-tarjetas">
                {lista.map((linea) => (
                  <li key={linea.codigo}>
                    <dl className="datos-solo-lectura">
                      <dt>Repuesto:</dt><dd>{linea.nombre} ({linea.codigo})</dd>
                      <dt>Cantidad:</dt><dd>{linea.cantidad}</dd>
                    </dl>
                    <div className="acciones">
                      <button type="button" className="btn-secundario" onClick={() => quitarDeLista(linea.codigo)}>
                        Quitar {linea.codigo}
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <button type="submit" className="btn-principal" disabled={enviando || incompleto}>
            {enviando ? 'Registrando…' : 'Registrar máquina'}
          </button>
        </form>
      ) : (
        <p className="texto-solo-lectura">Solo el Encargado puede dar de alta máquinas.</p>
      )}

      {confirmacion && (
        <div className="mensaje-confirmacion" role="status">
          <p>{confirmacion.mensaje}</p>
          <p>{confirmacion.detalle}</p>
        </div>
      )}
      {error && (
        <div className="mensaje-error" role="alert">
          <p>{error}</p>
        </div>
      )}

      <h2 className="subtitulo">Máquinas registradas</h2>
      {maquinas === null ? (
        <p className="texto-solo-lectura">Cargando máquinas…</p>
      ) : maquinas.length === 0 ? (
        <p className="texto-solo-lectura">No hay máquinas registradas.</p>
      ) : (
        <ul className="lista-tarjetas">
          {maquinas.map((maquina) => (
            <li key={maquina.codigo}>
              <dl className="datos-solo-lectura">
                <dt>Código:</dt><dd>{maquina.codigo}</dd>
                <dt>Nombre:</dt><dd>{maquina.nombre}</dd>
                <dt>Tipo:</dt><dd>{maquina.tipo}</dd>
                <dt>Repuestos:</dt>
                <dd>
                  {maquina.repuestos.length === 0 ? (
                    'Sin lista cargada'
                  ) : (
                    <ul>
                      {maquina.repuestos.map((linea) => (
                        <li key={linea.repuesto_codigo}>
                          {linea.repuesto_nombre} ({linea.repuesto_codigo}): mantener {linea.cantidad}, disponible{' '}
                          {linea.stock_disponible}
                          {linea.faltante > 0 && `, faltan ${linea.faltante}`}
                        </li>
                      ))}
                    </ul>
                  )}
                </dd>
              </dl>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
