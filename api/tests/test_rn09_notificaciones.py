"""Tests unitarios de CR-04 / RN-09: los servicios avisan cada evento con referencias y destinatarios."""

import logging

import pytest

from app.auth import Usuario
from app.models import Compra, EstadoIncidencia, Incidencia, Maquina, Repuesto, Rol
from app.notificaciones import DESTINATARIOS, Evento, NotificadorLog
from app.services import CompraService, IncidenciaService, NoEncontrado, ReglaDeNegocio, StockService
from tests.conftest import NotificadorFalso

OPERARIO = Usuario("Operario Demo", Rol.OPERARIO)
MANTENIMIENTO = Usuario("Mantenimiento Demo", Rol.MANTENIMIENTO)


class FakeSession:
    def commit(self) -> None:
        pass


class FakeRepo:
    """Guarda lo que recibe y le asigna un id, como haría la base."""

    def __init__(self) -> None:
        self.guardados: list[object] = []

    def agregar(self, *entidades: object) -> None:
        for entidad in entidades:
            if getattr(entidad, "id", 0) is None:
                entidad.id = len(self.guardados) + 1
            self.guardados.append(entidad)


class FakeMaquinas:
    def __init__(self, *maquinas: Maquina) -> None:
        self.por_codigo = {maquina.codigo: maquina for maquina in maquinas}

    def obtener_por_codigo(self, codigo: str) -> Maquina | None:
        return self.por_codigo.get(codigo)


class FakeRepuestos(FakeRepo):
    def __init__(self, *repuestos: Repuesto) -> None:
        super().__init__()
        self.por_codigo = {repuesto.codigo: repuesto for repuesto in repuestos}

    def obtener_por_codigo(self, codigo: str, *, bloquear: bool = False) -> Repuesto | None:
        return self.por_codigo.get(codigo)

    def stock_reservado(self, repuesto_id: int) -> int:
        return 0


class FakeIncidencias(FakeRepo):
    def __init__(self, *incidencias: Incidencia) -> None:
        super().__init__()
        self.por_id = {incidencia.id: incidencia for incidencia in incidencias}

    def obtener(self, incidencia_id: int, *, bloquear: bool = False) -> Incidencia | None:
        return self.por_id.get(incidencia_id)


def rodamiento() -> Repuesto:
    return Repuesto(id=1, codigo="REP-6204", nombre="Rodamiento 6204", stock_fisico=12, umbral_minimo=5)


def incidencia(estado: EstadoIncidencia = EstadoIncidencia.EN_REPARACION) -> Incidencia:
    return Incidencia(id=7, maquina_id=3, descripcion="Vibra", turno="manana", estado=estado, reportada_por="Operario")


def servicio_de_incidencias(notificador: NotificadorFalso) -> IncidenciaService:
    servicio = IncidenciaService(FakeSession(), notificador)  # type: ignore[arg-type]
    servicio.maquinas = FakeMaquinas(Maquina(id=3, codigo="MAQ-0003", nombre="Banda 3", tipo="banda"))  # type: ignore[assignment]
    servicio.incidencias = FakeIncidencias()  # type: ignore[assignment]
    return servicio


def servicio_de_stock(notificador: NotificadorFalso, destino: Incidencia) -> StockService:
    servicio = StockService(FakeSession(), notificador)  # type: ignore[arg-type]
    servicio.repuestos = FakeRepuestos(rodamiento())  # type: ignore[assignment]
    servicio.incidencias = FakeIncidencias(destino)  # type: ignore[assignment]
    return servicio


def servicio_de_compras(notificador: NotificadorFalso) -> CompraService:
    servicio = CompraService(FakeSession(), notificador)  # type: ignore[arg-type]
    servicio.repuestos = FakeRepuestos(rodamiento())  # type: ignore[assignment]
    servicio.compras = FakeRepo()  # type: ignore[assignment]
    return servicio


def test_cada_evento_tiene_destinatarios():
    assert set(DESTINATARIOS) == set(Evento)
    assert all(DESTINATARIOS[evento] for evento in Evento)


