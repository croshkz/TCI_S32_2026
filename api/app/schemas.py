from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.models import EstadoCompra, EstadoIncidencia, EstadoReserva, Incidencia, Maquina, MovimientoStock, Rol, TipoMovimiento, Turno
from app.services import DetalleIncidencia, EstadoStock, FichaMaquina


class ErrorRespuesta(BaseModel):
    codigo: str
    mensaje: str


class HealthRespuesta(BaseModel):
    status: str


class UsuarioRespuesta(BaseModel):
    nombre: str
    rol: Rol


class LoginPedido(BaseModel):
    usuario: str = Field(min_length=1)
    password: str = Field(min_length=1)


class LoginRespuesta(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expira_en: int
    usuario: UsuarioRespuesta


class IncidenciaRespuesta(BaseModel):
    id: str
    estado: EstadoIncidencia


class IncidenciaResumen(IncidenciaRespuesta):
    maquina: str
    descripcion: str
    creada_en: datetime

    @classmethod
    def desde(cls, incidencia: Incidencia, maquina: Maquina) -> "IncidenciaResumen":
        return cls(
            id=incidencia.codigo,
            estado=incidencia.estado,
            maquina=maquina.nombre,
            descripcion=incidencia.descripcion,
            creada_en=incidencia.creada_en,
        )


class RepuestoUsado(BaseModel):
    repuesto_codigo: str
    repuesto_nombre: str
    cantidad: int
    usuario: str
    fecha: datetime


class InformeResolucion(BaseModel):
    texto: str
    resuelta_por: str
    resuelta_en: datetime


class IncidenciaDetalle(IncidenciaResumen):
    turno: Turno
    reportada_por: str
    repuestos_usados: list[RepuestoUsado]
    informe: InformeResolucion | None

    @classmethod
    def desde_detalle(cls, detalle: DetalleIncidencia) -> "IncidenciaDetalle":
        incidencia = detalle.incidencia
        informe = None
        if incidencia.informe_resolucion is not None:
            informe = InformeResolucion(
                texto=incidencia.informe_resolucion,
                resuelta_por=incidencia.resuelta_por,
                resuelta_en=incidencia.resuelta_en,
            )
        return cls(
            **IncidenciaResumen.desde(incidencia, detalle.maquina).model_dump(),
            turno=incidencia.turno,
            reportada_por=incidencia.reportada_por,
            repuestos_usados=[
                RepuestoUsado(
                    repuesto_codigo=repuesto.codigo,
                    repuesto_nombre=repuesto.nombre,
                    cantidad=linea.cantidad,
                    usuario=linea.usuario,
                    fecha=linea.fecha,
                )
                for linea, repuesto in detalle.usos
            ],
            informe=informe,
        )


class ResolucionCrear(BaseModel):
    informe: str = Field(min_length=1, max_length=2000)


class DestinoUso(BaseModel):
    id: str
    maquina: str


class StockRespuesta(BaseModel):
    stock_fisico: int
    stock_reservado: int
    stock_disponible: int

    @classmethod
    def desde(cls, estado: EstadoStock) -> "StockRespuesta":
        return cls(
            stock_fisico=estado.repuesto.stock_fisico,
            stock_reservado=estado.stock_reservado,
            stock_disponible=estado.stock_disponible,
        )


class RepuestoRespuesta(StockRespuesta):
    codigo: str
    nombre: str
    lote: str | None
    ubicacion: str | None
    umbral_minimo: int

    @classmethod
    def desde(cls, estado: EstadoStock) -> "RepuestoRespuesta":
        repuesto = estado.repuesto
        return cls(
            codigo=repuesto.codigo,
            nombre=repuesto.nombre,
            lote=repuesto.lote,
            ubicacion=repuesto.ubicacion_codigo,
            umbral_minimo=repuesto.umbral_minimo,
            **StockRespuesta.desde(estado).model_dump(),
        )


class UsoCrear(BaseModel):
    destino_id: str
    cantidad: int = Field(default=1, ge=1)


class UsoRespuesta(StockRespuesta):
    alerta_umbral: bool

    @classmethod
    def desde(cls, estado: EstadoStock) -> "UsoRespuesta":
        return cls(alerta_umbral=estado.bajo_umbral, **StockRespuesta.desde(estado).model_dump())


class MovimientoRespuesta(BaseModel):
    tipo: TipoMovimiento
    cantidad: int
    referencia: str
    usuario: str
    fecha: datetime

    @classmethod
    def desde(cls, movimiento: MovimientoStock) -> "MovimientoRespuesta":
        return cls(
            tipo=movimiento.tipo,
            cantidad=movimiento.cantidad,
            referencia=movimiento.referencia,
            usuario=movimiento.usuario,
            fecha=movimiento.fecha,
        )


class ReservaCrear(BaseModel):
    repuesto_codigo: str
    cantidad: int = Field(ge=1)
    motivo: str = Field(min_length=1)


class ReservaRespuesta(BaseModel):
    id: str
    repuesto_codigo: str
    cantidad: int
    motivo: str
    estado: EstadoReserva


class ReservaOperacionRespuesta(BaseModel):
    reserva: ReservaRespuesta
    stock: StockRespuesta
    alerta_umbral: bool

class CompraCrear(BaseModel):
    repuesto_codigo: str
    cantidad: int = Field(ge=1)
    motivo: str | None = Field(default=None, max_length=500)


class CompraRespuesta(BaseModel):
    id: str
    repuesto_codigo: str
    repuesto_nombre: str
    cantidad: int
    motivo: str | None
    estado: EstadoCompra
    solicitada_por: str
    creada_en: datetime
    recibida_por: str | None
    recibida_en: datetime | None


Codigo = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Nombre = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
TipoMaquina = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class RepuestoDeMaquinaCrear(BaseModel):
    repuesto_codigo: Codigo
    cantidad: int = Field(ge=1)


class MaquinaCrear(BaseModel):
    codigo: Codigo
    nombre: Nombre
    tipo: TipoMaquina
    repuestos: list[RepuestoDeMaquinaCrear] = Field(min_length=1)


class RepuestoDeMaquinaRespuesta(BaseModel):
    repuesto_codigo: str
    repuesto_nombre: str
    cantidad: int
    stock_disponible: int
    faltante: int


class MaquinaRespuesta(BaseModel):
    codigo: str
    nombre: str
    tipo: str
    repuestos: list[RepuestoDeMaquinaRespuesta]

    @classmethod
    def desde(cls, ficha: FichaMaquina) -> "MaquinaRespuesta":
        maquina = ficha.maquina
        return cls(
            codigo=maquina.codigo,
            nombre=maquina.nombre,
            tipo=maquina.tipo,
            repuestos=[
                RepuestoDeMaquinaRespuesta(
                    repuesto_codigo=estado.repuesto.codigo,
                    repuesto_nombre=estado.repuesto.nombre,
                    cantidad=linea.cantidad,
                    stock_disponible=estado.stock_disponible,
                    faltante=max(0, linea.cantidad - estado.stock_disponible),
                )
                for linea, estado in ficha.repuestos
            ],
        )
