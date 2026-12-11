from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.auth import Usuario, crear_token
from app.errores import CredencialesInvalidas, NoEncontrado, PermisoDenegado, ReglaDeNegocio
from app.models import (
    Compra,
    EstadoCompra,
    EstadoIncidencia,
    EstadoReserva,
    FotoIncidencia,
    Incidencia,
    LineaUso,
    Maquina,
    MovimientoStock,
    Recepcion,
    Repuesto,
    RepuestoDeMaquina,
    Reserva,
    Rol,
    TipoMovimiento,
    Turno,
    ahora,
)
from app.notificaciones import Notificador
from app.repositories import (
    CompraRepository,
    CuentaRepository,
    IncidenciaRepository,
    MaquinaRepository,
    MovimientoRepository,
    RepuestoRepository,
    ReservaRepository,
    UbicacionRepository,
)
from app.seguridad import verificar

ZONA_PLANTA = ZoneInfo("America/Argentina/Buenos_Aires")


@dataclass(frozen=True)
class EstadoStock:
    repuesto: Repuesto
    stock_reservado: int

    @property
    def stock_disponible(self) -> int:
        return self.repuesto.stock_fisico - self.stock_reservado

    @property
    def bajo_umbral(self) -> bool:
        return self.stock_disponible <= self.repuesto.umbral_minimo


@dataclass(frozen=True)
class DetalleIncidencia:
    incidencia: Incidencia
    maquina: Maquina
    usos: list[tuple[LineaUso, Repuesto]]


@dataclass(frozen=True)
class FichaMaquina:
    maquina: Maquina
    repuestos: list[tuple[RepuestoDeMaquina, EstadoStock]]


INFORME_LARGO_MINIMO = 10


def parsear_codigo(codigo: str, prefijo: str) -> int | None:
    numero = codigo.removeprefix(f"{prefijo}-")
    if numero == codigo or not numero.isdigit():
        return None
    return int(numero)


def turno_de(momento: datetime) -> Turno:
    """Decisión de cátedra 4: el turno se deriva del timestamp del reporte, en hora de planta."""
    hora = momento.astimezone(ZONA_PLANTA).hour
    if 6 <= hora < 14:
        return Turno.MANANA
    if 14 <= hora < 22:
        return Turno.TARDE
    return Turno.NOCHE


def validar_cantidad(cantidad: int) -> None:
    if cantidad < 1:
        raise ReglaDeNegocio("CANTIDAD_INVALIDA", "La cantidad debe ser un entero mayor o igual a 1.")


