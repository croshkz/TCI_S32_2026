# ADR-0003: Autenticación con JWT y rol firmado en el token

- **Estado:** Aceptado
- **Fecha:** 2026-11-17
- **Responsable:** Tiziano Hurst

## Contexto

Las reglas de negocio dependen del rol: solo Mantenimiento y Encargado registran usos y cargan stock, y solo el Encargado libera reservas (RN-05). La primera versión usaba un *stub* que tomaba el rol de un header, así que cualquiera podía hacerse pasar por Encargado. El front es una SPA y la API no guarda sesiones.

## Decisión

- `POST /auth/login` valida usuario y contraseña y devuelve un JWT firmado con **HS256** y la clave `JWT_SECRET`.
- El token lleva el usuario, el nombre y el **rol** como claims, y vence a las **8 horas** (un turno, configurable con `JWT_MINUTOS`).
- En cada request se verifica la firma y la expiración y se reconstruye el usuario desde los claims. Los permisos se declaran por endpoint con `requiere_rol(...)`.
- Sin token o con un token inválido la API responde `401`. Con un rol no permitido responde `403`.
- Las contraseñas se guardan con PBKDF2-SHA256 (600.000 iteraciones y sal aleatoria), usando la biblioteca estándar de Python.
- El front guarda el token en `sessionStorage`, que se borra al cerrar la pestaña.

## Alternativas consideradas

- **Sesiones en el servidor con cookie:** obliga a guardar estado y a protegerse de CSRF.
- **Leer el rol de la base en cada request:** más consultas, sin necesidad mientras los roles no cambien durante un turno.

## Consecuencias

- La API no guarda estado de sesión.
- Modificar el rol dentro del token invalida la firma (`test_auth_jwt.py`).
- Si a un usuario se le cambia el rol, el cambio rige recién cuando vence su token. No hay revocación antes de la expiración.
- `JWT_SECRET` es obligatorio en todos los entornos, también en desarrollo: la API no arranca si falta, si tiene menos de 32 caracteres o si es una clave que estuvo publicada en el repositorio (`CLAVES_COMPROMETIDAS` en `app/config.py`). Se define en `.env`, que no se versiona (CR-03, `test_jwt_secreto.py`).

## Registro de rotación (CR-03)

Ningún valor de clave se registra en el repositorio. Fecha de rotación: 2026-12-01.

| Entorno | Clave anterior | Estado |
| --- | --- | --- |
| Fallback de `app/config.py` | Publicada en el repositorio | Eliminada y revocada |
| Valor por defecto de `docker-compose.yml` | Publicada en el repositorio | Eliminada y revocada; Compose exige `JWT_SECRET` desde `.env` |
| CI (`.github/workflows/ci.yml`) | Publicada en el repositorio | Eliminada y revocada; cada corrida genera una clave aleatoria enmascarada |
| Ejemplo del README | Publicada en el repositorio | Eliminado y revocado |
| Entornos locales del equipo | Usaban el valor por defecto de Compose | Cada integrante genera su propia clave en `.env` |

Las cuatro claves anteriores figuran en `CLAVES_COMPROMETIDAS`: la API no arranca con ninguna de ellas y los tokens firmados con ellas dan `401`. Cambiar `JWT_SECRET` invalida todos los tokens emitidos con la clave anterior.

Evidencia en `api/tests/test_jwt_secreto.py`: arranque fallido sin clave o con una clave revocada, rechazo de tokens firmados con las claves anteriores, escrituras con token inválido que responden `401` sin modificar la base, invalidación de tokens al rotar y ausencia de claves fijas en Compose y el CI.
