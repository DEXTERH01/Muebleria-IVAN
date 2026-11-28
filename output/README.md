# Evidencias de validación · 2026-11-28

Evidencias versionadas por solicitud explícita de Christian. Las capturas y los
videos proceden del recorrido con identidades ficticias, Supabase local y FastAPI
real. No acreditan el flujo autenticado del despliegue público ni Cloudinary real.

| Archivos | Contenido |
| --- | --- |
| `phase7-public-performance.json` | 300 solicitudes públicas medidas de catálogo, detalle y estimación, con primera solicitud separada |
| `phase7-ml-performance-20261128-0909.json` | Muestra ML local de las 09:09, hora de Lima |
| `phase7-ml-performance-20261128-0921.json` | Muestra ML local citada en el informe de rendimiento |
| `phase7-ml-performance.json` | Última ejecución ML local guardada; incluye su propia fecha y método |
| `phase7-local-workflow/*.png` | Cotización, proyecto aprobado, instalación con saldo cero y portal del cliente |
| `phase7-local-workflow/cliente-local.webm` | Recorrido del cliente |
| `phase7-local-workflow/administracion-local.webm` | Aprobación, conversión, pagos y producción |

El método y los límites de las mediciones se describen en
[`PERFORMANCE_BASELINE.md`](../frontend/quality/PERFORMANCE_BASELINE.md).
El recorrido se reproduce con `frontend/quality/verify-local.ps1` sobre una base
local desechable preparada según el [README del frontend](../frontend/README.md).

Las grabaciones automáticas `page@*.webm`, los fotogramas intermedios y los
borradores en `tmp/` se conservan localmente y se ignoran en Git.
