# Línea base local de rendimiento

Fecha de medición: 2026-11-21. La API FastAPI se ejecutó localmente en `demo` y consultó la base de prueba de Supabase. Se enviaron 12 solicitudes secuenciales por endpoint desde PowerShell antes y después de agrupar las consultas del catálogo; las solicitudes GET y de estimación solo leyeron datos. No se crearon cotizaciones, pedidos ni pagos.

| Operación | Muestras por etapa | Errores antes/después | P50 antes → después (ms) | P95 antes → después (ms) |
| --- | ---: | ---: | ---: | ---: |
| `GET /api/v1/products?page=1&pageSize=100` | 12 | 0/12 → 0/12 | 3728.2 → 1016.2 | 4069.1 → 1636.5 |
| `GET /api/v1/products/ropero-andino` | 12 | 0/12 → 0/12 | 899.3 → 842.4 | 920.2 → 871.9 |
| `POST /api/v1/quotes/estimate` | 12 | 0/12 → 0/12 | 723.5 → 710.4 | 771.4 → 745.3 |

P50 y P95 usan el rango más cercano sobre la muestra ordenada. En la lista, agrupar las consultas redujo P50 en 72.7% y P95 en 59.8%. Es una comparación exploratoria de baja concurrencia: incluye la latencia del cliente PowerShell, el backend local y la conexión a Supabase demo. No representa la experiencia de una persona usuaria ni una prueba de carga.

## Muestra de la API publicada

Fecha: 2026-11-28. Se enviaron 12 solicitudes secuenciales por ruta desde esta estación con `curl.exe` a Render, sin escribir datos. La estimación usó el producto `centro-tv-flotante` con medidas mínimas válidas (1200 × 450 × 300 mm). P50 y P95 se calcularon por rango más cercano sobre las duraciones totales de `curl` ordenadas. Los códigos HTTP distintos de 200 cuentan como errores.

| Operación | Muestras | Errores | P50 (ms) | P95 (ms) |
| --- | ---: | ---: | ---: | ---: |
| `GET /api/v1/products?page=1&pageSize=100` | 12 | 0 | 707.5 | 1452.9 |
| `GET /api/v1/products/centro-tv-flotante` | 12 | 0 | 627.3 | 680.3 |
| `POST /api/v1/quotes/estimate` | 12 | 0 | 603.4 | 912.6 |

La muestra incluye red, proxy, Render y PostgreSQL. No aísla la latencia del servidor ni mide concurrencia; tampoco es comparable directamente con la medición local anterior. La lista de catálogo supera el objetivo de referencia de P95 menor a 700 ms para lecturas simples. La página publicada de Netlify respondió HTTP 200 en `/`, `/catalogo` y `/cotizador`; esto comprueba la entrega de la SPA, no el recorrido funcional en navegador.

Esta primera muestra no mide inferencia ni concurrencia. Las siguientes mediciones amplían esa evidencia sin convertirla en una certificación de rendimiento de producción.

## API publicada: muestra ampliada y concurrencia

Fecha: 2026-11-28. Desde esta estación se ejecutó:

```powershell
node --use-system-ca frontend/quality/measure-api.mjs --base-url https://muebleria-ivan.onrender.com --samples 50 --concurrency 3 --output output/phase7-public-performance.json
```

El script descubre un producto activo, prepara una estimación válida y mide la respuesta completa, incluida la transferencia del cuerpo. Separa la primera solicitud de cada operación; después ejecuta 50 solicitudes secuenciales y 50 con tres trabajadores por ruta. P50/P95 usan rango más cercano sobre respuestas exitosas. Los errores HTTP o de red se contabilizan aparte y hacen fallar el comando. El JSON conserva fecha, rutas, códigos, primera solicitud, percentiles y duración de cada escenario. Solo se lee catálogo y se calcula una estimación: no se crean cotizaciones ni pagos.

| Operación | Primera solicitud (ms) | P50 secuencial (ms) | P95 secuencial (ms) | P50 con 3 trabajadores (ms) | P95 con 3 trabajadores (ms) | Errores / muestras medidas |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Catálogo, 100 productos | 774,348 | 746,604 | 848,623 | 662,441 | 1479,572 | 0 / 100 |
| Detalle `centro-tv-flotante` | 537,508 | 571,579 | 633,585 | 576,716 | 616,697 | 0 / 100 |
| Estimación | 557,902 | 563,706 | 1091,019 | 542,766 | 612,404 | 0 / 100 |

