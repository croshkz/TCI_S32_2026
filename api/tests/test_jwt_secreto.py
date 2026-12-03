"""CR-03: la API exige un JWT_SECRET externo y seguro, y rechaza las claves que fueron publicadas."""

import os
import secrets
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
import yaml
from sqlmodel import select

from app import config
from app.auth import crear_token
from app.config import CLAVES_COMPROMETIDAS, ConfiguracionInvalida, validar_jwt_secret
from app.models import EstadoReserva, Incidencia, LineaUso, MovimientoStock, Recepcion, Reserva, Rol
from tests.conftest import CUENTAS, auth, repuesto

DIRECTORIO_API = Path(__file__).resolve().parent.parent
RAIZ = DIRECTORIO_API.parent


def token_firmado_con(clave: str, rol: Rol = Rol.ENCARGADO) -> str:
    ahora = datetime.now(timezone.utc)
    cuenta = CUENTAS[rol]
    return jwt.encode(
        {"sub": cuenta.usuario, "nombre": cuenta.nombre, "rol": rol.value, "iat": ahora, "exp": ahora + timedelta(hours=1)},
        clave,
        algorithm="HS256",
    )


def arrancar_api(jwt_secret: str | None) -> subprocess.CompletedProcess[str]:
    """Importa la aplicación en un proceso nuevo, como lo hace uvicorn al arrancar."""
    entorno = {clave: valor for clave, valor in os.environ.items() if clave != "JWT_SECRET"}
    if jwt_secret is not None:
        entorno["JWT_SECRET"] = jwt_secret
    entorno["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=DIRECTORIO_API,
        env=entorno,
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )


@pytest.mark.parametrize("valor", [None, "", "   "], ids=["ausente", "vacio", "espacios"])
def test_sin_secreto_no_se_acepta(valor):
    with pytest.raises(ConfiguracionInvalida, match="no está definido"):
        validar_jwt_secret(valor)


def test_secreto_corto_no_se_acepta():
    with pytest.raises(ConfiguracionInvalida, match="demasiado corto"):
        validar_jwt_secret(secrets.token_urlsafe(16))


def test_secreto_repetitivo_no_se_acepta():
    with pytest.raises(ConfiguracionInvalida, match="predecible"):
        validar_jwt_secret("a" * 64)


@pytest.mark.parametrize("clave", sorted(CLAVES_COMPROMETIDAS))
def test_claves_publicadas_estan_revocadas(clave):
    with pytest.raises(ConfiguracionInvalida, match="revocada"):
        validar_jwt_secret(clave)


def test_el_error_no_muestra_el_secreto():
    clave = "corta-pero-secreta"
    with pytest.raises(ConfiguracionInvalida) as error:
        validar_jwt_secret(clave)
    assert clave not in str(error.value)


def test_secreto_aleatorio_se_acepta():
    clave = secrets.token_urlsafe(48)
    assert validar_jwt_secret(f"  {clave}\n") == clave


def test_la_api_en_uso_no_tiene_una_clave_publicada():
    assert config.JWT_SECRET not in CLAVES_COMPROMETIDAS
    assert len(config.JWT_SECRET) >= config.JWT_SECRET_LARGO_MINIMO


def test_la_api_no_arranca_sin_secreto():
    resultado = arrancar_api(None)

    assert resultado.returncode != 0
    assert "ConfiguracionInvalida" in resultado.stderr
    assert "JWT_SECRET no está definido" in resultado.stderr


def test_la_api_no_arranca_con_la_clave_demo_anterior():
    resultado = arrancar_api("desarrollo-tci-s32-cambiar-en-produccion")

    assert resultado.returncode != 0
    assert "revocada" in resultado.stderr


def test_la_api_arranca_con_un_secreto_seguro():
    resultado = arrancar_api(secrets.token_urlsafe(48))

    assert resultado.returncode == 0, resultado.stderr


@pytest.mark.parametrize("clave", sorted(CLAVES_COMPROMETIDAS))
def test_token_firmado_con_una_clave_demo_anterior_da_401(client, clave):
    respuesta = client.get("/auth/me", headers={"Authorization": f"Bearer {token_firmado_con(clave)}"})

    assert respuesta.status_code == 401
    assert respuesta.json()["codigo"] == "NO_AUTENTICADO"


def _token_alterado() -> str:
    token = crear_token("operario", "Operario Demo", Rol.OPERARIO)
    cabecera, _, firma = token.split(".")
    claims = jwt.decode(token, options={"verify_signature": False})
    claims["rol"] = Rol.ENCARGADO.value
    payload = jwt.utils.base64url_encode(jwt.api_jws.json.dumps(claims).encode()).decode()
    return f"{cabecera}.{payload}.{firma}"


