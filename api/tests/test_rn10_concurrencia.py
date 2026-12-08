"""Tests de integración en PostgreSQL para CR-06: concurrencia real y rollback en RN-10."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import Engine, func
from sqlmodel import Session, select

from app.models import EstadoReserva, MovimientoStock, Repuesto, Reserva, Rol, TipoMovimiento
from app.services import ReglaDeNegocio, ReservaService, StockService
from tests.conftest import NotificadorFalso, repuesto, usuario


def test_competencia_real_por_ultima_unidad_en_postgresql(engine: Engine, session: Session) -> None:
    """Dos consumos concurrentes compiten por la última unidad disponible: uno gana y el stock no queda negativo."""
    item = repuesto(session, "REP-6204")
    item.stock_fisico = 1
    session.add(item)
    session.commit()

    barrera = Barrier(2)

    def intentar_consumo() -> str:
        with Session(engine) as s:
            servicio = StockService(s, NotificadorFalso())
            barrera.wait(timeout=5)
            try:
                servicio.registrar_uso("REP-6204", "INC-0001", 1, usuario(Rol.MANTENIMIENTO))
                return "OK"
            except ReglaDeNegocio as exc:
                s.rollback()
                return exc.codigo

    with ThreadPoolExecutor(max_workers=2) as pool:
        resultados = list(pool.map(lambda _: intentar_consumo(), range(2)))

    assert sorted(resultados) == ["OK", "STOCK_INSUFICIENTE"]

    item_final = repuesto(session, "REP-6204")
    assert item_final.stock_fisico == 0

    consumos = session.exec(
        select(func.count())
        .select_from(MovimientoStock)
        .where(MovimientoStock.repuesto_id == item_final.id, MovimientoStock.tipo == TipoMovimiento.CONSUMO)
    ).one()
    assert consumos == 1


def test_fallo_intermedio_en_ejecucion_rn10_hace_rollback_completo(
    engine: Engine, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Si RN-10 falla antes de persistir, PostgreSQL revierte el descuento de stock, la reserva y los movimientos."""
    servicio = ReservaService(session, NotificadorFalso())
    reserva, _ = servicio.reservar("REP-6204", 4, "Preventivo Caldera 2", usuario(Rol.MANTENIMIENTO))
    codigo_reserva = reserva.codigo

    with Session(engine) as sesion_fallida:
        servicio_fallido = ReservaService(sesion_fallida, NotificadorFalso())

        def fallar_al_persistir() -> None:
            raise RuntimeError("Fallo simulado de conexión antes del commit")

        monkeypatch.setattr(sesion_fallida, "commit", fallar_al_persistir)

        with pytest.raises(RuntimeError, match="Fallo simulado"):
            servicio_fallido.ejecutar(codigo_reserva, usuario(Rol.MANTENIMIENTO))

        sesion_fallida.rollback()

    # Verificación desde una sesión limpia contra PostgreSQL: sin efectos parciales.
    with Session(engine) as verificacion:
        item_actual = repuesto(verificacion, "REP-6204")
        reserva_actual = verificacion.exec(select(Reserva).where(Reserva.id == reserva.id)).one()
        movimientos = verificacion.exec(
            select(MovimientoStock).where(MovimientoStock.referencia == codigo_reserva)
        ).all()

    assert item_actual.stock_fisico == 12
    assert reserva_actual.estado == EstadoReserva.ACTIVA
    assert reserva_actual.cerrada_por is None
    assert reserva_actual.cerrada_en is None
    assert [m.tipo for m in movimientos] == [TipoMovimiento.RESERVA]


def test_ejecucion_concurrente_y_repetida_de_reserva_rn10_descuenta_una_sola_vez(
    engine: Engine, session: Session
) -> None:
    """Dos ejecuciones concurrentes de la misma reserva y una repetición posterior descuentan el stock una sola vez."""
    servicio = ReservaService(session, NotificadorFalso())
    reserva, _ = servicio.reservar("REP-6204", 5, "Preventivo Banda 3", usuario(Rol.MANTENIMIENTO))
    codigo_reserva = reserva.codigo

    barrera = Barrier(2)

    def intentar_ejecutar() -> str:
        with Session(engine) as s:
            srv = ReservaService(s, NotificadorFalso())
            barrera.wait(timeout=5)
            try:
                srv.ejecutar(codigo_reserva, usuario(Rol.MANTENIMIENTO))
                return "OK"
            except ReglaDeNegocio as exc:
                s.rollback()
                return exc.codigo

    with ThreadPoolExecutor(max_workers=2) as pool:
        resultados = list(pool.map(lambda _: intentar_ejecutar(), range(2)))

    assert sorted(resultados) == ["OK", "RESERVA_NO_ACTIVA"]

    # Repetir la ejecución sobre la reserva ya ejecutada tampoco vuelve a descontar.
    with pytest.raises(ReglaDeNegocio) as exc_repetida:
        ReservaService(session, NotificadorFalso()).ejecutar(codigo_reserva, usuario(Rol.MANTENIMIENTO))
    assert exc_repetida.value.codigo == "RESERVA_NO_ACTIVA"

    item_final = repuesto(session, "REP-6204")
    assert item_final.stock_fisico == 7  # 12 - 5 una sola vez

    movimientos = session.exec(
        select(MovimientoStock).where(MovimientoStock.referencia == codigo_reserva)
    ).all()
    assert sorted(m.tipo for m in movimientos) == [
        TipoMovimiento.CONSUMO,
        TipoMovimiento.LIBERACION,
        TipoMovimiento.RESERVA,
    ]