class StockService:
    def __init__(self, session: Session, notificador: Notificador) -> None:
        self.session = session
        self.notificador = notificador
        self.repuestos = RepuestoRepository(session)
        self.incidencias = IncidenciaRepository(session)
        self.ubicaciones = UbicacionRepository(session)
        self.movimientos = MovimientoRepository(session)
        self.compras = CompraRepository(session)

    def consultar(self, codigo: str) -> EstadoStock:
        repuesto = self._repuesto(codigo)
        return EstadoStock(repuesto, self.repuestos.stock_reservado(repuesto.id))

    def historial(self, codigo: str) -> list[MovimientoStock]:
        # RN-06: la historia interna del repuesto se reconstruye desde sus movimientos, en orden.
        repuesto = self._repuesto(codigo)
        return list(self.movimientos.listar_por_repuesto(repuesto.id))

    def registrar_uso(self, codigo: str, destino_id: str, cantidad: int, usuario: Usuario) -> EstadoStock:
        validar_cantidad(cantidad)
        repuesto = self._repuesto(codigo, bloquear=True)
        incidencia = self._incidencia_en_reparacion(destino_id)
        reservado = self.repuestos.stock_reservado(repuesto.id)
        disponible = repuesto.stock_fisico - reservado

        # RN-01: el stock físico nunca puede quedar negativo.
        if cantidad > repuesto.stock_fisico:
            raise ReglaDeNegocio(
                "STOCK_INSUFICIENTE",
                f"La cantidad supera el stock disponible ({disponible}).",
            )
        # RN-05: las unidades reservadas no se usan en otra incidencia.
        if cantidad > disponible:
            raise ReglaDeNegocio(
                "STOCK_RESERVADO",
                f"Hay {reservado} unidades reservadas para mantenimiento preventivo; "
                f"solo {disponible} están disponibles.",
            )

        repuesto.stock_fisico -= cantidad
        self.repuestos.agregar(
            repuesto,
            LineaUso(repuesto_id=repuesto.id, incidencia_id=incidencia.id, cantidad=cantidad, usuario=usuario.nombre),
            MovimientoStock(
                repuesto_id=repuesto.id,
                tipo=TipoMovimiento.CONSUMO,
                cantidad=cantidad,
                referencia=incidencia.codigo,
                usuario=usuario.nombre,
            ),
        )
        self.session.commit()
        self.notificador.cambio_de_parte(incidencia, repuesto, cantidad, usuario.nombre)
        return self._estado_con_alerta(repuesto, reservado)

    def registrar_recepcion(
        self,
        codigo: str,
        lote: str,
        cantidad: int,
        ubicacion_codigo: str,
        remito_ruta: str | None,
        usuario: Usuario,
        compra_codigo: str | None = None,
    ) -> EstadoStock:
        validar_cantidad(cantidad)
        repuesto = self._repuesto(codigo, bloquear=True)
        if self.ubicaciones.obtener(ubicacion_codigo) is None:
            raise NoEncontrado(f"No existe la ubicación {ubicacion_codigo}.")

        compra = self._compra_pendiente(compra_codigo, repuesto) if compra_codigo else None

        # RN-08: al recibir una compra se carga el stock físico y su ubicación.
        repuesto.stock_fisico += cantidad
        repuesto.lote = lote
        repuesto.ubicacion_codigo = ubicacion_codigo
        recepcion = Recepcion(
            repuesto_id=repuesto.id,
            compra_id=compra.id if compra is not None else None,
            lote=lote,
            cantidad=cantidad,
            ubicacion_codigo=ubicacion_codigo,
            remito_ruta=remito_ruta,
            usuario=usuario.nombre,
        )
        self.repuestos.agregar(repuesto, recepcion)
        if compra is not None:
            compra.estado = EstadoCompra.RECIBIDA
            compra.recibida_por = usuario.nombre
            compra.recibida_en = ahora()
            self.compras.agregar(compra)

        referencia = f"REC-{recepcion.id:04d}" if compra is None else f"REC-{recepcion.id:04d} ({compra.codigo})"
        self.repuestos.agregar(
            MovimientoStock(
                repuesto_id=repuesto.id,
                tipo=TipoMovimiento.ENTRADA,
                cantidad=cantidad,
                referencia=referencia,
                usuario=usuario.nombre,
            )
        )
        self.session.commit()
        return EstadoStock(repuesto, self.repuestos.stock_reservado(repuesto.id))

    def _compra_pendiente(self, codigo: str, repuesto: Repuesto) -> Compra:
        compra_id = parsear_codigo(codigo, "CMP")
        compra = self.compras.obtener(compra_id, bloquear=True) if compra_id is not None else None
        if compra is None:
            raise NoEncontrado(f"No existe la compra {codigo}.")
        if compra.repuesto_id != repuesto.id:
            raise ReglaDeNegocio(
                "COMPRA_REPUESTO_DISTINTO",
                f"La compra {codigo} corresponde a otro repuesto.",
            )
        if compra.estado != EstadoCompra.PENDIENTE:
            raise ReglaDeNegocio(
                "COMPRA_YA_RECIBIDA",
                f"La compra {codigo} ya fue recibida.",
            )
        return compra

    def _estado_con_alerta(self, repuesto: Repuesto, reservado: int) -> EstadoStock:
        # RN-02: se alerta cuando stock disponible <= umbral mínimo.
        estado = EstadoStock(repuesto, reservado)
        if estado.bajo_umbral:
            self.notificador.alerta_umbral(repuesto, estado.stock_disponible)
        return estado

    def _repuesto(self, codigo: str, *, bloquear: bool = False) -> Repuesto:
        repuesto = self.repuestos.obtener_por_codigo(codigo, bloquear=bloquear)
        if repuesto is None:
            raise NoEncontrado(f"No existe un repuesto con código {codigo}.")
        return repuesto

    def _incidencia_en_reparacion(self, destino_id: str) -> Incidencia:
        # Se bloquea la incidencia para que no se resuelva mientras se registra el uso.
        incidencia_id = parsear_codigo(destino_id, "INC")
        incidencia = self.incidencias.obtener(incidencia_id, bloquear=True) if incidencia_id is not None else None
        if incidencia is None:
            raise NoEncontrado(f"No existe la incidencia {destino_id}.")
        if incidencia.estado != EstadoIncidencia.EN_REPARACION:
            raise ReglaDeNegocio(
                "DESTINO_INVALIDO",
                f"La incidencia {destino_id} no está en reparación (estado {incidencia.estado}).",
            )
        return incidencia