def test_reportar_incidencia_avisa_a_mantenimiento_y_encargado():
    notificador = NotificadorFalso()

    creada = servicio_de_incidencias(notificador).reportar("MAQ-0003", "Vibra", None, [], OPERARIO)

    [aviso] = notificador.avisos
    assert aviso.evento == Evento.INCIDENCIA_REPORTADA
    assert aviso.referencias == {"incidencia": creada.codigo, "maquina": "MAQ-0003", "reportada_por": "Operario Demo"}
    assert aviso.destinatarios == ["MANTENIMIENTO", "ENCARGADO"]


def test_reportar_en_una_maquina_inexistente_no_avisa():
    notificador = NotificadorFalso()

    with pytest.raises(NoEncontrado):
        servicio_de_incidencias(notificador).reportar("MAQ-9999", "Vibra", None, [], OPERARIO)

    assert notificador.avisos == []


def test_registrar_uso_avisa_el_cambio_de_parte():
    notificador = NotificadorFalso()

    servicio_de_stock(notificador, incidencia()).registrar_uso("REP-6204", "INC-0007", 2, MANTENIMIENTO)

    [aviso] = notificador.de(Evento.CAMBIO_DE_PARTE)
    assert aviso.referencias == {
        "incidencia": "INC-0007",
        "repuesto": "REP-6204",
        "cantidad": 2,
        "usuario": "Mantenimiento Demo",
    }
    assert aviso.destinatarios == ["ENCARGADO"]


def test_un_uso_que_llega_al_minimo_avisa_el_cambio_y_despues_la_alerta():
    notificador = NotificadorFalso()

    servicio_de_stock(notificador, incidencia()).registrar_uso("REP-6204", "INC-0007", 7, MANTENIMIENTO)

    assert notificador.eventos() == [Evento.CAMBIO_DE_PARTE, Evento.ALERTA_UMBRAL]


@pytest.mark.parametrize(
    ("cantidad", "estado"),
    [(99, EstadoIncidencia.EN_REPARACION), (1, EstadoIncidencia.REPORTADA), (1, EstadoIncidencia.RESUELTA)],
    ids=["stock-insuficiente", "incidencia-sin-iniciar", "incidencia-cerrada"],
)
def test_un_uso_rechazado_no_avisa(cantidad, estado):
    notificador = NotificadorFalso()

    with pytest.raises(ReglaDeNegocio):
        servicio_de_stock(notificador, incidencia(estado)).registrar_uso("REP-6204", "INC-0007", cantidad, MANTENIMIENTO)

    assert notificador.avisos == []


def test_solicitar_compra_avisa_el_pedido():
    notificador = NotificadorFalso()

    compra, _ = servicio_de_compras(notificador).solicitar("REP-6204", 4, "Reposición", MANTENIMIENTO)

    [aviso] = notificador.avisos
    assert aviso.evento == Evento.COMPRA_SOLICITADA
    assert aviso.referencias == {
        "compra": compra.codigo,
        "repuesto": "REP-6204",
        "cantidad": 4,
        "solicitada_por": "Mantenimiento Demo",
    }
    assert aviso.destinatarios == ["ENCARGADO", "MANTENIMIENTO"]


@pytest.mark.parametrize(
    ("codigo", "cantidad", "error"),
    [("REP-0000", 1, NoEncontrado), ("REP-6204", 0, ReglaDeNegocio)],
    ids=["repuesto-inexistente", "cantidad-invalida"],
)
def test_una_compra_rechazada_no_avisa(codigo, cantidad, error):
    notificador = NotificadorFalso()

    with pytest.raises(error):
        servicio_de_compras(notificador).solicitar(codigo, cantidad, None, MANTENIMIENTO)

    assert notificador.avisos == []


def test_el_adaptador_log_escribe_evento_destinatarios_y_referencias(caplog):
    compra = Compra(id=5, repuesto_id=1, cantidad=4, solicitada_por="Encargado Demo")

    with caplog.at_level(logging.WARNING, logger="planta.notificaciones"):
        NotificadorLog().compra_solicitada(compra, rodamiento())

    assert "[COMPRA_SOLICITADA → ENCARGADO, MANTENIMIENTO]" in caplog.text
    assert "CMP-0005" in caplog.text and "REP-6204" in caplog.text