Las 300 solicitudes medidas respondieron HTTP 200. No se cuenta la preparación ni las primeras solicitudes dentro de esas 300. El catálogo supera el objetivo P95 de 700 ms tanto secuencialmente como con tres trabajadores; el detalle queda por debajo en ambos escenarios. La diferencia entre escenarios no demuestra una mejora causal: se ejecutaron en momentos distintos y varían red, caché y carga del servicio. La primera solicitud tampoco garantiza un arranque en frío. No se compara directamente con la muestra anterior realizada con `curl`.

## Inferencia con PostgreSQL y Auth locales

Fecha: 2026-11-28, 09:21 hora de Lima. Python 3.12.10, Supabase CLI 3.4.0 y PostgreSQL 17.12 local. Tras aplicar migraciones y seed desde cero, `./frontend/quality/verify-local.ps1` aprobó el bloque completo: 56 pruebas frontend, build, 93 pruebas backend (diez de integración), Ruff, 68 comprobaciones SQL, seis E2E controlados y un recorrido real en navegador. La medición corresponde a `backend/tests/integration/test_phase7_ml_postgres.py`. El JSON de esta ejecución se conserva en `output/phase7-ml-performance-20261128-0921.json`; el ejecutor actualiza también `output/phase7-ml-performance.json` al repetirlo.

Cada endpoint recibió una primera solicitud separada, 30 solicitudes calientes secuenciales y otras 30 con tres trabajadores. P50/P95 usan rango más cercano. La duración abarca FastAPI TestClient, validación del JWT y rol, carga/inferencia del artefacto y persistencia de la predicción en PostgreSQL. No incluye la red ni Render y no aísla exclusivamente el cálculo del modelo. La primera solicitud no representa necesariamente una carga en frío del proceso.

| Endpoint | Primera solicitud (ms) | P50 secuencial (ms) | P95 secuencial (ms) | P50 con 3 trabajadores (ms) | P95 con 3 trabajadores (ms) | Errores / muestras calientes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `POST /api/v1/ml/production-days` | 156,120 | 192,920 | 294,890 | 323,797 | 863,653 | 0 / 60 |
| `POST /api/v1/ml/delay-risk` | 128,165 | 133,730 | 204,388 | 179,464 | 794,262 | 0 / 60 |

Las 122 predicciones de la medición, incluidas las primeras, respondieron HTTP 200 y quedaron vinculadas a una versión de modelo persistida. Se comprobó la etiqueta **Datos de prueba**, el acceso denegado a visitante/cliente, el fallback persistido al faltar el artefacto y la igualdad de pedidos y pagos antes y después. Las dos solicitudes de fallback se verificaron aparte de la medición.

Los P95 secuenciales locales quedan por debajo de 300 ms; los concurrentes lo superan. Esto no acredita el objetivo de inferencia del despliegue de demo. La estación y la carga de Docker afectan los tiempos; no se extrapolan a producción.

## Acciones de mejora

| Prioridad | Evidencia | Siguiente acción |
| --- | --- | --- |
| Alta | Catálogo público P95 848,623 / 1479,572 ms | Medir por separado SQL, pool/conexión y servidor antes de optimizar; repetir los mismos escenarios |
| Alta | ML local concurrente P95 863,653 / 794,262 ms | Separar tiempo de modelo, JWT y persistencia; medir después en demo con cuenta de operador autorizada |
| Pendiente de entorno | Arranque en frío público e inferencia desplegada | Medir en una ventana identificada y con configuración de demo, sin presentar la primera solicitud de esta muestra como arranque en frío |

## Verificación tras integrar el libro financiero

El 2026-11-28 pasaron 65 pruebas frontend y el build, 123 pruebas backend con diez integraciones reales, Ruff, 77 comprobaciones SQL, seis E2E controlados y un recorrido real hasta instalación. La ejecución frontend local usó `--maxWorkers=1`. El libro de gastos se comprobó por API con PostgreSQL real, incluyendo permisos, idempotencia, reversión, auditoría y cinco periodos comparados con SQL independiente. Se corrigió la serialización de nulos opcionales de auditoría y se conservaron las dos migraciones con versiones únicas.

Estos resultados de integración no reemplazan las muestras de latencia anteriores. La tabla ML conserva el corte de las 09:21 y su JSON archivado; el archivo sin hora se actualiza al repetir la suite.