class IncidenciaService:
    def __init__(self, session: Session, notificador: Notificador) -> None:
        self.session = session
        self.notificador = notificador
        self.incidencias = IncidenciaRepository(session)
        self.maquinas = MaquinaRepository(session)

    def reportar(
        self,
        codigo_maquina: str,
        descripcion: str,
        turno: Turno | None,
        fotos: list[str],
        usuario: Usuario,
        momento: datetime | None = None,
    ) -> Incidencia:
        maquina = self.maquinas.obtener_por_codigo(codigo_maquina)
        if maquina is None:
            raise NoEncontrado(f"No existe una máquina con código {codigo_maquina}.")

        momento = momento or ahora()
        incidencia = Incidencia(
            maquina_id=maquina.id,
            descripcion=descripcion,
            turno=turno or turno_de(momento),
            reportada_por=usuario.nombre,
            creada_en=momento,
        )
        self.incidencias.agregar(incidencia)
        self.incidencias.agregar(*(FotoIncidencia(incidencia_id=incidencia.id, ruta=ruta) for ruta in fotos))
        self.session.commit()
        self.notificador.incidencia_reportada(incidencia, maquina)
        return incidencia

    def iniciar_reparacion(self, codigo: str) -> Incidencia:
        incidencia = self._incidencia(codigo, bloquear=True)
        if incidencia.estado != EstadoIncidencia.REPORTADA:
            raise ReglaDeNegocio(
                "TRANSICION_INVALIDA",
                f"Solo una incidencia REPORTADA pasa a reparación (estado actual {incidencia.estado}).",
            )
        incidencia.estado = EstadoIncidencia.EN_REPARACION
        self.incidencias.agregar(incidencia)
        self.session.commit()
        return incidencia

    def resolver(self, codigo: str, informe: str, usuario: Usuario) -> DetalleIncidencia:
        informe = informe.strip()
        if len(informe) < INFORME_LARGO_MINIMO:
            raise ReglaDeNegocio(
                "INFORME_REQUERIDO",
                "El informe de resolución debe describir el trabajo realizado "
                f"(al menos {INFORME_LARGO_MINIMO} caracteres).",
            )
        incidencia = self._incidencia(codigo, bloquear=True)
        if incidencia.estado != EstadoIncidencia.EN_REPARACION:
            raise ReglaDeNegocio(
                "TRANSICION_INVALIDA",
                f"Solo una incidencia EN_REPARACION se puede resolver (estado actual {incidencia.estado}).",
            )

        incidencia.estado = EstadoIncidencia.RESUELTA
        incidencia.informe_resolucion = informe
        incidencia.resuelta_por = usuario.nombre
        incidencia.resuelta_en = ahora()
        self.incidencias.agregar(incidencia)
        self.session.commit()

        detalle = self._detalle(incidencia)
        self.notificador.incidencia_resuelta(incidencia, detalle.maquina)
        return detalle

    def obtener(self, codigo: str) -> DetalleIncidencia:
        return self._detalle(self._incidencia(codigo))

    def listar(self, estado: EstadoIncidencia | None = None) -> list[tuple[Incidencia, Maquina]]:
        return list(self.incidencias.listar(estado))

    def destinos_de_uso(self) -> list[tuple[str, str]]:
        return [(incidencia.codigo, maquina.nombre) for incidencia, maquina in self.incidencias.listar_en_reparacion()]

    def _incidencia(self, codigo: str, *, bloquear: bool = False) -> Incidencia:
        incidencia_id = parsear_codigo(codigo, "INC")
        incidencia = self.incidencias.obtener(incidencia_id, bloquear=bloquear) if incidencia_id is not None else None
        if incidencia is None:
            raise NoEncontrado(f"No existe la incidencia {codigo}.")
        return incidencia

    def _detalle(self, incidencia: Incidencia) -> DetalleIncidencia:
        maquina = self.session.get(Maquina, incidencia.maquina_id)
        return DetalleIncidencia(incidencia, maquina, list(self.incidencias.usos(incidencia.id)))


