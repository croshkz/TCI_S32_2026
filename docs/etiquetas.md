# Etiquetas QR para la demo

Códigos QR de los repuestos y las máquinas que carga el seed. Sirven para probar el lector de la aplicación: imprimí esta página o abrila en otra pantalla y apuntale la cámara.

Cada QR contiene solo el código (por ejemplo `REP-6204`), que es lo mismo que se escribe a mano en el campo.

## Repuestos

| Rodamiento 6204 | Correa dentada HTD 8M |
| :---: | :---: |
| ![REP-6204](img/etiquetas/REP-6204.png) | ![REP-0100](img/etiquetas/REP-0100.png) |

Se escanean en **Registrar uso**, **Cargar stock**, **Compras** y **Reservas**.

## Máquinas

| Caldera 2 | Fraccionador 1 | Banda 3 |
| :---: | :---: | :---: |
| ![MAQ-0001](img/etiquetas/MAQ-0001.png) | ![MAQ-0002](img/etiquetas/MAQ-0002.png) | ![MAQ-0003](img/etiquetas/MAQ-0003.png) |

Se escanean en **Incidencia**, para indicar la máquina con la falla.

## Antes de escanear

- La cámara solo se abre en `http://localhost:8080` o por HTTPS. Desde un celular en la red local con `http://<ip>:8080` el navegador no la habilita; la app lo avisa y se puede seguir escribiendo el código a mano. Ver [ADR-0008](adr/0008-lectura-de-codigos-en-el-navegador.md).
- La primera vez, el navegador pide permiso para usar la cámara.
- Cualquier código de barras de uso común (Code 128, EAN, etc.) que contenga el código del repuesto también se lee.
