"""CR-02: una incidencia se cierra con informe de resolución persistido, el cierre impide nuevos usos y avisa."""

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.models import EstadoIncidencia, Incidencia, LineaUso, Rol
from app.seed import PASSWORD_DEMO
from tests.conftest import auth, repuesto

OPERARIO = auth(Rol.OPERARIO)
MANTENIMIENTO = auth(Rol.MANTENIMIENTO)
ENCARGADO = auth(Rol.ENCARGADO)
CONSULTA = auth(Rol.CONSULTA)

INFORME = "Se reemplazó el rodamiento del motor principal y se verificó que no vibre."


def incidencia_en_reparacion(client) -> str:
    codigo = client.post(
        "/incidencias",
        headers=OPERARIO,
        data={"codigo_maquina": "MAQ-0003", "descripcion": "Vibración anormal en el motor"},
    ).json()["id"]
    assert client.post(f"/incidencias/{codigo}/reparacion", headers=MANTENIMIENTO).status_code == 200
    return codigo


def resolver(client, codigo: str, informe: str = INFORME, headers=MANTENIMIENTO):
    return client.post(f"/incidencias/{codigo}/resolucion", headers=headers, json={"informe": informe})


def en_otra_sesion(engine, codigo: str) -> tuple:
    """Lee la incidencia con una conexión nueva a PostgreSQL, ajena a la que usó la API."""
    with Session(engine) as otra:
        incidencia = otra.exec(select(Incidencia).where(Incidencia.id == int(codigo.split("-")[1]))).one()
        return incidencia.estado, incidencia.informe_resolucion, incidencia.resuelta_por, incidencia.resuelta_en


def sin_cambios(engine, codigo: str) -> None:
    assert en_otra_sesion(engine, codigo) == (EstadoIncidencia.EN_REPARACION, None, None, None)