class ReservaService:
    def __init__(self, session: Session, notificador: Notificador) -> None:
        self.session = session
        self.notificador = notificador
        self.repuestos = RepuestoRepository(session)
        self.reservas = ReservaRepository(session)

    def reservar(self, codigo_repuesto: str, cantidad: int, motivo: str, usuario: Usuario) -> tuple[Reserva, EstadoStock]:
        validar_cantidad(cantidad)
        repuesto = self.repuestos.obtener_por_codigo(codigo_repuesto, bloquear=True)
        if repuesto is None:
            raise NoEncontrado(f"No existe un repuesto con código {codigo_repuesto}.")
        reservado = self.repuestos.stock_reservado(repuesto.id)
        disponible = repuesto.stock_fisico - reservado
        if cantidad > disponible:
            raise ReglaDeNegocio(
                "STOCK_INSUFICIENTE",
                f"No se pueden reservar {cantidad} unidades: hay {disponible} disponibles.",
            )

        reserva = Reserva(repuesto_id=repuesto.id, cantidad=cantidad, motivo=motivo, creada_por=usuario.nombre)
        self.reservas.agregar(reserva)
        self.reservas.agregar(self._movimiento(reserva, TipoMovimiento.RESERVA, usuario))
        self.session.commit()

        estado = EstadoStock(repuesto, reservado + cantidad)
        if estado.bajo_umbral:
            self.notificador.alerta_umbral(repuesto, estado.stock_disponible)
        return reserva, estado

    def liberar(self, codigo_reserva: str, usuario: Usuario) -> tuple[Reserva, EstadoStock]:
        # RN-05: liberar una reserva exige autorización de un Encargado y aviso inmediato.
        if usuario.rol != Rol.ENCARGADO:
            raise PermisoDenegado("Solo un Encargado puede autorizar la liberación de una reserva.")

        reserva, repuesto = self._reserva_activa(codigo_reserva)
        reserva.estado = EstadoReserva.LIBERADA
        reserva.cerrada_por = usuario.nombre
        reserva.cerrada_en = ahora()
        self.reservas.agregar(reserva, self._movimiento(reserva, TipoMovimiento.LIBERACION, usuario))
        self.session.commit()

        self.notificador.reserva_liberada(reserva, repuesto, usuario.nombre)
        return reserva, EstadoStock(repuesto, self.repuestos.stock_reservado(repuesto.id))

    def ejecutar(self, codigo_reserva: str, usuario: Usuario) -> tuple[Reserva, EstadoStock]:
        # RN-10: descontar stock físico y liberar la reserva en la misma transacción.
        reserva, repuesto = self._reserva_activa(codigo_reserva)
        repuesto.stock_fisico -= reserva.cantidad
        reserva.estado = EstadoReserva.EJECUTADA
        reserva.cerrada_por = usuario.nombre
        reserva.cerrada_en = ahora()
        self.reservas.agregar(
            repuesto,
            reserva,
            self._movimiento(reserva, TipoMovimiento.LIBERACION, usuario),
            self._movimiento(reserva, TipoMovimiento.CONSUMO, usuario),
        )
        self.session.commit()
        return reserva, EstadoStock(repuesto, self.repuestos.stock_reservado(repuesto.id))

    def listar_activas(self) -> list[tuple[Reserva, Repuesto]]:
        return list(self.reservas.listar_activas())

    def _reserva_activa(self, codigo: str) -> tuple[Reserva, Repuesto]:
        reserva_id = parsear_codigo(codigo, "RES")
        reserva = self.reservas.obtener(reserva_id) if reserva_id is not None else None
        if reserva is None:
            raise NoEncontrado(f"No existe la reserva {codigo}.")

        # Se bloquea primero el repuesto y después la reserva: mismo orden que en registrar_uso.
        repuesto = self.repuestos.obtener(reserva.repuesto_id, bloquear=True)
        reserva = self.reservas.obtener(reserva.id, bloquear=True)
        if reserva.estado != EstadoReserva.ACTIVA:
            raise ReglaDeNegocio("RESERVA_NO_ACTIVA", f"La reserva {codigo} ya está {reserva.estado}.")
        return reserva, repuesto

    @staticmethod
    def _movimiento(reserva: Reserva, tipo: TipoMovimiento, usuario: Usuario) -> MovimientoStock:
        return MovimientoStock(
            repuesto_id=reserva.repuesto_id,
            tipo=tipo,
            cantidad=reserva.cantidad,
            referencia=reserva.codigo,
            usuario=usuario.nombre,
        )


