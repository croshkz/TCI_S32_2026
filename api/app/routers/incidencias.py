from fastapi import APIRouter, Depends, File, Form, UploadFile, status

from app.almacenamiento import guardar_archivo
from app.auth import Usuario, requiere_rol, usuario_actual
from app.dependencias import incidencia_service
from app.models import EstadoIncidencia, Rol, Turno
from app.schemas import DestinoUso, IncidenciaDetalle, IncidenciaRespuesta, IncidenciaResumen, ResolucionCrear
from app.services import IncidenciaService

router = APIRouter(tags=["incidencias"])


@router.get("/incidencias", response_model=list[IncidenciaResumen])
def listar_incidencias(
    estado: EstadoIncidencia | None = None,
    _usuario: Usuario = Depends(usuario_actual),
    servicio: IncidenciaService = Depends(incidencia_service),
) -> list[IncidenciaResumen]:
    return [IncidenciaResumen.desde(incidencia, maquina) for incidencia, maquina in servicio.listar(estado)]


@router.get("/incidencias/{codigo}", response_model=IncidenciaDetalle)
def obtener_incidencia(
    codigo: str,
    _usuario: Usuario = Depends(usuario_actual),
    servicio: IncidenciaService = Depends(incidencia_service),
) -> IncidenciaDetalle:
    return IncidenciaDetalle.desde_detalle(servicio.obtener(codigo))


@router.post("/incidencias", status_code=status.HTTP_201_CREATED, response_model=IncidenciaRespuesta)
def crear_incidencia(
    codigo_maquina: str = Form(),
    descripcion: str = Form(min_length=1),
    turno: Turno | None = Form(default=None),
    fotos: list[UploadFile] = File(default=[]),
    usuario: Usuario = Depends(requiere_rol(Rol.OPERARIO, Rol.MANTENIMIENTO, Rol.ENCARGADO)),
    servicio: IncidenciaService = Depends(incidencia_service),
) -> IncidenciaRespuesta:
    rutas = [guardar_archivo(foto, "incidencias") for foto in fotos if foto.filename]
    incidencia = servicio.reportar(codigo_maquina, descripcion, turno, rutas, usuario)
    return IncidenciaRespuesta(id=incidencia.codigo, estado=incidencia.estado)


@router.post("/incidencias/{codigo}/reparacion", response_model=IncidenciaRespuesta)
def iniciar_reparacion(
    codigo: str,
    _usuario: Usuario = Depends(requiere_rol(Rol.MANTENIMIENTO, Rol.ENCARGADO)),
    servicio: IncidenciaService = Depends(incidencia_service),
) -> IncidenciaRespuesta:
    incidencia = servicio.iniciar_reparacion(codigo)
    return IncidenciaRespuesta(id=incidencia.codigo, estado=incidencia.estado)


@router.post("/incidencias/{codigo}/resolucion", response_model=IncidenciaDetalle)
def resolver_incidencia(
    codigo: str,
    resolucion: ResolucionCrear,
    usuario: Usuario = Depends(requiere_rol(Rol.MANTENIMIENTO, Rol.ENCARGADO)),
    servicio: IncidenciaService = Depends(incidencia_service),
) -> IncidenciaDetalle:
    return IncidenciaDetalle.desde_detalle(servicio.resolver(codigo, resolucion.informe, usuario))


@router.get("/destinos-uso", response_model=list[DestinoUso])
def listar_destinos_uso(
    _usuario: Usuario = Depends(requiere_rol(Rol.MANTENIMIENTO, Rol.ENCARGADO)),
    servicio: IncidenciaService = Depends(incidencia_service),
) -> list[DestinoUso]:
    return [DestinoUso(id=codigo, maquina=maquina) for codigo, maquina in servicio.destinos_de_uso()]
