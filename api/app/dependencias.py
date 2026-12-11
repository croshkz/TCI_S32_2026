from fastapi import Depends
from sqlmodel import Session

from app.db import get_session
from app.notificaciones import Notificador, get_notificador
from app.services import (
    AuthService,
    CompraService,
    IncidenciaService,
    MaquinaService,
    ReservaService,
    StockService,
)


def stock_service(
    session: Session = Depends(get_session),
    notificador: Notificador = Depends(get_notificador),
) -> StockService:
    return StockService(session, notificador)


def incidencia_service(
    session: Session = Depends(get_session),
    notificador: Notificador = Depends(get_notificador),
) -> IncidenciaService:
    return IncidenciaService(session, notificador)


def reserva_service(
    session: Session = Depends(get_session),
    notificador: Notificador = Depends(get_notificador),
) -> ReservaService:
    return ReservaService(session, notificador)


def auth_service(session: Session = Depends(get_session)) -> AuthService:
    return AuthService(session)

def compra_service(
    session: Session = Depends(get_session),
    notificador: Notificador = Depends(get_notificador),
) -> CompraService:
    return CompraService(session, notificador)


def maquina_service(session: Session = Depends(get_session)) -> MaquinaService:
    return MaquinaService(session)