def iniciar_sesion(client, usuario: str) -> dict[str, str]:
    token = client.post("/auth/login", json={"usuario": usuario, "password": PASSWORD_DEMO}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def usar(client, codigo: str, cantidad: int = 1):
    return client.post(
        "/repuestos/REP-6204/usos",
        headers=MANTENIMIENTO,
        json={"destino_id": codigo, "cantidad": cantidad},
    )


def test_flujo_reportar_iniciar_usar_resolver_persiste_el_informe(client, session, engine, notificador):
    codigo = incidencia_en_reparacion(client)
    assert usar(client, codigo, 2).status_code == 201

    respuesta = resolver(client, codigo)

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["id"] == codigo
    assert cuerpo["estado"] == EstadoIncidencia.RESUELTA
    assert cuerpo["maquina"] == "Banda 3"
    assert cuerpo["informe"]["texto"] == INFORME
    assert cuerpo["informe"]["resuelta_por"] == "Mantenimiento Demo"
    assert [(uso["repuesto_codigo"], uso["cantidad"]) for uso in cuerpo["repuestos_usados"]] == [("REP-6204", 2)]

    estado, informe, resuelta_por, resuelta_en = en_otra_sesion(engine, codigo)
    assert (estado, informe, resuelta_por) == (EstadoIncidencia.RESUELTA, INFORME, "Mantenimiento Demo")
    assert resuelta_en is not None


def test_el_informe_se_recupera_desde_otra_sesion_de_usuario(client, engine):
    codigo = incidencia_en_reparacion(client)
    resuelto = resolver(client, codigo, headers=iniciar_sesion(client, "mantenimiento")).json()

    detalle = client.get(f"/incidencias/{codigo}", headers=iniciar_sesion(client, "gerencia"))

    assert detalle.status_code == 200
    assert detalle.json() == resuelto
    assert detalle.json()["informe"]["texto"] == INFORME
    assert en_otra_sesion(engine, codigo)[1] == INFORME


def test_el_cierre_produce_un_aviso(client, notificador):
    codigo = incidencia_en_reparacion(client)

    resolver(client, codigo, headers=ENCARGADO)

    assert notificador.resoluciones == [(codigo, "Banda 3", "Encargado Demo")]


def test_una_incidencia_resuelta_no_acepta_nuevos_usos(client, session):
    codigo = incidencia_en_reparacion(client)
    assert usar(client, codigo).status_code == 201
    resolver(client, codigo)
    stock_antes = repuesto(session).stock_fisico

    respuesta = usar(client, codigo)

    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "DESTINO_INVALIDO"
    assert repuesto(session).stock_fisico == stock_antes
    incidencia_id = int(codigo.split("-")[1])
    assert len(session.exec(select(LineaUso).where(LineaUso.incidencia_id == incidencia_id)).all()) == 1


def test_una_incidencia_resuelta_deja_de_ser_destino_de_uso(client):
    codigo = incidencia_en_reparacion(client)
    resolver(client, codigo)

    destinos = [destino["id"] for destino in client.get("/destinos-uso", headers=MANTENIMIENTO).json()]

    assert codigo not in destinos


def test_no_se_resuelve_una_incidencia_que_no_esta_en_reparacion(client, engine, notificador):
    codigo = client.post(
        "/incidencias",
        headers=OPERARIO,
        data={"codigo_maquina": "MAQ-0003", "descripcion": "Correa floja"},
    ).json()["id"]

    respuesta = resolver(client, codigo)

    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "TRANSICION_INVALIDA"
    assert en_otra_sesion(engine, codigo) == (EstadoIncidencia.REPORTADA, None, None, None)
    assert notificador.resoluciones == []


def test_no_se_resuelve_dos_veces(client, engine, notificador):
    codigo = incidencia_en_reparacion(client)
    resolver(client, codigo)
    cierre_original = en_otra_sesion(engine, codigo)

    respuesta = resolver(client, codigo, "Segundo informe que no debería guardarse.", headers=ENCARGADO)

    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "TRANSICION_INVALIDA"
    assert en_otra_sesion(engine, codigo) == cierre_original
    assert len(notificador.resoluciones) == 1


@pytest.mark.parametrize("informe", ["Listo", "          ok           "], ids=["corto", "con-espacios"])
def test_el_informe_tiene_que_describir_el_trabajo(client, engine, informe, notificador):
    codigo = incidencia_en_reparacion(client)

    respuesta = resolver(client, codigo, informe)

    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "INFORME_REQUERIDO"
    sin_cambios(engine, codigo)
    assert notificador.resoluciones == []


@pytest.mark.parametrize("cuerpo", [{"informe": ""}, {}, {"informe": "x" * 2001}], ids=["vacio", "ausente", "largo"])
def test_informe_vacio_ausente_o_demasiado_largo_da_422(client, engine, cuerpo, notificador):
    codigo = incidencia_en_reparacion(client)

    respuesta = client.post(f"/incidencias/{codigo}/resolucion", headers=MANTENIMIENTO, json=cuerpo)

    assert respuesta.status_code == 422
    sin_cambios(engine, codigo)
    assert notificador.resoluciones == []


@pytest.mark.parametrize("rol", [Rol.OPERARIO, Rol.CONSULTA])
def test_solo_mantenimiento_o_encargado_resuelven(client, engine, rol, notificador):
    codigo = incidencia_en_reparacion(client)

    respuesta = resolver(client, codigo, headers=auth(rol))

    assert respuesta.status_code == 403
    assert respuesta.json()["codigo"] == "PERMISO_DENEGADO"
    sin_cambios(engine, codigo)
    assert notificador.resoluciones == []


def test_sin_sesion_no_se_resuelve(client, engine, notificador):
    codigo = incidencia_en_reparacion(client)

    respuesta = client.post(f"/incidencias/{codigo}/resolucion", json={"informe": INFORME})

    assert respuesta.status_code == 401
    sin_cambios(engine, codigo)
    assert notificador.resoluciones == []


def test_resolver_una_incidencia_inexistente_da_404(client):
    assert resolver(client, "INC-9999").status_code == 404


def test_detalle_sin_resolver_no_tiene_informe(client):
    detalle = client.get("/incidencias/INC-0001", headers=CONSULTA)

    assert detalle.status_code == 200
    assert detalle.json()["estado"] == EstadoIncidencia.EN_REPARACION
    assert detalle.json()["informe"] is None


def test_listado_filtra_por_estado(client):
    codigo = incidencia_en_reparacion(client)
    resolver(client, codigo)

    en_reparacion = client.get("/incidencias", headers=CONSULTA, params={"estado": "EN_REPARACION"}).json()
    resueltas = client.get("/incidencias", headers=CONSULTA, params={"estado": "RESUELTA"}).json()

    assert codigo not in [item["id"] for item in en_reparacion]
    assert all(item["estado"] == "EN_REPARACION" for item in en_reparacion)
    assert [item["id"] for item in resueltas] == [codigo]


def test_la_base_no_acepta_una_incidencia_resuelta_sin_informe(session):
    incidencia = session.exec(select(Incidencia).where(Incidencia.id == 1)).one()
    incidencia.estado = EstadoIncidencia.RESUELTA

    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