TOKENS_INVALIDOS = {
    **{f"clave-publicada-{indice}": lambda c=clave: token_firmado_con(c) for indice, clave in enumerate(sorted(CLAVES_COMPROMETIDAS))},
    "otra-clave-segura": lambda: token_firmado_con(secrets.token_urlsafe(48)),
    "rol-alterado": _token_alterado,
    "vencido": lambda: crear_token("encargado", "Encargado Demo", Rol.ENCARGADO, minutos=-1),
}


def _estado_de_la_base(session) -> tuple:
    session.expire_all()
    rep = repuesto(session)
    return (
        rep.stock_fisico,
        rep.lote,
        rep.ubicacion_codigo,
        [(reserva.id, reserva.estado) for reserva in session.exec(select(Reserva).order_by(Reserva.id)).all()],
        len(session.exec(select(LineaUso)).all()),
        len(session.exec(select(MovimientoStock)).all()),
        len(session.exec(select(Recepcion)).all()),
        len(session.exec(select(Incidencia)).all()),
    )


@pytest.mark.parametrize("fabricar_token", TOKENS_INVALIDOS.values(), ids=TOKENS_INVALIDOS.keys())
def test_un_token_invalido_no_modifica_datos(client, session, fabricar_token):
    reserva = client.post(
        "/reservas",
        headers=auth(Rol.MANTENIMIENTO),
        json={"repuesto_codigo": "REP-6204", "cantidad": 2, "motivo": "Preventivo de prueba"},
    ).json()["reserva"]
    antes = _estado_de_la_base(session)
    falso = {"Authorization": f"Bearer {fabricar_token()}"}

    escrituras = [
        client.post("/repuestos/REP-6204/usos", headers=falso, json={"destino_id": "INC-0001", "cantidad": 1}),
        client.post(
            "/repuestos/REP-6204/recepciones",
            headers=falso,
            data={"lote": "L-FALSO", "cantidad": "50", "ubicacion": "A-03-12"},
        ),
        client.post(f"/reservas/{reserva['id']}/liberacion", headers=falso),
        client.post(f"/reservas/{reserva['id']}/ejecucion", headers=falso),
        client.post("/incidencias", headers=falso, data={"codigo_maquina": "MAQ-0003", "descripcion": "Intruso"}),
    ]

    assert [respuesta.status_code for respuesta in escrituras] == [401] * len(escrituras)
    assert _estado_de_la_base(session) == antes
    estados = client.get("/reservas", headers=auth(Rol.MANTENIMIENTO)).json()
    assert {item["id"]: item["estado"] for item in estados}[reserva["id"]] == EstadoReserva.ACTIVA


def test_la_api_firma_con_la_clave_externa_del_entorno(client):
    assert config.JWT_SECRET == os.environ["JWT_SECRET"].strip()

    token = client.post("/auth/login", json={"usuario": "mantenimiento", "password": "planta2026"}).json()["access_token"]

    assert jwt.decode(token, os.environ["JWT_SECRET"].strip(), algorithms=["HS256"])["sub"] == "mantenimiento"


def test_rotar_la_clave_invalida_los_tokens_emitidos_con_la_anterior(client, monkeypatch):
    emitido_antes = auth(Rol.MANTENIMIENTO)
    assert client.get("/auth/me", headers=emitido_antes).status_code == 200

    monkeypatch.setattr(config, "JWT_SECRET", secrets.token_urlsafe(48))

    assert client.get("/auth/me", headers=emitido_antes).status_code == 401
    assert client.get("/auth/me", headers=auth(Rol.MANTENIMIENTO)).status_code == 200


def test_compose_exige_la_clave_sin_valor_por_defecto():
    compose = yaml.safe_load((RAIZ / "docker-compose.yml").read_text(encoding="utf-8"))

    assert compose["services"]["api"]["environment"]["JWT_SECRET"].startswith("${JWT_SECRET:?")


def test_el_ci_no_tiene_una_clave_fija():
    workflow = yaml.safe_load((RAIZ / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))

    for trabajo in workflow["jobs"].values():
        assert "JWT_SECRET" not in trabajo.get("env", {})


@pytest.mark.parametrize(
    "archivo",
    ["docker-compose.yml", ".env.example", ".github/workflows/ci.yml", "README.md", "api/app/auth.py"],
)
def test_ninguna_clave_publicada_queda_en_uso_en_la_configuracion(archivo):
    texto = (RAIZ / archivo).read_text(encoding="utf-8")

    assert [clave for clave in CLAVES_COMPROMETIDAS if clave in texto] == []
