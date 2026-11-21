# Melquisedec

Herramienta local experimental para referencias litúrgicas de México y puente hacia el comando bíblico existente. No sustituye clientes ni instalaciones actuales. Desarrollado para [issue 109](https://github.com/arthexis/gway-agent-ops/issues/109), instalado como canario de solo lectura en gway-001 el 20 de noviembre de 2026.

## Consultas

Python 3.10+ con base de zonas horarias del sistema. Instalar en entorno virtual con `python3 -m venv .venv && .venv/bin/pip install .`; ejecutar `.venv/bin/melquisedec today`, `date 2026-11-22`, o `refresh [AAAA-MM-DD]`. La salida es JSON UTF-8; errores salen por stderr y código 1. Una respuesta en caché caducada se devuelve con `stale: true`, advertencia y código 1; `retrieved_at` conserva el instante original UTC. Sin datos válidos no se emite JSON inventado. `today` usa America/Monterrey, independientemente de la zona del equipo. `melquisedec bible ...` delega sin cambiar argumentos ni salida a `/home/arthe/.local/bin/bible` y conserva su código de salida.

Datos por fecha en `$XDG_CACHE_HOME/melquisedec` o `~/.cache/melquisedec`, TTL 24 horas, actualización explícita y dos intentos HTTP con timeout de 10 segundos; reemplazo atómico conserva el último dato válido si falla el proveedor. No se requiere servidor ni credencial. El esquema `1.0` distingue referencia (`citation`) de texto o URL no disponible (`null`); `second: null` indica que el proveedor no proporciona una segunda lectura de la Misa, no una lectura del Oficio. `alternatives` conserva opciones de celebración del proveedor sin elegirlas. Las referencias bíblicas usan abreviaturas originales del proveedor. Salmo/respuesta, aclamación y oraciones se dejan vacíos cuando no hay fuente autorizada. `mass_prayers` es el punto de extensión para una futura fuente con derechos verificados; no se implementa adquisición de oraciones.

## Fuente y límites

[ambo-liturgical-calendars](https://github.com/igorlaguiar/ambo-liturgical-calendars), licencia MIT, suministra datos de terceros para México en forma ordinaria mediante jsDelivr; no es la CEM ni una autoridad litúrgica. Las citas bíblicas del proveedor Ambo cubren solamente 2026–2027. Desde 2028 hasta 2100 se ofrece, si el motor romcal está disponible, SOLO calendario mexicano calculado, sin citas bíblicas ni oraciones; estas se devuelven como null y completeness=calendar_only. El [sitio CEM](https://sistemas.cem.org.mx/misal/) no se ha verificado como fuente licenciada para redistribuir textos. Las referencias no prueban el leccionario aplicable a una diócesis ni incorporan necesariamente lecturas propias u opciones. Verificar con el misal local.

Comparación realizada 20 noviembre 2026: el 21 de noviembre Ambo da Ap 11:4-12 y Lc 20:27-40, mientras [Arquidiócesis de Guadalajara](https://www.arquidiocesisgdl.org/lectura_dia21.php) publica lecturas propias de la memoria y Mt 12:46-50; no se ha establecido la aplicabilidad de cada opción. Para el 22 de noviembre, Ambo da solemnidad de Cristo Rey, Ez 34:11-12,15-17, 1 Co 15:20-26,28 y Mt 25:31-46; contrastar con [Guadalajara](https://arquidiocesisgdl.org/lectura_dia22.php). No se copian textos completos.

## Biblia existente

En gway-001, `/home/arthe/.local/bin/bible` configura `CLIBLE_DATA_DIR` y delega al `clible` administrado por uv. Los datos existentes están en `~/.local/share/clible`. Fuente observada `/home/arthe/Repos/clible-v2`, origin `arthexis/clible-v2`, upstream `mvirtai/clible-v2`, commit local `b491a208e764117873963a4edaab6e78aafed4b4`. No se identificó unidad systemd o interfaz HTTP bíblica; tampoco se ha demostrado que este CLI sea el servicio referido por el issue ni que se conozcan todos sus clientes. Hay aviso de traducciones, pero no se ha establecido licencia del código ni derechos de cada traducción: no se ha copiado código ni texto bíblico. La paridad del puente se limita a delegación de argumentos, salida y estado al ejecutable instalado.

## Validación y operación canaria

`PYTHONPATH=src python3 -m unittest discover -s tests -v`. Para probar sin instalar: `PYTHONPATH=src python3 -m melquisedec.cli date 2026-11-21`. Las unidades de usuario en `systemd/` están instaladas en gway-001 y el timer está habilitado para **04:50 America/Monterrey**, con `Persistent=true` y usuario `arthe` (linger activo). Desplegar idempotentemente después de un checkout/revisión de main con `./scripts/install-user.sh` en gway-001; no requiere root ni instala AgentOps. Verificar manualmente con `melquisedec today`, `melquisedec date 2026-11-22` y `systemctl --user list-timers melquisedec-refresh.timer`. El servicio falla si solamente pudo devolver caché caducada. Sin Ansible todavía: la receta es un instalador de usuario de un solo comando. No cambia la automatización de ChatGPT de las 05:00.

## Metadatos oficiales y derechos
Para el mes civil actual, el programa consulta una sola página pública diaria de la Arquidiócesis de Guadalajara y **verifica día, mes y año de la página** antes de extraer únicamente referencias breves y banderas de presencia de secciones. Las URLs lectura_diaN.php se reutilizan cada mes; una consulta de meses históricos o futuros no se considera verificada por esa ruta. No se conservan HTML, lecturas completas, antífonas, respuestas ni oraciones. El sitio de Guadalajara declara *Todos los derechos reservados* y **no consta permiso de redistribución de textos**. Los campos mass_prayers continúan null y la página fuente queda enlazada solo cuando se verifica la fecha. El resultado muestra official_metadata con procedencia, forma propia o indeterminada, y las lecturas propias en reading_options por separado de Ambo; nunca reemplaza silenciosamente las citas originales. La vigencia de una selección propia en Monterrey requiere comprobar su leccionario local. Si falla la consulta, la salida sigue siendo parcial y la falta de verificación es explícita.

## Calendario 2028 en adelante
El motor MIT [romcal](https://github.com/romcal/romcal), junto con el paquete específico @romcal/calendar.mexico (versión fijada en tools/romcal/package-lock.json), calcula celebraciones, grados, colores y opciones del calendario mexicano. Es un proyecto abierto de terceros, no un misal oficialmente validado por la CEM. El instalador ejecuta npm ci con scripts deshabilitados si Node/npm están disponibles. El cálculo 2028+ devuelve siempre coverage.completeness=calendar_only, con **todas las referencias bíblicas y oraciones null**, incluso las segundas lecturas de solemnidades; no quiere decir que falten en la misa. Nunca se utiliza el calendario de EUA como sustituto. Las futuras actualizaciones de normas litúrgicas requieren revisar la versión del proveedor. La ruta del motor puede configurarse con MELQUISEDEC_ROMCAL_SCRIPT; el despliegue canario por defecto la encuentra en /home/arthe/Repos/melquisedec/tools/romcal/calendar.cjs.

El servicio diario actual utiliza únicamente la fuente Ambo de 2026–2027 y no necesita Node para esas fechas. La inclusión de referencias oficiales completas, permisos y cobertura del leccionario para 2028+ sigue pendiente en issue #3.

## Biblia local: lecturas del día (sin textos en el repositorio)

El comando estable **bible** admite ahora la bandera `--today`, instalada en el wrapper de usuario de `gway-001` por `./scripts/install-user.sh`:

```sh
bible --today
bible --today --translation spanishdhh
bible --today --form ordinary
bible --today --form proper
bible --today --date 2026-11-21
```

Sin `--today`, los comandos anteriores de `clible-v2` (`bible verse`, `bible seed`, `bible search`, etc.) se delegan **sin cambiar argumentos**, base de datos ni entorno. La versión original del wrapper se conserva como `~/.local/bin/bible.before-melquisedec` al instalar por primera vez; se rehúsa sobrescribir un wrapper de procedencia desconocida.

La bandera consulta Melquisedec para **identificar las citas** y ejecuta **localmente** `bible verse CITA --json --translation ID` para mostrar cada versículo sin bajar ninguna Biblia ni guardar/copiar su texto en GitHub o en la caché de liturgia. La selección `auto` usa lecturas propias publicadas por Guadalajara solo cuando están verificadas para la fecha y el título de la celebración concuerda con el calendario; si son propias locales diferentes, conserva las referencias feriales salvo que se pida explícitamente `--form proper`. Se muestra la procedencia y se advierte que no queda garantizada la aplicabilidad a Monterrey. `--form ordinary` obliga a Ambo México, y `--form proper` exige una fuente propia verificada; no sustituye lecturas a escondidas.

Se utiliza la traducción DHH local (`spanishdhh`) por omisión; se puede cambiar a `spa-rv1909` o `web`. La equivalencia **Zac 2,14–17 litúrgico = Zac 2:10–13 en DHH local** está documentada en https://sbp.org.py/biblia/DHH/ZEC.2/ ; las demás referencias mantienen su numeración de origen. Los intervalos discontinuos se consultan separadamente. Si el formulario solo indica un capítulo (p. ej. el cántico «Lc 1») o no se reconoce una numeración, se **omite el texto no verificable**, sin inventar versículos ni mostrar un capítulo entero. Una salida incompleta usa código 2; datos litúrgicos caducados o calendario sin leccionario producen error. El servicio/timer 04:50 sigue recargando únicamente metadatos del día.
