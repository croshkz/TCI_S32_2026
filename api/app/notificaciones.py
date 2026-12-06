"""Puerto de notificación (RN-09) con un adaptador falso que escribe en el log.

RN-09 pide avisar por correo de incidentes, cambios de parte, solicitudes de compra, informes de
resolución y alertas de umbral. Los servicios solo anuncian el evento después de confirmar la
transacción, así una operación rechazada nunca avisa éxito. Cada evento tiene destinatarios fijos
por rol; un adaptador de correo real resolvería cada rol a sus direcciones.
"""

import logging
from enum import StrEnum
from typing import Protocol

from app.models import Compra, Incidencia, Maquina, Repuesto, Reserva, Rol

logger = logging.getLogger("planta.notificaciones")


class Evento(StrEnum):
    INCIDENCIA_REPORTADA = "INCIDENCIA_REPORTADA"
    CAMBIO_DE_PARTE = "CAMBIO_DE_PARTE"
    COMPRA_SOLICITADA = "COMPRA_SOLICITADA"
    INCIDENCIA_RESUELTA = "INCIDENCIA_RESUELTA"
    ALERTA_UMBRAL = "ALERTA_UMBRAL"
    RESERVA_LIBERADA = "RESERVA_LIBERADA"


DESTINATARIOS: dict[Evento, tuple[Rol, ...]] = {
    # Mantenimiento atiende la falla; el Encargado de turno queda al tanto.
    Evento.INCIDENCIA_REPORTADA: (Rol.MANTENIMIENTO, Rol.ENCARGADO),
    # El Encargado controla qué repuestos salen del pañol y para qué máquina.
    Evento.CAMBIO_DE_PARTE: (Rol.ENCARGADO,),
    # El Encargado gestiona el pedido y Mantenimiento espera la recepción.
    Evento.COMPRA_SOLICITADA: (Rol.ENCARGADO, Rol.MANTENIMIENTO),
    # Quien reportó (Operario) sabe que la máquina volvió; el Encargado cierra el circuito.
    Evento.INCIDENCIA_RESUELTA: (Rol.OPERARIO, Rol.ENCARGADO),
    Evento.ALERTA_UMBRAL: (Rol.ENCARGADO, Rol.MANTENIMIENTO),
    # RN-05: se avisa al responsable del preventivo afectado.
    Evento.RESERVA_LIBERADA: (Rol.MANTENIMIENTO, Rol.ENCARGADO),
}


def destinatarios(evento: Evento) -> list[str]:
    return [str(rol) for rol in DESTINATARIOS[evento]]


class Notificador(Protocol):
    def incidencia_reportada(self, incidencia: Incidencia, maquina: Maquina) -> None: ...

    def cambio_de_parte(self, incidencia: Incidencia, repuesto: Repuesto, cantidad: int, usuario: str) -> None: ...

    def compra_solicitada(self, compra: Compra, repuesto: Repuesto) -> None: ...

    def alerta_umbral(self, repuesto: Repuesto, stock_disponible: int) -> None: ...

    def reserva_liberada(self, reserva: Reserva, repuesto: Repuesto, autorizada_por: str) -> None: ...

    def incidencia_resuelta(self, incidencia: Incidencia, maquina: Maquina) -> None: ...


class NotificadorLog:
    def _avisar(self, evento: Evento, mensaje: str, *args: object) -> None:
        logger.warning("[%s → %s] " + mensaje, evento, ", ".join(destinatarios(evento)), *args)

    def incidencia_reportada(self, incidencia: Incidencia, maquina: Maquina) -> None:
        self._avisar(
            Evento.INCIDENCIA_REPORTADA,
            "Incidencia %s en %s reportada por %s: %s",
            incidencia.codigo,
            maquina.nombre,
            incidencia.reportada_por,
            incidencia.descripcion,
        )

    def cambio_de_parte(self, incidencia: Incidencia, repuesto: Repuesto, cantidad: int, usuario: str) -> None:
        self._avisar(
            Evento.CAMBIO_DE_PARTE,
            "%s usó %s unidades de %s en la incidencia %s",
            usuario,
            cantidad,
            repuesto.codigo,
            incidencia.codigo,
        )

    def compra_solicitada(self, compra: Compra, repuesto: Repuesto) -> None:
        self._avisar(
            Evento.COMPRA_SOLICITADA,
            "Compra %s solicitada por %s: %s unidades de %s",
            compra.codigo,
            compra.solicitada_por,
            compra.cantidad,
            repuesto.codigo,
        )

    def alerta_umbral(self, repuesto: Repuesto, stock_disponible: int) -> None:
        self._avisar(
            Evento.ALERTA_UMBRAL,
            "Alerta de umbral: %s quedó con %s disponibles (mínimo %s)",
            repuesto.codigo,
            stock_disponible,
            repuesto.umbral_minimo,
        )

    def reserva_liberada(self, reserva: Reserva, repuesto: Repuesto, autorizada_por: str) -> None:
        self._avisar(
            Evento.RESERVA_LIBERADA,
            "Reserva %s liberada por %s: %s unidades de %s vuelven a estar disponibles",
            reserva.codigo,
            autorizada_por,
            reserva.cantidad,
            repuesto.codigo,
        )

    def incidencia_resuelta(self, incidencia: Incidencia, maquina: Maquina) -> None:
        self._avisar(
            Evento.INCIDENCIA_RESUELTA,
            "Incidencia %s de %s resuelta por %s: %s",
            incidencia.codigo,
            maquina.nombre,
            incidencia.resuelta_por,
            incidencia.informe_resolucion,
        )


def get_notificador() -> Notificador:
    return NotificadorLog()
