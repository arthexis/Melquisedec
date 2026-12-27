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

## Auditoría local de metadatos

```sh
python -m melquisedec.hours_audit --demo
python -m melquisedec.hours_audit --metadata inventario.jsonl --start 2026-12-24 --end 2026-12-25
```

Usar un archivo por fuente y edición con metadatos autorizados. Guardar por
separado procedencia, versión y condiciones de uso. Ejemplo de una línea JSONL

```json
{"date":"2026-12-24","hour":"vespers","variant":"I"}
```

Cada fila representa una Hora observada en la fecha civil de Monterrey.
Usar los identificadores de `hours coverage` y variante null salvo I o II
en Vísperas. Una sola fila por fecha y Hora. Campos adicionales, duplicados
y fechas fuera del intervalo invalidan el archivo completo (salida 2).
La entrada es independiente de los sobres CLI 1.0 y MCP v1. Excluir bloques
y textos. Un proveedor desactivado no acredita ninguna observación.

El intervalo predeterminado incluye del 2023-12-03 al 2029-12-01 para poder
cruzar después las fechas con el estudio de Misa. Son 17 528 posiciones
posibles. El ejemplo sintético ocupa 16. Los intervalos de ausencia incluyen
ambos extremos y solo describen el inventario aportado. Una fecha completa
tiene los ocho identificadores. Esto no verifica contenido ni lecturas.
Antes de analizar temas se necesitan referencias por bloque, edición autorizada
y controles por Hora y repetición. No contar ausencias como ceros temáticos.

## Adaptador local y límites de v1

`OfficeSource` recibe un identificador, edición, revisión, fechas civiles
ordenadas sin duplicados y una función local que devuelve los registros
de una fecha. Solo se conecta el ejemplo sintético integrado mediante
`demo=true`. Los clientes no pueden proporcionar rutas, URLs ni adaptadores.
La procedencia identifica el lote y no concede permisos.

`resolve(day, selected)` valida el día antes del filtro. Conserva la fecha
civil incluso en Vísperas I. Devuelve `unavailable` sin registros, `incomplete`
con una a siete Horas, `complete` con ocho y `invalid` si falla la lectura
o la validación. La integridad es estructural y no certifica la edición.
El contrato v1 de CLI y MCP omite los días parciales o inválidos en cobertura
y responde `unavailable` sin bloques al consultarlos en demo. Sin demo sigue
en `provider_disabled`. No se sustituye otra fecha, la Misa ni otra fuente.
La activación futura requiere revisar permisos y versionar los clientes
para comunicar procedencia y estados parciales.

### Borrador de consulta a la CEM (sin enviar)

A quien corresponda en la Conferencia del Episcopado Mexicano,

¿Podrían indicar el titular y el canal autorizado para integrar la Liturgia
de las Horas de México en Melquisedec, un servicio de consulta con acceso
autenticado y cliente móvil? Solicitamos confirmar por escrito, separadamente
para metadatos y textos de cada tipo de bloque, qué se permite consultar
automáticamente, reproducir, guardar en servidor, mostrar al usuario y
conservar sin conexión. ¿Qué atribución, límites de acceso, vigencia,
territorio, costos y condiciones de corrección o retirada aplican?

¿Ofrecen API o exportación documentada con fechas disponibles, archivo
histórico, calendario y edición, identificadores de Hora, primeras y segundas
Vísperas y revisiones? Agradeceríamos saber si las referencias por bloque
pueden conservarse para análisis interno y si algún material requiere
autorización adicional de terceros. No solicitamos redistribuir el corpus.
