from fastapi import APIRouter, Depends, status

from app.auth import Usuario, requiere_rol, usuario_actual
from app.dependencias import compra_service
from app.models import Compra, EstadoCompra, Repuesto, Rol
from app.schemas import CompraCrear, CompraRespuesta
from app.services import CompraService

router = APIRouter(tags=["compras"])


def a_respuesta(compra: Compra, repuesto: Repuesto) -> CompraRespuesta:
    return CompraRespuesta(
        id=compra.codigo,
        repuesto_codigo=repuesto.codigo,
        repuesto_nombre=repuesto.nombre,
        cantidad=compra.cantidad,
        motivo=compra.motivo,
        estado=compra.estado,
        solicitada_por=compra.solicitada_por,
        creada_en=compra.creada_en,
        recibida_por=compra.recibida_por,
        recibida_en=compra.recibida_en,
    )


@router.get("/compras", response_model=list[CompraRespuesta])
def listar_compras(
    estado: EstadoCompra | None = None,
    _usuario: Usuario = Depends(usuario_actual),
    servicio: CompraService = Depends(compra_service),
) -> list[CompraRespuesta]:
    return [a_respuesta(compra, repuesto) for compra, repuesto in servicio.listar(estado)]


@router.post("/compras", status_code=status.HTTP_201_CREATED, response_model=CompraRespuesta)
def solicitar_compra(
    datos: CompraCrear,
    usuario: Usuario = Depends(requiere_rol(Rol.MANTENIMIENTO, Rol.ENCARGADO)),
    servicio: CompraService = Depends(compra_service),
) -> CompraRespuesta:
    compra, repuesto = servicio.solicitar(datos.repuesto_codigo, datos.cantidad, datos.motivo, usuario)
    return a_respuesta(compra, repuesto)