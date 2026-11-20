# Melquisedec

Herramienta local experimental para referencias litúrgicas de México y puente hacia el comando bíblico existente. No sustituye clientes ni instalaciones actuales. Desarrollado para [issue 109](https://github.com/arthexis/gway-agent-ops/issues/109), instalado como canario de solo lectura en gway-001 el 20 de noviembre de 2026.

## Consultas

Python 3.10+ con base de zonas horarias del sistema. Instalar en entorno virtual con `python3 -m venv .venv && .venv/bin/pip install .`; ejecutar `.venv/bin/melquisedec today`, `date 2026-11-22`, o `refresh [AAAA-MM-DD]`. La salida es JSON UTF-8; errores salen por stderr y código 1. Una respuesta en caché caducada se devuelve con `stale: true`, advertencia y código 1; `retrieved_at` conserva el instante original UTC. Sin datos válidos no se emite JSON inventado. `today` usa America/Monterrey, independientemente de la zona del equipo. `melquisedec bible ...` delega sin cambiar argumentos ni salida a `/home/arthe/.local/bin/bible` y conserva su código de salida.

Datos por fecha en `$XDG_CACHE_HOME/melquisedec` o `~/.cache/melquisedec`, TTL 24 horas, actualización explícita y dos intentos HTTP con timeout de 10 segundos; reemplazo atómico conserva el último dato válido si falla el proveedor. No se requiere servidor ni credencial. El esquema `1.0` distingue referencia (`citation`) de texto o URL no disponible (`null`); `second: null` indica que el proveedor no proporciona una segunda lectura de la Misa, no una lectura del Oficio. `alternatives` conserva opciones de celebración del proveedor sin elegirlas. Las referencias bíblicas usan abreviaturas originales del proveedor. Salmo/respuesta, aclamación y oraciones se dejan vacíos cuando no hay fuente autorizada. `mass_prayers` es el punto de extensión para una futura fuente con derechos verificados; no se implementa adquisición de oraciones.

## Fuente y límites

[ambo-liturgical-calendars](https://github.com/igorlaguiar/ambo-liturgical-calendars), licencia MIT, suministra datos de terceros para México en forma ordinaria mediante jsDelivr; no es la CEM ni una autoridad litúrgica. Cobertura documentada 2026–2027; otros años se rechazan. El [sitio CEM](https://sistemas.cem.org.mx/misal/) no se ha verificado como fuente reutilizable de textos. Las referencias no prueban el leccionario aplicable a una diócesis ni incorporan necesariamente lecturas propias u opciones. Verificar con el misal local.

Comparación realizada 20 noviembre 2026: el 21 de noviembre Ambo da Ap 11:4-12 y Lc 20:27-40, mientras [Arquidiócesis de Guadalajara](https://www.arquidiocesisgdl.org/lectura_dia21.php) publica lecturas propias de la memoria y Mt 12:46-50; no se ha establecido la aplicabilidad de cada opción. Para el 22 de noviembre, Ambo da solemnidad de Cristo Rey, Ez 34:11-12,15-17, 1 Co 15:20-26,28 y Mt 25:31-46; contrastar con [Guadalajara](https://arquidiocesisgdl.org/lectura_dia22.php). No se copian textos completos.

## Biblia existente

En gway-001, `/home/arthe/.local/bin/bible` configura `CLIBLE_DATA_DIR` y delega al `clible` administrado por uv. Los datos existentes están en `~/.local/share/clible`. Fuente observada `/home/arthe/Repos/clible-v2`, origin `arthexis/clible-v2`, upstream `mvirtai/clible-v2`, commit local `b491a208e764117873963a4edaab6e78aafed4b4`. No se identificó unidad systemd o interfaz HTTP bíblica; tampoco se ha demostrado que este CLI sea el servicio referido por el issue ni que se conozcan todos sus clientes. Hay aviso de traducciones, pero no se ha establecido licencia del código ni derechos de cada traducción: no se ha copiado código ni texto bíblico. La paridad del puente se limita a delegación de argumentos, salida y estado al ejecutable instalado.

## Validación y operación canaria

`PYTHONPATH=src python3 -m unittest discover -s tests -v`. Para probar sin instalar: `PYTHONPATH=src python3 -m melquisedec.cli date 2026-11-21`. Las unidades de usuario en `systemd/` están instaladas en gway-001 y el timer está habilitado para **04:50 America/Monterrey**, con `Persistent=true` y usuario `arthe` (linger activo). Desplegar idempotentemente después de un checkout/revisión de main con `./scripts/install-user.sh` en gway-001; no requiere root ni instala AgentOps. Verificar manualmente con `melquisedec today`, `melquisedec date 2026-11-22` y `systemctl --user list-timers melquisedec-refresh.timer`. El servicio falla si solamente pudo devolver caché caducada. Sin Ansible todavía: la receta es un instalador de usuario de un solo comando. No cambia la automatización de ChatGPT de las 05:00.
