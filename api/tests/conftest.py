import os
import secrets
from collections.abc import Iterator
from dataclasses import dataclass, field

# La API no arranca sin un secreto seguro: si el entorno no define uno, la suite usa uno
# aleatorio por corrida, antes de importar la aplicación.
os.environ.setdefault("JWT_SECRET", secrets.token_urlsafe(48))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import URL, Engine, make_url, text
from sqlmodel import Session, SQLModel, create_engine, select

from app.auth import Usuario, crear_token
from app.db import get_session
from app.main import app
from app.models import Compra, Incidencia, Maquina, Repuesto, Reserva, Rol
from app.notificaciones import Evento, destinatarios, get_notificador
from app.seed import CUENTAS_DEMO, sembrar

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL", "postgresql+psycopg://planta:planta@localhost:5432/planta_test"
)
CUENTAS = {cuenta.rol: cuenta for cuenta in CUENTAS_DEMO}


@dataclass(frozen=True)
class Aviso:
    evento: Evento
    referencias: dict[str, object]
    destinatarios: list[str]


@dataclass
class NotificadorFalso:
    """Espía del puerto RN-09: guarda cada aviso con su evento, referencias y destinatarios."""

    avisos: list[Aviso] = field(default_factory=list)
    alertas: list[tuple[str, int]] = field(default_factory=list)
    liberaciones: list[tuple[str, str]] = field(default_factory=list)
    resoluciones: list[tuple[str, str, str]] = field(default_factory=list)

    def eventos(self) -> list[Evento]:
        return [aviso.evento for aviso in self.avisos]

    def de(self, evento: Evento) -> list[Aviso]:
        return [aviso for aviso in self.avisos if aviso.evento == evento]

    def _registrar(self, evento: Evento, **referencias: object) -> None:
        self.avisos.append(Aviso(evento, referencias, destinatarios(evento)))

    def incidencia_reportada(self, incidencia: Incidencia, maquina: Maquina) -> None:
        self._registrar(
            Evento.INCIDENCIA_REPORTADA,
            incidencia=incidencia.codigo,
            maquina=maquina.codigo,
            reportada_por=incidencia.reportada_por,
        )

    def cambio_de_parte(self, incidencia: Incidencia, repuesto: Repuesto, cantidad: int, usuario: str) -> None:
        self._registrar(
            Evento.CAMBIO_DE_PARTE,
            incidencia=incidencia.codigo,
            repuesto=repuesto.codigo,
            cantidad=cantidad,
            usuario=usuario,
        )

    def compra_solicitada(self, compra: Compra, repuesto: Repuesto) -> None:
        self._registrar(
            Evento.COMPRA_SOLICITADA,
            compra=compra.codigo,
            repuesto=repuesto.codigo,
            cantidad=compra.cantidad,
            solicitada_por=compra.solicitada_por,
        )

    def alerta_umbral(self, repuesto: Repuesto, stock_disponible: int) -> None:
        self.alertas.append((repuesto.codigo, stock_disponible))
        self._registrar(Evento.ALERTA_UMBRAL, repuesto=repuesto.codigo, disponible=stock_disponible)

    def reserva_liberada(self, reserva: Reserva, repuesto: Repuesto, autorizada_por: str) -> None:
        self.liberaciones.append((reserva.codigo, autorizada_por))
        self._registrar(
            Evento.RESERVA_LIBERADA, reserva=reserva.codigo, repuesto=repuesto.codigo, autorizada_por=autorizada_por
        )

    def incidencia_resuelta(self, incidencia: Incidencia, maquina: Maquina) -> None:
        self.resoluciones.append((incidencia.codigo, maquina.nombre, incidencia.resuelta_por))
        self._registrar(
            Evento.INCIDENCIA_RESUELTA,
            incidencia=incidencia.codigo,
            maquina=maquina.codigo,
            resuelta_por=incidencia.resuelta_por,
        )


def _crear_base_si_no_existe(url: URL) -> None:
    servidor = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with servidor.connect() as conexion:
        existe = conexion.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :nombre"), {"nombre": url.database}
        ).scalar()
        if not existe:
            conexion.execute(text(f'CREATE DATABASE "{url.database}"'))
    servidor.dispose()


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    url = make_url(TEST_DATABASE_URL)
    _crear_base_si_no_existe(url)
    engine = create_engine(url)
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    """Cada test arranca con las tablas vacías, los ids reiniciados y el seed cargado."""
    tablas = ", ".join(f'"{tabla.name}"' for tabla in SQLModel.metadata.sorted_tables)
    with engine.begin() as conexion:
        conexion.execute(text(f"TRUNCATE {tablas} RESTART IDENTITY CASCADE"))
    with Session(engine) as session:
        sembrar(session)
        yield session


@pytest.fixture
def notificador() -> NotificadorFalso:
    return NotificadorFalso()


@pytest.fixture
def client(session: Session, notificador: NotificadorFalso, tmp_path, monkeypatch) -> Iterator[TestClient]:
    monkeypatch.setattr("app.almacenamiento.UPLOAD_DIR", tmp_path)
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_notificador] = lambda: notificador
    with TestClient(app) as cliente:
        yield cliente
    app.dependency_overrides.clear()


def auth(rol: Rol) -> dict[str, str]:
    cuenta = CUENTAS[rol]
    return {"Authorization": f"Bearer {crear_token(cuenta.usuario, cuenta.nombre, cuenta.rol)}"}


def usuario(rol: Rol) -> Usuario:
    return Usuario(CUENTAS[rol].nombre, rol)


def repuesto(session: Session, codigo: str = "REP-6204") -> Repuesto:
    session.expire_all()
    return session.exec(select(Repuesto).where(Repuesto.codigo == codigo)).one()
