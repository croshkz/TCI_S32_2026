from collections.abc import Sequence

from sqlalchemy import func
from sqlmodel import Session, SQLModel, select

from app.models import (
    Compra,
    EstadoCompra,
    Cuenta,
    EstadoIncidencia,
    EstadoReserva,
    Incidencia,
    LineaUso,
    Maquina,
    MovimientoStock,
    Repuesto,
    RepuestoDeMaquina,
    Reserva,
    Ubicacion,
)


class Repositorio:
    def __init__(self, session: Session) -> None:
        self.session = session

    def agregar(self, *entidades: SQLModel) -> None:
        self.session.add_all(entidades)
        self.session.flush()


class RepuestoRepository(Repositorio):
    def obtener_por_codigo(self, codigo: str, *, bloquear: bool = False) -> Repuesto | None:
        consulta = select(Repuesto).where(Repuesto.codigo == codigo)
        if bloquear:
            consulta = consulta.with_for_update().execution_options(populate_existing=True)
        return self.session.exec(consulta).first()

    def obtener(self, repuesto_id: int, *, bloquear: bool = False) -> Repuesto | None:
        consulta = select(Repuesto).where(Repuesto.id == repuesto_id)
        if bloquear:
            consulta = consulta.with_for_update().execution_options(populate_existing=True)
        return self.session.exec(consulta).first()

    def stock_reservado(self, repuesto_id: int) -> int:
        total = self.session.exec(
            select(func.coalesce(func.sum(Reserva.cantidad), 0)).where(
                Reserva.repuesto_id == repuesto_id,
                Reserva.estado == EstadoReserva.ACTIVA,
            )
        ).one()
        return int(total)


class MovimientoRepository(Repositorio):
    def listar_por_repuesto(self, repuesto_id: int) -> Sequence[MovimientoStock]:
        return self.session.exec(
            select(MovimientoStock)
            .where(MovimientoStock.repuesto_id == repuesto_id)
            .order_by(MovimientoStock.fecha, MovimientoStock.id)
        ).all()


class MaquinaRepository(Repositorio):
    def obtener_por_codigo(self, codigo: str) -> Maquina | None:
        return self.session.exec(select(Maquina).where(Maquina.codigo == codigo)).first()

    def listar(self) -> Sequence[Maquina]:
        return self.session.exec(select(Maquina).order_by(Maquina.codigo)).all()

    def lista_de_repuestos(self, maquina_id: int) -> Sequence[tuple[RepuestoDeMaquina, Repuesto]]:
        return self.session.exec(
            select(RepuestoDeMaquina, Repuesto)
            .join(Repuesto, Repuesto.id == RepuestoDeMaquina.repuesto_id)
            .where(RepuestoDeMaquina.maquina_id == maquina_id)
            .order_by(Repuesto.codigo)
        ).all()


class UbicacionRepository(Repositorio):
    def obtener(self, codigo: str) -> Ubicacion | None:
        return self.session.get(Ubicacion, codigo)

    def listar(self) -> Sequence[Ubicacion]:
        return self.session.exec(select(Ubicacion).order_by(Ubicacion.codigo)).all()


class IncidenciaRepository(Repositorio):
    def obtener(self, incidencia_id: int, *, bloquear: bool = False) -> Incidencia | None:
        consulta = select(Incidencia).where(Incidencia.id == incidencia_id)
        if bloquear:
            consulta = consulta.with_for_update().execution_options(populate_existing=True)
        return self.session.exec(consulta).first()

    def listar(self, estado: EstadoIncidencia | None = None) -> Sequence[tuple[Incidencia, Maquina]]:
        consulta = select(Incidencia, Maquina).join(Maquina, Maquina.id == Incidencia.maquina_id)
        if estado is not None:
            consulta = consulta.where(Incidencia.estado == estado)
        return self.session.exec(consulta.order_by(Incidencia.id)).all()

    def usos(self, incidencia_id: int) -> Sequence[tuple[LineaUso, Repuesto]]:
        return self.session.exec(
            select(LineaUso, Repuesto)
            .join(Repuesto, Repuesto.id == LineaUso.repuesto_id)
            .where(LineaUso.incidencia_id == incidencia_id)
            .order_by(LineaUso.fecha, LineaUso.id)
        ).all()

    def listar_en_reparacion(self) -> Sequence[tuple[Incidencia, Maquina]]:
        return self.session.exec(
            select(Incidencia, Maquina)
            .join(Maquina, Maquina.id == Incidencia.maquina_id)
            .where(Incidencia.estado == EstadoIncidencia.EN_REPARACION)
            .order_by(Incidencia.id)
        ).all()


class ReservaRepository(Repositorio):
    def obtener(self, reserva_id: int, *, bloquear: bool = False) -> Reserva | None:
        consulta = select(Reserva).where(Reserva.id == reserva_id)
        if bloquear:
            consulta = consulta.with_for_update().execution_options(populate_existing=True)
        return self.session.exec(consulta).first()

    def listar_activas(self) -> Sequence[tuple[Reserva, Repuesto]]:
        return self.session.exec(
            select(Reserva, Repuesto)
            .join(Repuesto, Repuesto.id == Reserva.repuesto_id)
            .where(Reserva.estado == EstadoReserva.ACTIVA)
            .order_by(Reserva.id)
        ).all()


class CuentaRepository(Repositorio):
    def obtener_por_usuario(self, usuario: str) -> Cuenta | None:
        return self.session.exec(select(Cuenta).where(Cuenta.usuario == usuario)).first()

class CompraRepository(Repositorio):
    def obtener(self, compra_id: int, *, bloquear: bool = False) -> Compra | None:
        consulta = select(Compra).where(Compra.id == compra_id)
        if bloquear:
            consulta = consulta.with_for_update().execution_options(populate_existing=True)
        return self.session.exec(consulta).first()

    def listar(self, estado: EstadoCompra | None = None) -> Sequence[tuple[Compra, Repuesto]]:
        consulta = select(Compra, Repuesto).join(Repuesto, Repuesto.id == Compra.repuesto_id)
        if estado is not None:
            consulta = consulta.where(Compra.estado == estado)
        return self.session.exec(consulta.order_by(Compra.id.desc())).all()