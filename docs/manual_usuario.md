# Manual de usuario

**Sistema de Gestión de Stock y Mantenimiento de Planta**

Trabajo de Campo Integrador · Desarrollo de Software 2026 · Comisión S32 · UTN FR La Plata · Grupo 3
Hernández Ulanio, Nahuel · Hrynkiewicz, Cristian · Hurst, Tiziano

## Contenido

1. [Propósito y alcance](#1-propósito-y-alcance)
2. [Roles y permisos](#2-roles-y-permisos)
3. [Puesta en marcha](#3-puesta-en-marcha)
4. [Credenciales y datos de demo](#4-credenciales-y-datos-de-demo)
5. [Recorrido por los casos de uso](#5-recorrido-por-los-casos-de-uso)
6. [Reglas de negocio y casos borde](#6-reglas-de-negocio-y-casos-borde)
7. [Problemas frecuentes](#7-problemas-frecuentes)
8. [Limitaciones](#8-limitaciones)
9. [Changelog](#9-changelog)

## 1. Propósito y alcance

El sistema acompaña una falla de planta desde que se reporta hasta que se resuelve, y mantiene al día el stock de repuestos que se usa para repararla. Permite saber qué máquinas están en reparación, cuántas unidades quedan de un repuesto y en qué se usó cada una.

| Caso de uso | Qué permite | Pantalla |
| --- | --- | --- |
| **CU-01** Registrar uso de repuesto (principal) | Descontar del stock lo que se usó en una reparación. | Registrar uso |
| **CU-02** Reportar, reparar y resolver incidencias | Llevar una falla de `REPORTADA` a `EN_REPARACION` y a `RESUELTA`, con informe. | Incidencia, Seguimiento |
| **CU-03** Solicitar compras y cargar stock recibido | Pedir repuestos y registrar su ingreso al depósito. | Compras, Cargar stock |
| **CU-04** Reservar, ejecutar y liberar reservas | Apartar repuestos para un mantenimiento preventivo. | Reservas |
| **CU-05** Iniciar sesión | Ingresar con usuario y contraseña; cada rol tiene sus permisos. | Ingresar |
| **CU-06** Consultar la trazabilidad de un repuesto | Ver todos sus movimientos, en orden. | Sin pantalla: se consulta en Swagger |
| **CU-07** Dar de alta una máquina | Registrar una máquina nueva con la lista de repuestos a mantener en stock para ella. | Máquinas |

Los códigos de repuesto y de máquina se pueden escribir a mano o leer con la cámara, escaneando un QR o un código de barras. Gerencia tiene además un **Panel** de solo lectura. Lo que el sistema no hace está en [Limitaciones](#8-limitaciones).

### Términos que usa el sistema

| Término | Significado |
| --- | --- |
| Stock físico | Unidades que hay en el depósito. |
| Stock reservado | Unidades físicas apartadas por reservas activas. |
| Stock disponible | Físico menos reservado. Es lo que se puede usar en una incidencia. |
| Stock mínimo | Umbral de cada repuesto. Si el disponible lo iguala o queda por debajo, hay alerta. |

Los códigos identifican cada elemento: `MAQ` máquina, `REP` repuesto, `INC` incidencia, `CMP` compra, `REC` recepción y `RES` reserva.

## 2. Roles y permisos

| Acción | Operario | Mantenimiento | Encargado | Gerencia |
| --- | :-: | :-: | :-: | :-: |
| Consultar incidencias, stock, compras, reservas, máquinas, panel y trazabilidad | Sí | Sí | Sí | Sí |
| Reportar una incidencia | Sí | Sí | Sí | No |
| Iniciar la reparación y resolver una incidencia | No | Sí | Sí | No |
| Registrar uso de un repuesto | No | Sí | Sí | No |
| Solicitar una compra y cargar stock | No | Sí | Sí | No |
| Crear y ejecutar reservas | No | Sí | Sí | No |
| **Liberar** una reserva | No | No | **Sí** | No |
| **Dar de alta** una máquina | No | No | **Sí** | No |

El menú muestra las mismas pantallas a todos los roles. En **Seguimiento**, **Compras**, **Reservas** y **Máquinas** las acciones no permitidas no aparecen. En **Incidencia** y **Cargar stock** el formulario sí se ve, pero al enviarlo la API lo rechaza con "Tu rol no tiene permiso para esta operación.". En **Registrar uso**, Operario y Gerencia no tienen destinos para elegir, así que no pueden enviar el formulario.

Los permisos se verifican siempre en la API: sin sesión responde `401` y con un rol no autorizado, `403`.

## 3. Puesta en marcha

**Requisitos:** Git y [Docker Desktop](https://www.docker.com/products/docker-desktop/) (o Docker Engine con Compose), con los puertos 8080, 8000, 5432 y 4010 libres.

**1. Clonar el repositorio**

```bash
git clone https://github.com/croshkz/TCI_S32_2026.git
cd TCI_S32_2026
```

**2. Crear el archivo `.env` (solo la primera vez)**

`JWT_SECRET` es la clave que firma las sesiones. Es obligatoria y no viene en el repositorio: cada instalación genera la suya. Estos comandos crean el `.env` con una clave aleatoria y reemplazan el que hubiera.

En Linux, macOS o Git Bash:

```bash
echo "JWT_SECRET=$(openssl rand -base64 48)" > .env
```

En PowerShell:

```powershell
$b = New-Object byte[] 48
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
"JWT_SECRET=$([Convert]::ToBase64String($b))" | Out-File -Encoding ascii .env
```

**3. Levantar el sistema**

```bash
docker compose up --build
```

Al arrancar se crean las tablas y se cargan los datos de demo. Reiniciar no los duplica.

**4. Comprobar que funciona**

Abrí http://localhost:8080. Tiene que aparecer la pantalla **Ingresar** y, al pie, "Servicio: en línea".

| Qué | Dirección |
| --- | --- |
| Aplicación web | http://localhost:8080 |
| Swagger (documentación interactiva de la API) | http://localhost:8080/docs |
| Estado del servicio | http://localhost:8080/health |

**Otros comandos**

```bash
docker compose logs -f api   # ver los avisos que emite el sistema
docker compose down          # apagar y conservar los datos
docker compose down -v       # apagar y BORRAR todos los datos
```

## 4. Credenciales y datos de demo

Todas las cuentas usan la contraseña **`planta2026`**. Son cuentas de demostración, no aptas para un uso real.

| Usuario | Rol |
| --- | --- |
| `operario` | Operario |
| `mantenimiento` | Mantenimiento |
| `encargado` | Encargado |
| `gerencia` | Gerencia (consulta) |

Datos con los que arranca el sistema:

| Tipo | Datos |
| --- | --- |
| Repuestos | `REP-6204` Rodamiento 6204: stock 12, mínimo 5 · `REP-0100` Correa dentada HTD 8M: stock 3, mínimo 2 |
| Máquinas | `MAQ-0001` Caldera 2 · `MAQ-0002` Fraccionador 1 · `MAQ-0003` Banda 3 (sin lista de repuestos) |
| Incidencias | `INC-0001` Caldera 2 · `INC-0002` Fraccionador 1 (las dos en reparación) |
| Ubicaciones | `A-03-12` · `A-03-13` · `B-01-04` |

Las etiquetas QR de estos repuestos y máquinas, para probar el lector, están en [etiquetas.md](etiquetas.md).

## 5. Recorrido por los casos de uso

El recorrido sigue una falla completa con el repuesto `REP-6204`. Los pasos dependen unos de otros: hacelos en orden y con la base recién creada. Para volver al estado inicial, ejecutá `docker compose down -v` (borra todos los datos) y después `docker compose up --build`.

Para cambiar de usuario, tocá **Salir** e ingresá con la otra cuenta.

### 5.1 Iniciar sesión (CU-05)

| Paso | Resultado esperado |
| --- | --- |
| Ingresá como `operario` con una contraseña incorrecta. | "Usuario o contraseña incorrectos." |
| Ingresá como `operario` con `planta2026`. | El encabezado muestra "Operario Demo · Operario". |

La sesión dura 8 horas y se cierra al cerrar la pestaña.

### 5.2 Reportar una incidencia (CU-02)

**Usuario:** `operario` · **Pantalla:** Incidencia

| Paso | Resultado esperado |
| --- | --- |
| Dejá la máquina o la descripción vacía. | El botón **Enviar** está deshabilitado. |
| Máquina `MAQ-9999`, descripción "Banda desalineada", y tocá **Enviar**. | "No existe una máquina con código MAQ-9999." |
| Cambiá la máquina por `MAQ-0003` y tocá **Enviar**. | "Incidencia INC-0003 registrada. Estado: REPORTADA" |

Las fotos son opcionales. El turno viene elegido según la hora y se puede cambiar. En lugar de escribir el código de la máquina se puede tocar **Escanear** y leer su etiqueta (ver [5.12](#512-leer-códigos-con-la-cámara)).

### 5.3 Iniciar la reparación (CU-02)

**Usuario:** `mantenimiento` · **Pantalla:** Seguimiento

| Paso | Resultado esperado |
| --- | --- |
| Elegí `INC-0003 · Banda 3 · Reportada` y tocá **Iniciar reparación**. | "Incidencia INC-0003 en reparación." Desde ahora se le pueden cargar repuestos. |

### 5.4 Registrar uso de repuesto (CU-01, caso de uso principal)

**Usuario:** `mantenimiento` · **Pantalla:** Registrar uso

La pantalla abre con `REP-6204` cargado. Para usar otro repuesto, escaneá su etiqueta con **Escanear** (ver [5.12](#512-leer-códigos-con-la-cámara)) o escribí su código y tocá **Buscar** antes de registrar: el uso se registra sobre el código escrito, aunque los datos en pantalla sean todavía los del anterior.

| Paso | Resultado esperado | Regla |
| --- | --- | --- |
| Destino `INC-0003 · Banda 3`, cantidad **3**, y tocá **Registrar uso**. | "Uso registrado. Stock resultante: 9" | RN-01 |
| Mismo destino, cantidad **4**. | "Uso registrado. Stock resultante: 5" y el aviso "El stock llegó al mínimo. El repuesto pasa a la lista de compras." | RN-02 |
| Mismo destino, cantidad **20**. | "La cantidad supera el stock disponible (5)." El stock no cambia. | RN-01, caso borde |

El aviso de stock mínimo no crea el pedido de compra: hay que solicitarlo, como se ve en el paso siguiente.

### 5.5 Solicitar una compra y cargar el stock recibido (CU-03)

**Usuario:** `mantenimiento` · **Pantallas:** Compras y Cargar stock

| Paso | Resultado esperado |
| --- | --- |
| En **Compras**, cantidad **10**, motivo "Reposición por stock mínimo", y tocá **Solicitar compra**. | "Solicitud CMP-0001 registrada para Rodamiento 6204 (10 u.)." Figura como Pendiente. |
| En **Cargar stock**, elegí `CMP-0001` en *Compra pendiente asociada*. | La cantidad se completa con 10. Sin lote, el botón **Cargar stock** está deshabilitado. |
| Lote `L-2026-045`, ubicación `A-03-12`, y tocá **Cargar stock**. | "Stock cargado (compra CMP-0001 recibida). Stock resultante: 15" |
| En **Compras**, filtrá por **Recibidas**. | `CMP-0001` figura como Recibida, con quién la recibió y cuándo. |

Asociar una compra es opcional, y también adjuntar el remito (imagen o PDF).

### 5.6 Reservar para un preventivo y ejecutar la reserva (CU-04)

**Usuario:** `mantenimiento` · **Pantallas:** Reservas y Registrar uso

| Paso | Resultado esperado | Regla |
| --- | --- | --- |
| En **Reservas**, cantidad **16**, motivo "Preventivo mensual Caldera 2", y tocá **Reservar**. | "No se pueden reservar 16 unidades: hay 15 disponibles." | RN-05, caso borde |
| Cambiá la cantidad a **10** y tocá **Reservar**. | "Reserva RES-0001 creada." Físico 15 · reservado 10 · disponible 5, con aviso de mínimo. | RN-05, RN-02 |
| En **Registrar uso**, destino `INC-0002 · Fraccionador 1`, cantidad **6**. | "Hay 10 unidades reservadas para mantenimiento preventivo; solo 5 están disponibles." El stock no cambia. | RN-05, caso borde |
| En **Reservas**, tocá **Ejecutar RES-0001**. | "Reserva RES-0001 ejecutada: se descontaron 10 u. del stock físico (RN-10)." Físico 5 · reservado 0 · disponible 5. | RN-10 |

**Ejecutar** significa que el preventivo se hizo y los repuestos se usaron. **Liberar** significa que ya no se van a usar y vuelven a estar disponibles.

### 5.7 Liberar una reserva (CU-04)

| Usuario | Paso en Reservas | Resultado esperado |
| --- | --- | --- |
| `mantenimiento` | Cantidad **2**, motivo "Preventivo Fraccionador 1", y tocá **Reservar**. | "Reserva RES-0002 creada." Físico 5 · reservado 2 · disponible 3. El botón **Liberar** no aparece para este rol. |
| `encargado` | Tocá **Liberar RES-0002**. | "Reserva RES-0002 liberada: 2 u. vuelven a estar disponibles." Físico 5 · reservado 0 · disponible 5. |

### 5.8 Resolver la incidencia con informe (CU-02)

**Usuario:** `mantenimiento` · **Pantalla:** Seguimiento

| Paso | Resultado esperado |
| --- | --- |
| Elegí `INC-0003`. | En *Repuestos usados* figuran los dos usos: 3 y 4 unidades de Rodamiento 6204. |
| Escribí un informe de menos de 10 caracteres. | El botón **Resolver incidencia** está deshabilitado. |
| Informe "Se realineó la banda y se cambiaron los rodamientos.", y tocá **Resolver incidencia**. | "Incidencia INC-0003 resuelta por Mantenimiento Demo. Ya no admite usos de repuestos." |
| Abrí **Registrar uso**. | `INC-0003` ya no figura entre los destinos. |

### 5.9 Consultar el panel

**Usuario:** `gerencia` · **Pantalla:** Panel

Resultado esperado: 0 incidencias reportadas, 2 en reparación, 1 resuelta, 0 compras pendientes y 0 reservas activas. Debajo se listan las incidencias abiertas, `INC-0001` e `INC-0002`. El panel no tiene acciones.

### 5.10 Consultar la trazabilidad de un repuesto (CU-06)

Se hace desde Swagger, http://localhost:8080/docs, con cualquier usuario. Para ejecutar una operación, desplegala, tocá **Try it out**, completá los datos y tocá **Execute**.

1. Ejecutá `POST /auth/login` con `{"usuario": "gerencia", "password": "planta2026"}`.
2. Copiá el valor de `access_token`, sin comillas.
3. Tocá **Authorize**, pegalo y confirmá.
4. Ejecutá `GET /repuestos/{codigo}/movimientos` con el código `REP-6204`.

Resultado esperado después del recorrido:

| Orden | Tipo | Cantidad | Referencia | Usuario |
| --- | --- | --- | --- | --- |
| 1 | consumo | 3 | INC-0003 | Mantenimiento Demo |
| 2 | consumo | 4 | INC-0003 | Mantenimiento Demo |
| 3 | entrada | 10 | REC-0001 (CMP-0001) | Mantenimiento Demo |
| 4 | reserva | 10 | RES-0001 | Mantenimiento Demo |
| 5 | liberacion | 10 | RES-0001 | Mantenimiento Demo |
| 6 | consumo | 10 | RES-0001 | Mantenimiento Demo |
| 7 | reserva | 2 | RES-0002 | Mantenimiento Demo |
| 8 | liberacion | 2 | RES-0002 | Encargado Demo |

Los intentos rechazados no figuran porque no generan movimientos. Con `GET /incidencias/INC-0003` se ve el informe de resolución guardado.

### 5.11 Verificar los datos en la base

Para comprobar que lo hecho en la web quedó guardado en PostgreSQL:

```bash
docker compose exec db psql -U planta -d planta -c "SELECT codigo, stock_fisico FROM repuesto ORDER BY codigo;"
docker compose exec db psql -U planta -d planta -c "SELECT tipo, cantidad, referencia, usuario FROM movimientostock ORDER BY id;"
```

Resultado esperado después del recorrido: `REP-6204` con stock físico 5, `REP-0100` con 3, y los mismos ocho movimientos de la tabla anterior.

### 5.12 Leer códigos con la cámara

**Usuario:** `mantenimiento` · **Pantalla:** Registrar uso (funciona igual en Cargar stock, Compras, Reservas e Incidencia)

Hace falta una cámara y abrir la aplicación en http://localhost:8080 (ver [Problemas frecuentes](#7-problemas-frecuentes) si se usa desde un celular). Las etiquetas están en [etiquetas.md](etiquetas.md): imprimilas o abrilas en otra pantalla. Estos pasos no cambian el stock.

| Paso | Resultado esperado |
| --- | --- |
| Tocá **Escanear**. La primera vez, aceptá el permiso para usar la cámara. | Se abre la vista de la cámara con "Apuntá la cámara al código QR o de barras." El botón pasa a decir **Cerrar**. |
| Apuntá a la etiqueta de `REP-0100`. | La cámara se cierra sola, el campo pasa a `REP-0100` y se muestran los datos de la Correa dentada HTD 8M. |
| Tocá **Escanear** y después **Cerrar** sin apuntar a ningún código. | La cámara se cierra y el campo no cambia. |
| Volvé a escanear `REP-6204`, o escribilo y tocá **Buscar**. | Se muestran otra vez los datos del Rodamiento 6204. |

Si la cámara no se puede usar, aparece un aviso y el código se escribe a mano:

| Situación | Aviso |
| --- | --- |
| El navegador no tiene cámara disponible o la página no se abrió por HTTPS | "La cámara no está disponible: el navegador no la soporta o la página no se abrió por HTTPS. Ingresá el código a mano." |
| No se dio permiso | "No se dio permiso para usar la cámara. Ingresá el código a mano." |
| El dispositivo no tiene cámara | "No se encontró una cámara en este dispositivo. Ingresá el código a mano." |
| Otra aplicación está usando la cámara | "La cámara está siendo usada por otra aplicación. Ingresá el código a mano." |

### 5.13 Dar de alta una máquina con su lista de repuestos (CU-07)

**Usuario:** `encargado` · **Pantalla:** Máquinas

Los demás roles ven la lista de máquinas, pero no el formulario. Las cantidades de esta sección corresponden al stock que queda al terminar el recorrido.

| Paso | Resultado esperado | Regla |
| --- | --- | --- |
| Código `MAQ-0001`, nombre "Envasadora 1", tipo "envasadora". | Sin ningún repuesto en la lista, el botón **Registrar máquina** está deshabilitado. | RN-07 |
| En *Repuesto a mantener en stock* escribí `REP-9999` y tocá **Agregar a la lista**. | "No existe un repuesto con código REP-9999." | Caso borde |
| Cambiá el código del repuesto por `REP-6204`, cantidad **4**, y tocá **Agregar a la lista**. | Aparece "Rodamiento 6204 (REP-6204)" con cantidad 4. |  |
| Volvé a agregar `REP-6204`. | "El repuesto REP-6204 ya está en la lista." | Caso borde |
| Tocá **Registrar máquina**. | "Ya existe una máquina con código MAQ-0001." | Caso borde |
| Cambiá el código de la máquina por `MAQ-0004`, agregá `REP-0100` con cantidad **5** y tocá **Registrar máquina**. | "Máquina MAQ-0004 (Envasadora 1) registrada con 2 repuestos a mantener en stock." y "Sin stock suficiente para: REP-0100 (faltan 2)." | RN-07 |

En *Máquinas registradas* aparece `MAQ-0004` con su lista: para cada repuesto, la cantidad a mantener, el disponible y cuántas unidades faltan. Desde ese momento se pueden reportar incidencias sobre `MAQ-0004`. Para sacar un repuesto de la lista antes de registrar, tocá **Quitar**.

## 6. Reglas de negocio y casos borde

La definición original de cada regla está en la [especificación](spec/EntregaM1.md).

| Regla | Estado | Cómo funciona en el sistema |
| --- | --- | --- |
| **RN-01** Descuento por uso | Implementada | Cada uso descuenta del stock físico, que nunca queda negativo. |
| **RN-02** Umbral | Parcial | Hay alerta si el disponible es menor o igual al mínimo, tras un uso o una reserva. El pedido de compra no se crea solo. |
| **RN-03** Faltante y compra | Implementada | Mantenimiento o el Encargado solicitan la compra desde **Compras**. |
| **RN-04** Urgencia | No implementada | Las compras no tienen grado de urgencia. |
| **RN-05** Reserva | Implementada | Lo reservado no se usa en otra incidencia. Solo el Encargado libera, y se emite un aviso. |
| **RN-06** Trazabilidad | Implementada | Cada entrada, uso, reserva y liberación queda como movimiento. La entrada indica la compra asociada, si la hay. |
| **RN-07** Nueva maquinaria | Implementada | El Encargado registra la máquina junto con su lista de repuestos y la cantidad a mantener de cada uno. La lista muestra cuántas unidades faltan; el faltante no genera compras. |
| **RN-08** Carga de compra | Parcial | La recepción suma stock y registra lote y ubicación. No hay delegación ni supervisión de la tarea. |
| **RN-09** Notificaciones | Parcial | Los avisos se emiten con sus destinatarios por rol, pero se escriben en el log y no se envían por correo. |
| **RN-10** Consumo de reserva | Implementada | Ejecutar descuenta el físico y cierra la reserva en una misma transacción: se hacen las dos cosas o ninguna. |

### Casos borde

| Situación | Qué hace el sistema | Respuesta de la API |
| --- | --- | --- |
| Usar más unidades que el stock físico | Rechaza el uso; el stock no cambia. | `409 STOCK_INSUFICIENTE` |
| Usar unidades reservadas en una incidencia | Rechaza el uso e informa cuántas hay disponibles. | `409 STOCK_RESERVADO` |
| Reservar más que lo disponible | Rechaza la reserva. | `409 STOCK_INSUFICIENTE` |
| Cantidad 0 o negativa | Rechaza la operación. | `422 DATOS_INVALIDOS` |
| Dos personas usan la última unidad a la vez | Registra un solo uso y rechaza el otro. | `409 STOCK_INSUFICIENTE` |
| Ejecutar dos veces la misma reserva | Descuenta una sola vez. | `409 RESERVA_NO_ACTIVA` |
| Liberar una reserva sin ser Encargado | Rechaza la liberación. | `403 PERMISO_DENEGADO` |
| Cargar un repuesto a una incidencia que no está en reparación | Rechaza el uso. | `409 DESTINO_INVALIDO` |
| Resolver una incidencia ya resuelta o sin iniciar | Rechaza el cambio de estado. | `409 TRANSICION_INVALIDA` |
| Resolver con un informe de menos de 10 caracteres | Rechaza la resolución. | `409 INFORME_REQUERIDO` |
| Recibir dos veces la misma compra | Rechaza la segunda recepción; el stock no cambia. | `409 COMPRA_YA_RECIBIDA` |
| Recibir una compra de otro repuesto | Rechaza la recepción. | `409 COMPRA_REPUESTO_DISTINTO` |
| Dar de alta una máquina con un código que ya existe | Rechaza el alta. | `409 MAQUINA_DUPLICADA` |
| Repetir un repuesto en la lista de una máquina | Rechaza el alta. | `409 REPUESTO_DUPLICADO` |
| Dar de alta una máquina sin repuestos | Rechaza el alta. | `422 DATOS_INVALIDOS` |
| Código inexistente | Informa qué código no existe. | `404 NO_ENCONTRADO` |

### Avisos que emite el sistema

Se ven con `docker compose logs -f api`.

| Evento | Destinatarios |
| --- | --- |
| Incidencia reportada | Mantenimiento y Encargado |
| Uso de un repuesto (cambio de parte) | Encargado |
| Compra solicitada | Encargado y Mantenimiento |
| Alerta de stock mínimo | Encargado y Mantenimiento |
| Reserva liberada | Mantenimiento y Encargado |
| Incidencia resuelta | Operario y Encargado |

Ejemplo:

```text
[ALERTA_UMBRAL → ENCARGADO, MANTENIMIENTO] Alerta de umbral: REP-6204 quedó con 5 disponibles (mínimo 5)
```

## 7. Problemas frecuentes

| Problema | Solución |
| --- | --- |
| `docker compose up` falla con "Falta JWT_SECRET" | Falta el `.env` o está vacío. Crealo como indica la [puesta en marcha](#3-puesta-en-marcha). |
| La API no arranca y el log dice que `JWT_SECRET` es corto, predecible o está revocado | Generá una clave nueva con los mismos comandos. |
| Docker informa que un puerto está en uso | Cerrá el programa o el contenedor que usa el 8080, 8000, 5432 o 4010. |
| El pie dice "Servicio: sin conexión" | La API todavía está arrancando o falló. Revisá `docker compose logs api` y recargá la página. |
| "Tu sesión venció. Volvé a ingresar." | Pasaron 8 horas o cambió la clave. Ingresá de nuevo. |
| Una incidencia no aparece como destino en **Registrar uso** | Tiene que estar en reparación. Iniciala desde **Seguimiento**. |
| **Escanear** avisa que la cámara no está disponible | La cámara solo funciona en `localhost` o por HTTPS. En la computadora, abrí http://localhost:8080. Desde un celular con `http://<ip>:8080` no se habilita: escribí el código a mano o, con Chrome para Android, usá la redirección de puertos por USB y abrí http://localhost:8080 en el celular. |
| **Escanear** avisa que no se dio permiso | Habilitá la cámara para el sitio en la configuración del navegador (ícono a la izquierda de la dirección) y volvé a tocar **Escanear**. |
| La cámara está abierta pero no lee el código | Acercá o alejá la etiqueta, mejorá la luz y evitá reflejos. Si no lo lee, tocá **Cerrar** y escribí el código. |
| Swagger responde `401` | Repetí el login y volvé a cargar el token en **Authorize**. |
| Los números no coinciden con el recorrido | La base ya tenía datos. Volvé al estado inicial como se indica en la [sección 5](#5-recorrido-por-los-casos-de-uso). |

## 8. Limitaciones

**Fuera de la entrega, pendiente de autorización de la cátedra** ([detalle y registro](alcance_cr05.md)):

- Reconocimiento de repuestos por foto: las fotos se guardan con la incidencia, pero no se analizan.

**Otras limitaciones de esta versión:**

- **Notificaciones:** no se envían por correo; quedan en el log de la API.
- **Compras:** no tienen urgencia (RN-04) ni se generan solas al llegar al mínimo. Una compra pasa a Recibida con la primera recepción, aunque lleguen menos unidades que las pedidas.
- **Consultas sin pantalla:** la trazabilidad y el informe de una incidencia resuelta se consultan desde Swagger. Las fotos y los remitos se guardan, pero no se pueden ver desde la aplicación.
- **Reservas:** si un uso necesita unidades reservadas, el Encargado tiene que liberar la reserva entera; no se puede liberar una parte.
- **Lector QR:** la cámara solo se abre en `localhost` o por HTTPS, y el sistema se sirve por HTTP. Desde un celular en la red local el código se escribe a mano.
- **Máquinas:** no se pueden editar ni dar de baja, ni cambiar su lista de repuestos después del alta. Los repuestos de la lista tienen que existir.
- **Repuestos y cuentas:** no hay alta de repuestos ni de usuarios, ni cambio de contraseña.

## 9. Changelog

Fechas de integración a `main`.

| Fecha | Cambio | PR | Commit |
| --- | --- | --- | --- |
| 2026-12-10 | Lector de códigos QR y de barras con la cámara | #42 | `34b670a` |
| 2026-12-10 | Alta de máquinas con su lista de repuestos (RN-07) | #41 | `f88bb04` |
| 2026-12-10 | Documentación alineada con el estado del sistema (README, responsables y RN-09) | #39 | `06ec578` |
| 2026-12-08 | CR-06: pruebas de concurrencia y rollback de RN-10 en PostgreSQL | #37 | `c62d810` |
| 2026-12-07 | CR-05: pantalla de reservas y panel de Gerencia | #34 | `3321bca` |
| 2026-12-07 | CR-04: avisos de incidencia, cambio de parte y compra (RN-09) | #33 | `b609a1a` |
| 2026-12-06 | CR-01: solicitudes de compra y vínculo con la recepción | #32 | `fa79b88` |
| 2026-12-03 | CR-02: resolución de incidencias con informe | #31 | `f08a8f6` |
| 2026-12-03 | CR-03: `JWT_SECRET` obligatorio y fuera del repositorio | #30 | `0db3863` |
| 2026-11-19 | Tests automáticos del front | #29 | `baa5fc1` |
| 2026-11-19 | Historial de movimientos por repuesto (RN-06) | #27 | `1309fb0` |
| 2026-11-19 | Swagger publicado en el puerto 8080 | #24 | `f77ebb9` |
| 2026-11-17 | Login con JWT y cuentas por rol | #18 | `359aebf` |
| 2026-11-17 | La web usa la API real en lugar del mock | #17 | `8ec3b18` |
| 2026-11-02 | Reglas de negocio de stock, incidencias y reservas, con sus tests | #15, #16 | `a98ea8e`, `11cd3cd` |
| 2026-11-01 | Base del front y del backend | #12, #13, #14 | `7f5fe06`, `3791010`, `71c3bc9` |
