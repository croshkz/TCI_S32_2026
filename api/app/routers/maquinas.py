from fastapi import APIRouter, Depends, status

from app.auth import Usuario, requiere_rol, usuario_actual
from app.dependencias import maquina_service
from app.models import Rol
from app.schemas import MaquinaCrear, MaquinaRespuesta
from app.services import MaquinaService

router = APIRouter(tags=["maquinas"])


@router.get("/maquinas", response_model=list[MaquinaRespuesta])
def listar_maquinas(
    _usuario: Usuario = Depends(usuario_actual),
    servicio: MaquinaService = Depends(maquina_service),
) -> list[MaquinaRespuesta]:
    return [MaquinaRespuesta.desde(ficha) for ficha in servicio.listar()]


@router.get("/maquinas/{codigo}", response_model=MaquinaRespuesta)
def obtener_maquina(
    codigo: str,
    _usuario: Usuario = Depends(usuario_actual),
    servicio: MaquinaService = Depends(maquina_service),
) -> MaquinaRespuesta:
    return MaquinaRespuesta.desde(servicio.obtener(codigo))


@router.post("/maquinas", status_code=status.HTTP_201_CREATED, response_model=MaquinaRespuesta)
def registrar_maquina(
    datos: MaquinaCrear,
    _usuario: Usuario = Depends(requiere_rol(Rol.ENCARGADO)),
    servicio: MaquinaService = Depends(maquina_service),
) -> MaquinaRespuesta:
    lista = [(linea.repuesto_codigo, linea.cantidad) for linea in datos.repuestos]
    return MaquinaRespuesta.desde(servicio.registrar(datos.codigo, datos.nombre, datos.tipo, lista))
