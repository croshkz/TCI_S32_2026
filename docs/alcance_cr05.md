# Alcance de pantallas y capacidades (CR-05)

Este documento separa lo que se completó en el front para CR-05 de lo que queda fuera del alcance de la entrega. Los recortes **no están aprobados** hasta que la cátedra los autorice por escrito. Cuando llegue la respuesta, se registra en la tabla del final.

## Completado

| Recorrido | Pantalla | Qué se puede demostrar |
| --- | --- | --- |
| Reservas de mantenimiento preventivo (CU-04, RN-05) | `Reservas` (`#reservas`) | Mantenimiento y el Encargado crean reservas y ven el stock físico, reservado y disponible del repuesto. La lista muestra las reservas activas. |
| Ejecución de reserva (RN-10) | `Reservas` | **Ejecutar** descuenta el stock físico, cierra la reserva y muestra cómo queda el stock. Si la reserva ya no está activa, se muestra el rechazo de la API. |
| Liberación (RN-05) | `Reservas` | Solo el Encargado ve **Liberar**. La API también rechaza la liberación con 403 para cualquier otro rol. |
| Lector QR / código de barras (CU-01) | `Registrar uso`, `Cargar stock`, `Compras`, `Reservas` e `Incidencia` | Cada campo de código tiene el botón **Escanear**: abre la cámara trasera, lee el QR o el código de barras, lo carga en el campo y busca el repuesto. En **Incidencia** lee el código de la máquina. Si la cámara no está disponible o no se da permiso, se avisa y se sigue escribiendo el código a mano (escenario 3a). La cámara solo se abre en `localhost` o por HTTPS ([ADR-0008](adr/0008-lectura-de-codigos-en-el-navegador.md)). Las etiquetas para la demo están en [etiquetas.md](etiquetas.md). |
| Consulta de Gerencia | `Panel` (`#panel`) | Muestra las incidencias por estado, las incidencias abiertas, las compras pendientes y las reservas activas. Es solo lectura: no tiene acciones de escritura. Además, la API rechaza con 403 cualquier escritura del rol `CONSULTA`. |

En las demás pantallas, Gerencia (`CONSULTA`) puede consultar, pero los formularios de escritura no se le ofrecen o la API los rechaza.

## Fuera de alcance (pendiente de aprobación de la cátedra)

| Capacidad | Estado actual | Qué se propone |
| --- | --- | --- |
| Alta de máquina con lista de repuestos | Las máquinas vienen del seed y no hay alta desde la app ni desde la API. | Dejarla fuera de la entrega. Las máquinas se cargan con el seed. |
| Reconocimiento del repuesto por foto | No existe. Las fotos de una incidencia se adjuntan y guardan como evidencia, pero no se analizan. | Dejarlo fuera de la entrega. |

## Registro de aprobación

| Capacidad | Respuesta de la cátedra | Fecha | Enlace al correo |
| --- | --- | --- | --- |
| Alta de máquina con lista | Pendiente | | |
| Lector QR | No hace falta: se implementó (ver Completado) | | |
| Reconocimiento por foto | Pendiente | | |
