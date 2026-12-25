# Liturgia de las Horas en México

P1 permite probar el contrato local sin consultar la red ni escribir caché.
La fuente real está desactivada. No hay textos de oración en los ejemplos.

```sh
melquisedec hours coverage --demo
melquisedec hours date 2026-12-24 vespers --demo
melquisedec hours date 2026-12-25 --demo
melquisedec hours today lauds
```

La salida JSON 1.0 usa la fecha civil en America/Monterrey. Cada Hora tiene
date, hour, variant (I o II para Vísperas cuando corresponda, null en otros
casos) y blocks ordenados con kind y text. La fecha civil se conserva incluso
en primeras Vísperas. coverage enumera fechas disponibles e identificadores
de Hora. missing enumera ausencias del día entero aun al filtrar una Hora.

Sin --demo se devuelve provider_disabled (código 1, sin datos).
Con --demo las únicas fechas son 2026-12-24 y 2026-12-25 (synthetic, código 0).
Fuera de ese intervalo devuelve unavailable (1). Argumentos inválidos salen
con 2. Los consumidores deben distinguir la fuente sintética de datos reales.

## Evaluación de la fuente

El 24 de diciembre de 2026 la [tabla pública de la CEM](https://sistemas.cem.org.mx/liturgia_app/)
mostraba 31 días consecutivos del 7 de diciembre al 6 de enero, con ocho
columnas de contenido pobladas. La búsqueda por fecha no cambiaba el enlace.
La muestra de Navidad distinguía primeras y segundas Vísperas. Esta observación
no garantiza cobertura, integridad editorial ni una ventana móvil.

Antes de conectar una fuente real, confirmar el canal de acceso, actualización,
derechos de reproducción, conservación, atribución y lectura sin conexión.
Mantener el contenido fuera del repositorio y separar la caché del Misal.