class MaquinaService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.maquinas = MaquinaRepository(session)
        self.repuestos = RepuestoRepository(session)

    def registrar(self, codigo: str, nombre: str, tipo: str, lista: list[tuple[str, int]]) -> FichaMaquina:
        # RN-07: la máquina nueva se registra junto con la lista de repuestos a mantener en stock.
        if not lista:
            raise ReglaDeNegocio(
                "LISTA_VACIA", "La máquina tiene que registrarse con al menos un repuesto a mantener en stock."
            )
        codigos = [repuesto_codigo for repuesto_codigo, _ in lista]
        repetidos = sorted({c for c in codigos if codigos.count(c) > 1})
        if repetidos:
            raise ReglaDeNegocio(
                "REPUESTO_DUPLICADO", f"El repuesto {', '.join(repetidos)} figura más de una vez en la lista."
            )
        if self.maquinas.obtener_por_codigo(codigo) is not None:
            raise ReglaDeNegocio("MAQUINA_DUPLICADA", f"Ya existe una máquina con código {codigo}.")

        lineas: list[tuple[Repuesto, int]] = []
        for repuesto_codigo, cantidad in lista:
            validar_cantidad(cantidad)
            repuesto = self.repuestos.obtener_por_codigo(repuesto_codigo)
            if repuesto is None:
                raise NoEncontrado(f"No existe un repuesto con código {repuesto_codigo}.")
            lineas.append((repuesto, cantidad))

        maquina = Maquina(codigo=codigo, nombre=nombre, tipo=tipo)
        try:
            self.maquinas.agregar(maquina)
            self.maquinas.agregar(
                *(
                    RepuestoDeMaquina(maquina_id=maquina.id, repuesto_id=repuesto.id, cantidad=cantidad)
                    for repuesto, cantidad in lineas
                )
            )
            self.session.commit()
        except IntegrityError as error:
            # Dos altas simultáneas con el mismo código: la restricción UNIQUE decide cuál queda.
            self.session.rollback()
            raise ReglaDeNegocio("MAQUINA_DUPLICADA", f"Ya existe una máquina con código {codigo}.") from error
        return self._ficha(maquina)

    def listar(self) -> list[FichaMaquina]:
        return [self._ficha(maquina) for maquina in self.maquinas.listar()]

    def obtener(self, codigo: str) -> FichaMaquina:
        maquina = self.maquinas.obtener_por_codigo(codigo)
        if maquina is None:
            raise NoEncontrado(f"No existe una máquina con código {codigo}.")
        return self._ficha(maquina)

    def _ficha(self, maquina: Maquina) -> FichaMaquina:
        return FichaMaquina(
            maquina,
            [
                (linea, EstadoStock(repuesto, self.repuestos.stock_reservado(repuesto.id)))
                for linea, repuesto in self.maquinas.lista_de_repuestos(maquina.id)
            ],
        )


@dataclass(frozen=True)
class Sesion:
    token: str
    usuario: Usuario


class AuthService:
    def __init__(self, session: Session) -> None:
        self.cuentas = CuentaRepository(session)

    def iniciar_sesion(self, usuario: str, password: str) -> Sesion:
        cuenta = self.cuentas.obtener_por_usuario(usuario)
        # Mismo error si no existe el usuario o si la contraseña no coincide: no se revela cuál falló.
        if cuenta is None or not cuenta.activa or not verificar(password, cuenta.password_hash):
            raise CredencialesInvalidas()
        return Sesion(
            token=crear_token(cuenta.usuario, cuenta.nombre, cuenta.rol),
            usuario=Usuario(cuenta.nombre, cuenta.rol),
        )

class CompraService:
    def __init__(self, session: Session, notificador: Notificador) -> None:
        self.session = session
        self.notificador = notificador
        self.repuestos = RepuestoRepository(session)
        self.compras = CompraRepository(session)

    def solicitar(
        self, codigo_repuesto: str, cantidad: int, motivo: str | None, usuario: Usuario
    ) -> tuple[Compra, Repuesto]:
        validar_cantidad(cantidad)
        repuesto = self.repuestos.obtener_por_codigo(codigo_repuesto)
        if repuesto is None:
            raise NoEncontrado(f"No existe un repuesto con código {codigo_repuesto}.")

        motivo_limpio = motivo.strip() if motivo and motivo.strip() else None
        compra = Compra(
            repuesto_id=repuesto.id,
            cantidad=cantidad,
            motivo=motivo_limpio,
            solicitada_por=usuario.nombre,
        )
        self.compras.agregar(compra)
        self.session.commit()
        self.notificador.compra_solicitada(compra, repuesto)
        return compra, repuesto

    def listar(self, estado: EstadoCompra | None = None) -> list[tuple[Compra, Repuesto]]:
        return list(self.compras.listar(estado))