# ADR-0008: Lectura de códigos QR y de barras en el navegador con ZXing

- **Estado:** Propuesto
- **Fecha:** 2026-12-10
- **Responsable:** A definir

## Contexto

El CU-01 empieza escaneando el código del envase con la cámara del celular (pasos 2 y 3), y el reporte de incidencias identifica la máquina por su código QR. Hasta ahora el código se escribía a mano. La aplicación es una SPA que se usa desde el navegador del celular; no hay una app nativa.

Restricciones:

- Los navegadores solo dan acceso a la cámara en un contexto seguro: HTTPS o `localhost`.
- La API nativa de lectura (`BarcodeDetector`) existe en Chrome para Android, pero no en Safari (iOS) ni en Firefox.
- La red de la planta puede no tener salida a internet, así que no se puede depender de descargar nada de un CDN.

## Decisión

- La lectura se hace en el navegador con [`@zxing/browser`](https://github.com/zxing-js/browser), una librería en JavaScript puro que lee QR y los formatos de barras habituales (Code 128, EAN, etc.).
- La librería se encapsula en [`web/src/escaner/lector.ts`](../../web/src/escaner/lector.ts), que pide la cámara trasera y devuelve el primer código leído. Se carga con `import()` recién cuando el usuario toca **Escanear**, así que no suma peso a la carga inicial.
- El componente [`CampoCodigo`](../../web/src/escaner/CampoCodigo.tsx) agrupa el input, el botón **Escanear**, el botón **Buscar** y la vista de la cámara. Lo usan todas las pantallas que piden un código de repuesto o de máquina.
- El código leído se carga en el mismo campo que el ingreso manual y sigue el mismo camino hacia la API. La API no cambia: recibe el código igual que antes.
- El ingreso manual queda siempre disponible (escenario 3a del CU-01). Si la cámara no está disponible o el usuario no da permiso, se avisa y se sigue a mano.

## Alternativas consideradas

- **`BarcodeDetector` nativo:** no necesita dependencias, pero deja afuera a los celulares con iOS.
- **Polyfill de `BarcodeDetector` basado en WebAssembly (`zxing-wasm`):** por defecto descarga el `.wasm` de un CDN; habría que servirlo nosotros y configurar Nginx para eso.
- **Enviar la foto a la API y leerla en el servidor:** suma una subida de imagen por cada lectura y no permite leer en vivo desde el video.

## Consecuencias

- La lectura funciona en Chrome, Safari y Firefox, en el celular y en la computadora.
- Se suma una dependencia al front (unos 450 kB sin comprimir, en un archivo aparte que solo se descarga al escanear).
- La cámara solo funciona en `localhost` o por HTTPS. El despliegue actual sirve HTTP en el puerto 8080, así que desde un celular en la red local la cámara no se abre hasta configurar HTTPS en Nginx. Mientras tanto, la app avisa y se puede seguir con el ingreso manual.
- Las etiquetas de la demo (repuestos y máquinas del seed) están en [docs/etiquetas.md](../etiquetas.md).
