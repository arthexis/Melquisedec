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
