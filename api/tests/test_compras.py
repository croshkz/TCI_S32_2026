"""Tests unitarios de CR-01: CompraService y vínculo de compras en StockService."""

import pytest

from app.auth import Usuario
from app.services import CompraService, NoEncontrado, ReglaDeNegocio, StockService
from app.models import (
    Compra,
    EstadoCompra,
    MovimientoStock,
    Recepcion,
    Repuesto,
    Rol,
    TipoMovimiento,
    Ubicacion,
)
from tests.conftest import NotificadorFalso

MANTENIMIENTO = Usuario("Mantenimiento Demo", Rol.MANTENIMIENTO)
ENCARGADO = Usuario("Encargado Demo", Rol.ENCARGADO)


class FakeSession:
    def __init__(self) -> None:
        self.commits = 0

    def commit(self) -> None:
        self.commits += 1


class FakeRepuestoRepo:
    def __init__(self, repuestos: list[Repuesto]) -> None:
        self.por_codigo = {r.codigo: r for r in repuestos}
        self.por_id = {r.id: r for r in repuestos}
        self.guardados: list[object] = []
        self._seq_recepcion = 1

    def obtener_por_codigo(self, codigo: str, *, bloquear: bool = False) -> Repuesto | None:
        return self.por_codigo.get(codigo)

    def stock_reservado(self, repuesto_id: int) -> int:
        return 0

    def agregar(self, *entidades: object) -> None:
        for entidad in entidades:
            if isinstance(entidad, Recepcion) and entidad.id is None:
                entidad.id = self._seq_recepcion
                self._seq_recepcion += 1
            self.guardados.append(entidad)


class FakeCompraRepo:
    def __init__(self, repuestos: FakeRepuestoRepo) -> None:
        self.repuestos = repuestos
        self.items: dict[int, Compra] = {}
        self._seq = 1

    def agregar(self, *entidades: Compra) -> None:
        for compra in entidades:
            if compra.id is None:
                compra.id = self._seq
                self._seq += 1
            self.items[compra.id] = compra

    def obtener(self, compra_id: int, *, bloquear: bool = False) -> Compra | None:
        return self.items.get(compra_id)

    def listar(self, estado: EstadoCompra | None = None) -> list[tuple[Compra, Repuesto]]:
        resultado = [
            (compra, self.repuestos.por_id[compra.repuesto_id])
            for compra in sorted(self.items.values(), key=lambda c: c.id, reverse=True)
            if estado is None or compra.estado == estado
        ]
        return resultado


class FakeUbicacionRepo:
    def __init__(self, codigos: list[str]) -> None:
        self.ubicaciones = {c: Ubicacion(codigo=c) for c in codigos}

    def obtener(self, codigo: str) -> Ubicacion | None:
        return self.ubicaciones.get(codigo)


def armar_entorno():
    rodamiento = Repuesto(id=1, codigo="REP-6204", nombre="Rodamiento 6204", stock_fisico=12, umbral_minimo=5)
    correa = Repuesto(id=2, codigo="REP-9999", nombre="Correa auxiliar", stock_fisico=3, umbral_minimo=2)
    session = FakeSession()
    notificador = NotificadorFalso()
    repuestos_repo = FakeRepuestoRepo([rodamiento, correa])
    compras_repo = FakeCompraRepo(repuestos_repo)
    ubicaciones_repo = FakeUbicacionRepo(["A-03-12", "A-03-13"])

    compra_srv = CompraService(session, notificador)  # type: ignore[arg-type]
    compra_srv.repuestos = repuestos_repo  # type: ignore[assignment]
    compra_srv.compras = compras_repo  # type: ignore[assignment]

    stock_srv = StockService(session, notificador)  # type: ignore[arg-type]
    stock_srv.repuestos = repuestos_repo  # type: ignore[assignment]
    stock_srv.compras = compras_repo  # type: ignore[assignment]
    stock_srv.ubicaciones = ubicaciones_repo  # type: ignore[assignment]

    return rodamiento, correa, session, repuestos_repo, compras_repo, compra_srv, stock_srv


def test_solicitar_compra_crea_solicitud_pendiente_y_limpia_motivo():
    rodamiento, _, session, _, _, compra_srv, _ = armar_entorno()

    compra, repuesto = compra_srv.solicitar("REP-6204", 10, "  Preventivo caldera  ", MANTENIMIENTO)

    assert compra.codigo == "CMP-0001"
    assert repuesto is rodamiento
    assert compra.cantidad == 10
    assert compra.motivo == "Preventivo caldera"
    assert compra.estado == EstadoCompra.PENDIENTE
    assert compra.solicitada_por == "Mantenimiento Demo"
    assert compra.recibida_por is None
    assert compra.recibida_en is None
    assert session.commits == 1


