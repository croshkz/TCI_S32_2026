import os
from pathlib import Path

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://planta:planta@localhost:5432/planta")
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "./uploads"))

JWT_ALGORITMO = "HS256"
JWT_MINUTOS = int(os.getenv("JWT_MINUTOS", "480"))  # un turno de 8 horas
JWT_SECRET_LARGO_MINIMO = 32

# Claves que estuvieron publicadas en el repositorio (valores por defecto, CI y README).
# Cualquier token firmado con ellas pudo ser falsificado, así que no se aceptan nunca.
CLAVES_COMPROMETIDAS = frozenset(
    {
        "solo-desarrollo-cambiar-en-produccion",
        "desarrollo-tci-s32-cambiar-en-produccion",
        "ci-clave-de-pruebas-no-usar-en-produccion",
        "una-clave-larga-y-secreta-de-al-menos-32-caracteres",
    }
)


class ConfiguracionInvalida(RuntimeError):
    pass


def validar_jwt_secret(valor: str | None) -> str:
    """Devuelve el secreto si es seguro; si no, corta el arranque sin mostrar su valor."""
    secreto = (valor or "").strip()
    if not secreto:
        raise ConfiguracionInvalida(
            "JWT_SECRET no está definido. Generá uno con "
            "`python -c \"import secrets; print(secrets.token_urlsafe(48))\"` y definilo en .env."
        )
    if secreto in CLAVES_COMPROMETIDAS:
        raise ConfiguracionInvalida(
            "JWT_SECRET usa una clave publicada en el repositorio y está revocada. Generá una nueva."
        )
    if len(secreto) < JWT_SECRET_LARGO_MINIMO:
        raise ConfiguracionInvalida(
            f"JWT_SECRET es demasiado corto: debe tener al menos {JWT_SECRET_LARGO_MINIMO} caracteres."
        )
    if len(set(secreto)) < 8:
        raise ConfiguracionInvalida("JWT_SECRET es demasiado predecible: usá una clave aleatoria.")
    return secreto


JWT_SECRET = validar_jwt_secret(os.getenv("JWT_SECRET"))
