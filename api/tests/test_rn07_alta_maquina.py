"""RN-07: al ingresar una máquina nueva se registra y se genera su lista de repuestos a mantener en stock."""

import pytest
from sqlmodel import select

from app.models import Maquina, RepuestoDeMaquina, Rol
from tests.conftest import auth

ENVASADORA = {
    "codigo": "MAQ-0004",
    "nombre": "Envasadora 1",
    "tipo": "envasadora",
    "repuestos": [
        {"repuesto_codigo": "REP-6204", "cantidad": 4},
        {"repuesto_codigo": "REP-0100", "cantidad": 5},
    ],
}


def registrar(client, datos=ENVASADORA, rol=Rol.ENCARGADO):
    return client.post("/maquinas", headers=auth(rol), json=datos)


def test_encargado_registra_maquina_con_su_lista_de_repuestos(client, session):
    respuesta = registrar(client)

    assert respuesta.status_code == 201
    assert respuesta.json() == {
        "codigo": "MAQ-0004",
        "nombre": "Envasadora 1",
        "tipo": "envasadora",
        "repuestos": [
            {
                "repuesto_codigo": "REP-0100",
                "repuesto_nombre": "Correa dentada HTD 8M",
                "cantidad": 5,
                "stock_disponible": 3,
                "faltante": 2,
            },
            {
                "repuesto_codigo": "REP-6204",
                "repuesto_nombre": "Rodamiento 6204",
                "cantidad": 4,
                "stock_disponible": 12,
                "faltante": 0,
            },
        ],
    }
    maquina = session.exec(select(Maquina).where(Maquina.codigo == "MAQ-0004")).one()
    lineas = session.exec(select(RepuestoDeMaquina).where(RepuestoDeMaquina.maquina_id == maquina.id)).all()
    assert len(lineas) == 2


def test_la_maquina_nueva_queda_disponible_para_reportar_incidencias(client):
    registrar(client)

    respuesta = client.post(
        "/incidencias",
        headers=auth(Rol.OPERARIO),
        data={"codigo_maquina": "MAQ-0004", "descripcion": "La envasadora no sella."},
    )

    assert respuesta.status_code == 201


def test_el_listado_incluye_las_maquinas_del_seed_y_la_nueva(client):
    registrar(client)

    maquinas = client.get("/maquinas", headers=auth(Rol.CONSULTA)).json()

    assert [maquina["codigo"] for maquina in maquinas] == ["MAQ-0001", "MAQ-0002", "MAQ-0003", "MAQ-0004"]
    assert maquinas[0]["repuestos"] == []
    assert len(maquinas[3]["repuestos"]) == 2


def test_la_ficha_descuenta_lo_reservado_del_disponible(client):
    registrar(client)
    client.post(
        "/reservas",
        headers=auth(Rol.MANTENIMIENTO),
        json={"repuesto_codigo": "REP-6204", "cantidad": 10, "motivo": "Preventivo Caldera 2"},
    )

    ficha = client.get("/maquinas/MAQ-0004", headers=auth(Rol.OPERARIO)).json()

    rodamiento = next(linea for linea in ficha["repuestos"] if linea["repuesto_codigo"] == "REP-6204")
    assert rodamiento["stock_disponible"] == 2
    assert rodamiento["faltante"] == 2


def test_maquina_inexistente_devuelve_404(client):
    respuesta = client.get("/maquinas/MAQ-9999", headers=auth(Rol.ENCARGADO))

    assert respuesta.status_code == 404
    assert respuesta.json()["codigo"] == "NO_ENCONTRADO"


@pytest.mark.parametrize("rol", [Rol.OPERARIO, Rol.MANTENIMIENTO, Rol.CONSULTA])
def test_solo_el_encargado_registra_maquinas(client, session, rol):
    respuesta = registrar(client, rol=rol)

    assert respuesta.status_code == 403
    assert session.exec(select(Maquina).where(Maquina.codigo == "MAQ-0004")).first() is None


def test_sin_token_no_se_registra(client):
    assert client.post("/maquinas", json=ENVASADORA).status_code == 401


def test_codigo_existente_devuelve_409(client):
    respuesta = registrar(client, {**ENVASADORA, "codigo": "MAQ-0001"})

    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "MAQUINA_DUPLICADA"


def test_repuesto_repetido_en_la_lista_devuelve_409(client):
    datos = {
        **ENVASADORA,
        "repuestos": [
            {"repuesto_codigo": "REP-6204", "cantidad": 4},
            {"repuesto_codigo": "REP-6204", "cantidad": 2},
        ],
    }

    respuesta = registrar(client, datos)

    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "REPUESTO_DUPLICADO"


def test_repuesto_inexistente_no_deja_la_maquina_a_medias(client, session):
    datos = {
        **ENVASADORA,
        "repuestos": [
            {"repuesto_codigo": "REP-6204", "cantidad": 4},
            {"repuesto_codigo": "REP-9999", "cantidad": 1},
        ],
    }

    respuesta = registrar(client, datos)

    assert respuesta.status_code == 404
    assert session.exec(select(Maquina).where(Maquina.codigo == "MAQ-0004")).first() is None
    assert session.exec(select(RepuestoDeMaquina)).all() == []


@pytest.mark.parametrize(
    "cambio",
    [
        {"repuestos": []},
        {"repuestos": [{"repuesto_codigo": "REP-6204", "cantidad": 0}]},
        {"codigo": ""},
        {"nombre": "   "},
        {"repuestos": [{"repuesto_codigo": " ", "cantidad": 1}]},
    ],
)
def test_datos_invalidos_devuelven_422(client, cambio):
    respuesta = registrar(client, {**ENVASADORA, **cambio})

    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "DATOS_INVALIDOS"

