# Sistema de Gestión de Stock y Mantenimiento de Planta

[![CI](https://github.com/croshkz/TCI_S32_2026/actions/workflows/ci.yml/badge.svg)](https://github.com/croshkz/TCI_S32_2026/actions/workflows/ci.yml)

Trabajo de Campo Integrador · Desarrollo de Software 2026 · Comisión S32 · UTN FR La Plata · Grupo 3

Sistema para que el personal de una planta reporte fallas en las máquinas, registre qué repuestos usa en cada reparación y mantenga el stock al día. El caso de uso principal es **CU-01: Registrar uso de repuesto** ([especificación](docs/spec/EntregaM1.md)).

## Integrantes

| Legajo | Nombre y apellido | Email |
| --- | --- | --- |
| 33112 | HRYNKIEWICZ, CRISTIAN | croshkz@gmail.com |
| 33629 | Tiziano Hurst | tizihurst@gmail.com |
| 33292 | HERNANDEZ ULANIO, NAHUEL | nahuelulanio1@gmail.com |

## Arquitectura

```
navegador ──► web (Nginx :8080) ──/api/*──► api (FastAPI :8000) ──► db (PostgreSQL :5432)
                                  /health, /docs, /openapi.json──►

mock (Prism :4010): sirve respuestas de ejemplo de openapi.yaml, solo para desarrollo del front
```

| Servicio | Tecnología | Qué hace |
| --- | --- | --- |
| `web` | React + Vite, servido por Nginx | Front. Nginx sirve los estáticos y reenvía `/api/*`, `/health`, `/docs` y `/openapi.json` a la API. |
| `api` | FastAPI + SQLModel + Alembic | Reglas de negocio, autenticación JWT y persistencia. Capas: routers → services → repositories. |
| `db` | PostgreSQL 16 | Base de datos. Los datos persisten en el volumen `datos-postgres`. |
| `mock` | Prism | Mock del contrato. El producto desplegado **no** lo usa. |

El contrato de la API es [`openapi.yaml`](openapi.yaml) y es la fuente de verdad: el backend se valida contra él y el cliente del front se genera a partir de él (ver [Contrato y cliente generado](#contrato-y-cliente-generado)).

## Levantar el sistema

Requisito: [Docker Desktop](https://www.docker.com/products/docker-desktop/) (o Docker Engine con el plugin Compose).

```bash
git clone https://github.com/croshkz/TCI_S32_2026.git
cd TCI_S32_2026
docker compose up --build
```

Cuando los servicios estén listos:

| Qué | URL |
| --- | --- |
| Aplicación web | http://localhost:8080 |
| Documentación interactiva de la API (Swagger) | http://localhost:8080/docs |
| Especificación OpenAPI que sirve la API | http://localhost:8080/openapi.json |
| Estado del backend | http://localhost:8080/health |

Swagger también responde directo en http://localhost:8000/docs. El selector **Servers** decide a dónde van los requests de *Try it out*: `/api` pasa por Nginx (es la opción predeterminada) y `/` va directo a la API. Si abrís Swagger en el puerto 8000, elegí `/`.

Al arrancar, el contenedor `api` aplica las migraciones (`alembic upgrade head`) y carga los datos de ejemplo (`python -m app.seed`). El seed solo carga datos si las tablas están vacías, así que reiniciar los contenedores no duplica nada.

Comandos útiles:

```bash
docker compose logs -f api   # ver los avisos de RN-09 (incidencias, cambios de parte, compras, resoluciones, umbral, reservas)
docker compose down          # apagar, conservando los datos
docker compose down -v       # apagar y BORRAR la base, para volver al estado inicial del seed
```

La clave con la que se firman los tokens se toma de la variable `JWT_SECRET` y es **obligatoria**: si falta, es más corta que 32 caracteres o es una de las claves que alguna vez estuvieron publicadas en el repositorio, la API no arranca. Antes del primer `docker compose up` hay que crear el archivo `.env` (no se versiona):

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"   # pegar el resultado en JWT_SECRET
```

Las claves por defecto anteriores (la de Compose, la de `config.py`, la del CI y el ejemplo de este README) quedaron revocadas: la API se niega a arrancar con ellas y los tokens firmados con ellas dan `401`. Cada entorno que las usaba tiene que generar una clave nueva. El CI genera una clave aleatoria en cada corrida.

## Cuentas de demo

Todas usan la contraseña **`planta2026`**.

| Usuario | Rol | Puede |
| --- | --- | --- |
| `operario` | Operario | Reportar incidencias. |
| `mantenimiento` | Mantenimiento | Lo anterior, más pasar incidencias a reparación, registrar uso de repuestos, solicitar compras, cargar stock, reservar y ejecutar reservas. |
| `encargado` | Encargado | Todo lo de Mantenimiento, más **liberar reservas** (RN-05) y **dar de alta máquinas** con su lista de repuestos (RN-07). |
| `gerencia` | Consulta | Solo consultar. |

El rol viaja firmado dentro del token JWT y la API lo verifica en cada request. Una operación sin token devuelve `401`; una operación que el rol no tiene permitida devuelve `403`.

## Datos iniciales

| Dato | Valor |
| --- | --- |
| Repuesto `REP-6204` | Rodamiento 6204 · stock 12 · mínimo 5 · ubicación A-03-12 |
| Repuesto `REP-0100` | Correa dentada HTD 8M · stock 3 · mínimo 2 · ubicación B-01-04 |
| Incidencia `INC-0001` | Caldera 2 · en reparación |
| Incidencia `INC-0002` | Fraccionador 1 · en reparación |
| Máquinas | `MAQ-0001` Caldera 2 · `MAQ-0002` Fraccionador 1 · `MAQ-0003` Banda 3 (sin lista de repuestos cargada) |
| Ubicaciones | `A-03-12` · `A-03-13` · `B-01-04` |

## Flujo demo de punta a punta

El recorrido completo paso a paso (incluyendo las pantallas de **Reservas** y **Panel** de CR-05) está en el [Manual de usuario](docs/manual_usuario.md#5-recorrido-por-los-casos-de-uso). A continuación se resume una demo rápida sobre la base recién creada (si ya la usaste, corré `docker compose down -v` y después `docker compose up --build`).

### Parte 1: en la aplicación web (http://localhost:8080)

1. **Reportar una falla.** Ingresá como `operario`. En **Incidencia**, escribí el código de máquina `MAQ-0003` (Banda 3) y la descripción "Banda desalineada", y enviá. Se crea `INC-0003` en estado `REPORTADA`.
2. **Registrar uso de un repuesto (CU-01, RN-01).** Salí e ingresá como `mantenimiento`. En **Registrar uso** ya viene cargado `REP-6204` (Rodamiento 6204) con stock disponible 12. Para probar el lector, tocá **Escanear** y apuntá la cámara a la etiqueta de `REP-0100` en [docs/etiquetas.md](docs/etiquetas.md): el campo pasa a `REP-0100` y aparece la Correa dentada HTD 8M. Volvé a escanear `REP-6204` (o escribilo y tocá **Buscar**) antes de seguir. Elegí el destino `INC-0001 · Caldera 2`, cantidad 3, y tocá **Registrar uso**. Aparece "Uso registrado. Stock resultante: 9", sin alerta.
3. **Alerta de stock mínimo (RN-02).** Registrá otro uso, cantidad 4. El stock queda en 5, igual al mínimo, y aparece el aviso "El stock llegó al mínimo. El repuesto pasa a la lista de compras.". La alerta también queda en `docker compose logs api`.
4. **Stock insuficiente.** Intentá usar 20 unidades. Aparece "La cantidad supera el stock disponible (5)." y el stock no cambia.
5. **Cargar stock recibido.** En **Cargar stock**, con `REP-6204` cargado, completá lote `L-2026-045`, cantidad 10, ubicación `A-03-12` y tocá **Cargar stock**. Aparece "Stock cargado. Stock resultante: 15".
6. **Pasar la incidencia nueva a reparación.** En **Seguimiento**, elegí `INC-0003 · Banda 3 · Reportada` y tocá **Iniciar reparación**. A partir de ahí `INC-0003` aparece como destino válido en **Registrar uso**.
7. **Resolver con informe (CU-02).** En **Seguimiento**, con `INC-0003` elegida, escribí el informe "Se realineó la banda y se ajustaron los rodillos." y tocá **Resolver incidencia**. Aparece "Incidencia INC-0003 resuelta por Mantenimiento Demo. Ya no admite usos de repuestos.", el aviso de cierre queda en `docker compose logs api` e `INC-0003` deja de figurar como destino en **Registrar uso**. El botón no se habilita con un informe de menos de 10 caracteres.
8. **Solicitar compra y vincularla en la recepción (CR-01).** En **Compras**, con `REP-6204` cargado, ingresá cantidad 5, motivo "Reposición preventivo" y tocá **Solicitar compra**. Se crea `CMP-0001` en estado `Pendiente`. Luego en **Cargar stock**, seleccioná `CMP-0001 · 5 u.` en *Compra pendiente asociada*, completá lote `L-2026-046` y ubicación `A-03-12`, y tocá **Cargar stock**. Al volver a **Compras**, `CMP-0001` figura como `Recibida` y el movimiento queda registrado con referencia `REC-0002 (CMP-0001)`.
9. **Alta de máquina con su lista de repuestos (RN-07).** Salí e ingresá como `encargado`. En **Máquinas**, completá código `MAQ-0004`, nombre "Envasadora 1" y tipo "envasadora". Agregá a la lista `REP-6204` con cantidad 4 y `REP-0100` con cantidad 5 (cada uno con **Agregar a la lista**) y tocá **Registrar máquina**. Aparece "Máquina MAQ-0004 (Envasadora 1) registrada con 2 repuestos a mantener en stock." y "Sin stock suficiente para: REP-0100 (faltan 2).", y la máquina se suma a **Máquinas registradas**. Desde ese momento se pueden reportar incidencias sobre `MAQ-0004`. Con cualquier otro rol, la pantalla solo muestra las máquinas.

### Lector QR

Los campos de código de repuesto (**Registrar uso**, **Cargar stock**, **Compras**, **Reservas**) y de máquina (**Incidencia**) tienen el botón **Escanear**, que abre la cámara y lee QR o códigos de barras. Las etiquetas del seed están en [docs/etiquetas.md](docs/etiquetas.md).

- En la computadora funciona con la webcam en http://localhost:8080.
- En el celular, el navegador solo habilita la cámara por HTTPS o en `localhost`. Con Chrome para Android se puede usar la [redirección de puertos por USB](https://developer.chrome.com/docs/devtools/remote-debugging/local-server) (`localhost:8080` → `localhost:8080`) y abrir http://localhost:8080 en el celular. Abriendo `http://<ip-de-la-pc>:8080` la cámara no se habilita: la app lo avisa y el código se escribe a mano.

Más detalle en [ADR-0008](docs/adr/0008-lectura-de-codigos-en-el-navegador.md).

### Parte 2: reservas y consultas por API en Swagger (http://localhost:8080/docs)

Las reservas también pueden operarse desde la pantalla **Reservas** de la web (ver [Manual de usuario](docs/manual_usuario.md#56-reservar-para-un-preventivo-y-ejecutar-la-reserva-cu-04)); a continuación se muestra cómo probarlas directo contra la API junto con las consultas que no tienen pantalla en el front:

1. Ejecutá `POST /auth/login` con `{"usuario": "mantenimiento", "password": "planta2026"}`, copiá el `access_token`, tocá **Authorize** y pegalo.
2. **Reservar (RN-05).** `POST /reservas` con `{"repuesto_codigo": "REP-6204", "cantidad": 10, "motivo": "Preventivo caldera"}`. Responde físico 15, reservado 10, disponible 5, y genera la alerta de umbral.
3. **Lo reservado no se usa en otra incidencia.** `POST /repuestos/REP-6204/usos` con `{"destino_id": "INC-0002", "cantidad": 6}`. Responde `409 STOCK_RESERVADO`.
4. **Solo el Encargado libera.** `POST /reservas/RES-0001/liberacion` con el token de `mantenimiento` responde `403`. Repetí el login con `encargado`, volvé a autorizar y ejecutá la liberación: responde `200`, la reserva queda `LIBERADA` y el aviso aparece en `docker compose logs api`.
5. **Trazabilidad (RN-06).** `GET /repuestos/REP-6204/movimientos` devuelve la historia del repuesto en orden: los consumos en `INC-0001`, la recepción `REC-0001`, la reserva `RES-0001` y su liberación. Cualquier rol puede consultarla.
6. **Informe de resolución persistido.** `GET /incidencias/INC-0003` devuelve el informe, quién y cuándo la resolvió, y los repuestos usados. Cualquier rol puede consultarlo.
7. **Una incidencia resuelta no admite usos.** Con `mantenimiento`, `POST /repuestos/REP-6204/usos` con `{"destino_id": "INC-0003", "cantidad": 1}` responde `409 DESTINO_INVALIDO` y el stock no cambia. Volver a resolverla responde `409 TRANSICION_INVALIDA`.

## Tests

La suite corre en GitHub Actions en cada push a `main` y en cada Pull Request ([ver ejecuciones](https://github.com/croshkz/TCI_S32_2026/actions/workflows/ci.yml)). El CI tiene dos jobs:

- **API:** levanta PostgreSQL, aplica las migraciones sobre una base vacía y corre `pytest`.
- **Contrato y web:** valida `openapi.yaml`, verifica que el cliente generado esté sincronizado con el contrato, corre los tests del front y lo compila.

### Backend (pytest)

Para correrla en tu máquina necesitás Docker y [uv](https://docs.astral.sh/uv/):

```bash
docker compose up -d --wait db
cd api
uv run pytest -q
```

O desde la raíz, con pnpm: `pnpm test`.

Los tests usan una base aparte (`planta_test`), que se crea sola y se vacía antes de cada test, así que no tocan los datos de la demo.

| Archivo | Qué cubre |
| --- | --- |
| [`test_rn01_descuento_por_uso.py`](api/tests/test_rn01_descuento_por_uso.py) | RN-01: el uso descuenta del stock físico y el stock nunca queda negativo. |
| [`test_rn02_umbral.py`](api/tests/test_rn02_umbral.py) | RN-02: alerta cuando el disponible queda en el mínimo o por debajo. |
| [`test_rn05_reservas.py`](api/tests/test_rn05_reservas.py) | RN-05: lo reservado no se usa en otra incidencia; solo el Encargado libera, con aviso inmediato. |
| [`test_rn06_trazabilidad.py`](api/tests/test_rn06_trazabilidad.py) | RN-06: historial de movimientos del repuesto (recepción → uso → reservas), en orden y sin movimientos de usos rechazados. |
| [`test_auth_jwt.py`](api/tests/test_auth_jwt.py) | Login, expiración y firma del token, que el rol no se pueda alterar editando el token, contraseñas hasheadas y seed idempotente. |
| [`test_auth_y_endpoints.py`](api/tests/test_auth_y_endpoints.py) | 401 y 403 por rol, alta de incidencias con fotos, paso a reparación, turno y carga de stock (RN-08). |
| [`test_incidencias.py`](api/tests/test_incidencias.py) | Flujo de incidencias: reporte con foto, máquina inexistente, permisos, paso a reparación y transición inválida. |
| [`test_rn07_alta_maquina.py`](api/tests/test_rn07_alta_maquina.py) | RN-07: alta de máquina con su lista de repuestos (solo Encargado), código o repuesto duplicado, repuesto inexistente sin dejar la máquina a medias, y faltante calculado sobre el disponible. |
| [`test_rn08_recepcion.py`](api/tests/test_rn08_recepcion.py) | RN-08: alta de recepción de stock, actualización de lote y ubicación, remito, movimiento `ENTRADA` inmutable y restricción por rol. |
| [`test_contrato.py`](api/tests/test_contrato.py) | El backend implementa exactamente las operaciones de `openapi.yaml`, ni más ni menos. |
| [`test_compras.py`](api/tests/test_compras.py) | CR-01: tests unitarios de solicitudes de compra (`PENDIENTE`/`RECIBIDA`), validaciones y vínculo con recepciones de stock. |
| [`test_rn09_notificaciones.py`](api/tests/test_rn09_notificaciones.py) | RN-09 / CR-04: incidencia reportada, cambio de parte, pedido de compra y resolución avisan con referencias y destinatarios por rol; una operación rechazada no avisa. |
| [`test_rn10_concurrencia.py`](api/tests/test_rn10_concurrencia.py) | CR-06: tests de integración en PostgreSQL para competencia por última unidad, rollback ante fallo intermedio en RN-10 y ejecución concurrente/repetida. |

### Front (Vitest + Testing Library)

No necesitan Docker ni la API: corren en Node con jsdom y la API se simula en cada test.

```bash
pnpm test:web          # una vez
pnpm --dir web test:watch   # se vuelven a correr al guardar
```

| Archivo | Qué cubre |
| --- | --- |
| [`Login.test.tsx`](web/src/pages/Login.test.tsx) | Ingreso con la sesión guardada; credenciales inválidas muestran el error de la API y limpian la contraseña. |
| [`RegistrarUso.test.tsx`](web/src/pages/RegistrarUso.test.tsx) | Envío de destino y cantidad; aviso de stock mínimo cuando la API informa la alerta (RN-02) y sin aviso cuando no; mensaje de rechazo por stock insuficiente (RN-01); escanear el envase carga el código y muestra el repuesto leído. |
| [`CampoCodigo.test.tsx`](web/src/escaner/CampoCodigo.test.tsx) | Lector QR: el código leído se carga en el campo y la cámara se cierra; cerrar la cámara detiene la lectura; sin cámara, sin permiso o sin HTTPS se avisa y se sigue a mano; **Buscar** con el código escrito. La cámara se simula. |
| [`CargarStock.test.tsx`](web/src/pages/CargarStock.test.tsx) | No se envía sin lote; se envían lote, cantidad y ubicación, y el formulario se limpia después (RN-08, regresión del #25). |
| [`Reservas.test.tsx`](web/src/pages/Reservas.test.tsx) | CR-05: lista de reservas activas; Mantenimiento ejecuta y ve el stock resultante (RN-10); solo el Encargado ve **Liberar**; Gerencia no tiene acciones; rechazo de la API visible. |
| [`Maquinas.test.tsx`](web/src/pages/Maquinas.test.tsx) | RN-07: lista de máquinas con disponible y faltante por repuesto; el Encargado arma la lista y registra la máquina; no se agregan repuestos inexistentes ni repetidos; rechazo de la API visible; los demás roles no tienen acciones. |
| [`Panel.test.tsx`](web/src/pages/Panel.test.tsx) | CR-05: el panel de Gerencia cuenta incidencias por estado, compras pendientes y reservas activas, lista solo las abiertas y no ofrece acciones de escritura. |
| [`client.test.ts`](web/src/api/client.test.ts) | El token viaja en cada request; un 401 cierra la sesión y avisa a la app; un 401 en el login no se toma como sesión vencida. |

La API simulada vive en [`web/src/test/api.ts`](web/src/test/api.ts): cada test declara qué responde cada ruta (`'POST /api/auth/login': {...}`) y después puede revisar qué requests se mandaron.

## Contrato y cliente generado

- La fuente de verdad es [`openapi.yaml`](openapi.yaml), en la raíz del repo. [`M2/openapi.yaml`](M2/openapi.yaml) es la versión entregada en el hito M2 y no se modifica.
- El cliente del front ([`web/src/api/schema.d.ts`](web/src/api/schema.d.ts)) se genera con `openapi-typescript` y se usa con `openapi-fetch`, así que el front no compila si llama a una ruta o un campo que el contrato no tiene.
- Si cambiás el contrato:

  ```bash
  pnpm lint:contrato   # valida openapi.yaml
  pnpm gen:api         # regenera web/src/api/schema.d.ts
  ```

  Commiteá `schema.d.ts` junto con el cambio del contrato. Si te olvidás de regenerarlo, el CI falla (`pnpm check:cliente`).

## Desarrollo sin Docker para la API y el front

Requisitos: Node 22+, pnpm y uv. La base igual corre en Docker.

```bash
pnpm install:all   # dependencias de la raíz, del front y de la API
pnpm dev           # base + mock :4010 + API :8000 con recarga + front :5173
```

En modo desarrollo, Vite reenvía `/api` a la API real en `localhost:8000`.

## Limitaciones conocidas

- **Notificaciones:** los avisos de RN-09 (incidencia reportada, cambio de parte, pedido de compra, resolución, alerta de umbral y reserva liberada) se escriben en el log de la API con su evento y sus destinatarios por rol; todavía no se envían por correo. El envío está detrás de una interfaz (`Notificador`), así que un adaptador de correo se puede agregar sin tocar las reglas de negocio.
- **Cuentas:** son las cuatro cuentas de demo del seed. No hay alta de usuarios ni cambio de contraseña desde la aplicación.
- **Sesión:** el token dura 8 horas (un turno, configurable con `JWT_MINUTOS`) y no se renueva solo. Cuando vence, el front pide volver a ingresar. El token se guarda en `sessionStorage` y se borra al cerrar la pestaña.
- **Front:** las pantallas cubren incidencias, seguimiento y resolución, uso de repuestos, solicitudes de compra, carga de stock, reservas (crear, ejecutar y liberar), alta de máquinas con su lista de repuestos (RN-07) y un panel de consulta para Gerencia. El reconocimiento por foto queda fuera de alcance, pendiente de aprobación de la cátedra (ver [docs/alcance_cr05.md](docs/alcance_cr05.md)).
- **Lector QR:** la cámara solo se abre en `localhost` o por HTTPS, y el despliegue sirve HTTP. Desde un celular en la red local el código se escribe a mano hasta que se configure HTTPS en Nginx (ver [Lector QR](#lector-qr)).

## Estructura del repositorio

| Ruta | Contenido |
| --- | --- |
| [`api/`](api/) | Backend: `app/` (routers, services, repositories, modelos), `alembic/` (migraciones), `tests/` |
| [`web/`](web/) | Front: `src/pages/` (pantallas), `src/api/` (cliente generado y hooks), `src/escaner/` (lector QR), `nginx.conf` |
| [`openapi.yaml`](openapi.yaml) | Contrato de la API |
| [`docs/`](docs/) | Especificación, diagramas, maquetas, [ADRs](docs/adr/README.md) y [responsables por caso de uso](docs/responsables.md) |
| [`.github/workflows/ci.yml`](.github/workflows/ci.yml) | Integración continua |

## Cómo colaborar

Trabajamos con feature branches y Pull Requests a `main`, con al menos una aprobación de otro integrante. Cada caso de uso tiene un responsable ([docs/responsables.md](docs/responsables.md)) y las decisiones de arquitectura se registran como ADR en [docs/adr/](docs/adr/README.md). El detalle está en [CONTRIBUTING.md](CONTRIBUTING.md) y los acuerdos del equipo en [TEAM_CHARTER.md](TEAM_CHARTER.md).

Este repo es un fork del repositorio de la cátedra. Para traer sus novedades: `git pull upstream main`.