def test_solicitar_compra_con_motivo_en_blanco_lo_guarda_como_none():
    _, _, _, _, _, compra_srv, _ = armar_entorno()

    compra, _ = compra_srv.solicitar("REP-6204", 5, "   ", ENCARGADO)

    assert compra.motivo is None


def test_solicitar_compra_falla_si_repuesto_no_existe():
    _, _, _, _, _, compra_srv, _ = armar_entorno()

    with pytest.raises(NoEncontrado):
        compra_srv.solicitar("REP-INEXISTENTE", 3, None, MANTENIMIENTO)


@pytest.mark.parametrize("cantidad", [0, -4])
def test_solicitar_compra_rechaza_cantidad_no_positiva(cantidad):
    _, _, _, _, _, compra_srv, _ = armar_entorno()

    with pytest.raises(ReglaDeNegocio):
        compra_srv.solicitar("REP-6204", cantidad, None, MANTENIMIENTO)


def test_listar_compras_filtra_por_estado_y_ordena_descendente():
    _, _, _, _, _, compra_srv, stock_srv = armar_entorno()
    c1, _ = compra_srv.solicitar("REP-6204", 6, "Urgente", MANTENIMIENTO)
    c2, _ = compra_srv.solicitar("REP-6204", 12, None, ENCARGADO)

    stock_srv.registrar_recepcion("REP-6204", "L-2026-200", 6, "A-03-12", None, MANTENIMIENTO, compra_codigo=c1.codigo)

    assert [c.codigo for c, _ in compra_srv.listar()] == ["CMP-0002", "CMP-0001"]
    assert [c.codigo for c, _ in compra_srv.listar(EstadoCompra.PENDIENTE)] == ["CMP-0002"]
    assert [c.codigo for c, _ in compra_srv.listar(EstadoCompra.RECIBIDA)] == ["CMP-0001"]


def test_recepcion_vinculada_cierra_compra_y_registra_trazabilidad():
    rodamiento, _, _, repuestos_repo, _, compra_srv, stock_srv = armar_entorno()
    compra, _ = compra_srv.solicitar("REP-6204", 8, "Stock trimestral", MANTENIMIENTO)

    estado = stock_srv.registrar_recepcion(
        "REP-6204", "L-2026-201", 8, "A-03-13", None, ENCARGADO, compra_codigo=compra.codigo
    )

    assert estado.repuesto.stock_fisico == 20
    assert estado.stock_disponible == 20
    assert rodamiento.lote == "L-2026-201"
    assert rodamiento.ubicacion_codigo == "A-03-13"
    assert compra.estado == EstadoCompra.RECIBIDA
    assert compra.recibida_por == "Encargado Demo"
    assert compra.recibida_en is not None

    recepcion = next(e for e in repuestos_repo.guardados if isinstance(e, Recepcion))
    movimiento = next(e for e in repuestos_repo.guardados if isinstance(e, MovimientoStock))
    assert recepcion.compra_id == compra.id
    assert movimiento.tipo == TipoMovimiento.ENTRADA
    assert movimiento.referencia == "REC-0001 (CMP-0001)"


def test_recepcion_rechaza_compra_ya_recibida():
    _, _, _, _, _, compra_srv, stock_srv = armar_entorno()
    compra, _ = compra_srv.solicitar("REP-6204", 4, None, MANTENIMIENTO)
    stock_srv.registrar_recepcion("REP-6204", "L-1", 4, "A-03-12", None, MANTENIMIENTO, compra_codigo=compra.codigo)

    with pytest.raises(ReglaDeNegocio) as exc:
        stock_srv.registrar_recepcion("REP-6204", "L-2", 4, "A-03-12", None, MANTENIMIENTO, compra_codigo=compra.codigo)

    assert exc.value.codigo == "COMPRA_YA_RECIBIDA"


def test_recepcion_rechaza_compra_inexistente():
    _, _, _, _, _, _, stock_srv = armar_entorno()

    with pytest.raises(NoEncontrado):
        stock_srv.registrar_recepcion("REP-6204", "L-1", 4, "A-03-12", None, ENCARGADO, compra_codigo="CMP-9999")


def test_recepcion_rechaza_compra_de_otro_repuesto():
    _, _, _, _, _, compra_srv, stock_srv = armar_entorno()
    otra_compra, _ = compra_srv.solicitar("REP-9999", 2, None, MANTENIMIENTO)

    with pytest.raises(ReglaDeNegocio) as exc:
        stock_srv.registrar_recepcion(
            "REP-6204", "L-1", 2, "A-03-12", None, MANTENIMIENTO, compra_codigo=otra_compra.codigo
        )

    assert exc.value.codigo == "COMPRA_REPUESTO_DISTINTO"