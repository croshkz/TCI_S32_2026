# Responsables por caso de uso

Cada caso de uso tiene **un** responsable. El responsable no hace todo el trabajo: se asegura de que el caso de uso funcione de punta a punta (contrato, backend, front y tests), revisa los PR que lo tocan y lleva el seguimiento de sus issues.

| Caso de uso | Reglas | Responsable | Backend | Front | Tests |
| --- | --- | --- | --- | --- | --- |
| **CU-01** Registrar uso de repuesto | RN-01, RN-02, RN-05 | Tiziano Hurst | `POST /repuestos/{codigo}/usos` | `RegistrarUso.tsx`, `escaner/CampoCodigo.tsx` (lector QR) | `test_rn01_descuento_por_uso.py`, `test_rn02_umbral.py`, `RegistrarUso.test.tsx`, `CampoCodigo.test.tsx` |
| **CU-02** Reportar, reparar y resolver incidencias | RN-09 | Cristian Hrynkiewicz | `GET`/`POST /incidencias`, `GET /incidencias/{codigo}`, `POST /incidencias/{codigo}/reparacion`, `POST /incidencias/{codigo}/resolucion` | `Incidencia.tsx`, `SeguimientoIncidencia.tsx` | `test_incidencias.py`, `test_incidencias_resolucion.py`, `SeguimientoIncidencia.test.tsx` |
| **CU-03** Solicitar compras y cargar stock recibido | RN-03, RN-08 | Cristian Hrynkiewicz | `GET`/`POST /compras`, `POST /repuestos/{codigo}/recepciones` | `Compras.tsx`, `CargarStock.tsx` | `test_rn08_recepcion.py`, `test_compras.py` |
| **CU-04** Reservar, liberar y ejecutar reservas | RN-05, RN-10 | Nahuel Hernández Ulanio | `/reservas`, `/reservas/{codigo}/liberacion`, `/reservas/{codigo}/ejecucion` | `Reservas.tsx`, `Panel.tsx` (consulta) | `test_rn05_reservas.py`, `Reservas.test.tsx` |
| **CU-05** Iniciar sesión | — | Nahuel Hernández Ulanio | `POST /auth/login`, `GET /auth/me` | `Login.tsx` | `test_auth_jwt.py`, `test_auth_y_endpoints.py` |
| **CU-06** Consultar trazabilidad de un repuesto | RN-06 | Tiziano Hurst | `GET /repuestos/{codigo}/movimientos` | Sin pantalla (Swagger) | `test_rn06_trazabilidad.py` |
| **CU-07** Dar de alta una máquina con su lista de repuestos | RN-07 | A definir | `GET`/`POST /maquinas`, `GET /maquinas/{codigo}` | `Maquinas.tsx` | `test_rn07_alta_maquina.py`, `Maquinas.test.tsx` |

La especificación completa de CU-01 está en [spec/EntregaM1.md](spec/EntregaM1.md). Las decisiones de arquitectura y sus responsables están en [adr/](adr/README.md).

## Pendiente por caso de uso

| Caso de uso | Pendiente |
| --- | --- |
| CU-01 | HTTPS en Nginx para que la cámara se abra desde el celular en la red local (hoy solo en `localhost`). Consumo de reserva desde el uso (escenario 5a) y desafectación (7a). |
| CU-02 | Envío por correo real: los avisos de RN-09 ya se emiten con destinatarios por rol (CR-04), pero el adaptador por defecto escribe en el log. |
| CU-03 | Delegación y supervisión de la carga (RN-08). |
| CU-04 | Liberación parcial de reservas (hoy se libera la reserva completa). |
| CU-05 | Alta de usuarios y cambio de contraseña. |
| CU-06 | Pantalla de historial en el front. |
| CU-07 | Edición y baja de máquinas y de su lista. Los repuestos de la lista tienen que existir: no hay alta de repuestos nuevos. |