# Evidencia y guion de la demo

Fecha de corte: 2026-11-28. Este documento reúne la arquitectura desplegada, las métricas verificables y el recorrido de exposición. Los resultados de ML provienen de datos de prueba; la demo todavía requiere validar el flujo autenticado completo y realizar sesiones con usuarios.

## Arquitectura desplegada

```mermaid
flowchart TD
    U[Visitante, cliente u operador] --> F[React + TypeScript en Cloudflare Pages]
    F -->|Identidad por correo| A[Supabase Auth]
    F -->|HTTPS + JWT, datos comerciales| B[FastAPI en Render]
    B -->|SQLAlchemy| D[PostgreSQL en Supabase, esquema app]
    B -->|Firmas y metadatos| C[Cloudinary]
    F -->|Carga firmada de imágenes| C
    B --> O[A* y Hill Climbing]
    B --> M[Inferencia ML consultiva]
```

FastAPI valida JWT, rol y propiedad antes de consultar datos comerciales. El navegador usa Supabase directamente solo para autenticación. PostgreSQL conserva cotizaciones, pedidos, pagos, auditoría, ejecuciones de algoritmos y predicciones. Los importes viajan en céntimos y las medidas canónicas en milímetros. Los modelos y algoritmos recomiendan acciones; no modifican pedidos ni pagos por sí solos. El contrato versionado es [`contracts/openapi.json`](../contracts/openapi.json).

URL pública: <https://muebleria-ivan.pages.dev>. API y Swagger: <https://muebleria-ivan.onrender.com/docs>. Netlify continúa documentado como respaldo durante el cambio de hosting; el retiro definitivo no está registrado como completado en [`SEGUIMIENTO.md`](SEGUIMIENTO.md).

## Métricas y pruebas verificadas

| Evidencia | Resultado | Alcance |
| --- | --- | --- |
| Frontend unitario, 2026-11-28 | 65 pruebas en 19 archivos aprobadas; build aprobado | Proyecto, etapas, pagos y cambios integrados de main; ejecución local con `npm run test -- --maxWorkers=1` y `npm run build` |
| Backend, 2026-11-28 | 123 pruebas aprobadas y Ruff sin errores | Incluye diez integraciones PostgreSQL/Auth/ML; Supabase local limpio |
| Playwright local, 2026-11-28 | 6 casos controlados y 1 recorrido real aprobados | Cotización, aprobación, pagos, proyecto, historiales, teclado, Axe y responsive; recorrido real hasta instalación y saldo cero |
| Playwright contra Cloudflare, 2026-11-28 | 3 casos aprobados | Catálogo, detalle, estimación real y protección del portal sin sesión; sin escrituras |
| PostgreSQL/Supabase, 2026-11-28 | 77 comprobaciones pgTAP aprobadas | Cuatro suites locales, incluidos gastos, con migraciones y seed desde cero; evidencia publicada previa de 68 comprobaciones el 2026-11-21 |
| API publicada, 2026-11-28 | 300 solicitudes medidas, 0 errores | 50 secuenciales y 50 con tres trabajadores por ruta; primeras solicitudes separadas |
| ML local, 2026-11-28 | 120 muestras calientes y 2 primeras solicitudes, 0 errores | Versiones y predicciones persistidas; acceso restringido, fallback y ausencia de cambios en pedidos/pagos comprobados |

En la muestra pública ampliada, el P95 secuencial fue **848,623 ms** para catálogo, **633,585 ms** para detalle y **1091,019 ms** para estimación. Con tres trabajadores fue **1479,572**, **616,697** y **612,404 ms**, respectivamente. Incluye cliente, red, Render y PostgreSQL. El catálogo supera la referencia de 700 ms; se registró una acción de mejora. La variación entre escenarios no demuestra una mejora causal ni acredita capacidad de producción.

En ML local, el P95 secuencial fue **294,890 ms** para días de fabricación y **204,388 ms** para riesgo de retraso. Con tres trabajadores fue **863,653** y **794,262 ms**. Incluye JWT, FastAPI TestClient, inferencia y persistencia; no mide exclusivamente el modelo ni el despliegue público. El método completo, P50 y acciones están en [`frontend/quality/PERFORMANCE_BASELINE.md`](../frontend/quality/PERFORMANCE_BASELINE.md).

El dataset sintético contiene **500 pedidos** con semilla 2026 y separación **350/75/75** para entrenamiento, validación y prueba. En el conjunto de prueba, la regresión activa obtuvo MAE **0,9227 días** y R² **0,89811**; la clasificación activa obtuvo F1 **0,57143** y ROC-AUC **0,70069**. Son métricas calculadas por el pipeline y registradas en [`backend/artifacts/ml/manifest.json`](../backend/artifacts/ml/manifest.json), etiquetadas **Datos de prueba**. No demuestran precisión comercial con pedidos reales. Quedan las pruebas con 5–8 usuarios, SUS, inferencia desplegada y arranque en frío público.

## Guion de demostración

1. Abrir la [web pública](https://muebleria-ivan.pages.dev), entrar al catálogo y mostrar un producto con imagen y precio de referencia.
2. Abrir el cotizador, cambiar medidas o material y explicar que FastAPI calcula la estimación. Enviar una cotización con contacto ficticio solo durante el smoke test integral autorizado.
3. Iniciar sesión con una cuenta administrativa de demo; localizar la cotización, aprobarla y convertirla en pedido con dirección de prueba.
4. Registrar el anticipo ficticio, avanzar producción, mostrar el historial y completar el saldo antes de instalar.
5. Mostrar Hill Climbing y A* en administración. Comparar la solución inicial y la sugerencia, dejando claro que no aplican cambios automáticamente.
6. Mostrar modelos, predicción y métricas etiquetadas **Datos de prueba**. Explicar la línea base y el fallback si falta un artefacto.
7. Abrir [Swagger](https://muebleria-ivan.onrender.com/docs), el [seguimiento](SEGUIMIENTO.md) y el pipeline de CI para señalar contrato, pruebas y despliegue.
8. Cerrar con límites observados: falta validar el recorrido autenticado y vouchers Cloudinary en la demo pública, mejorar la latencia observada, medir inferencia desplegada/arranque en frío y completar usuarios, SUS y ensayo.

Las contraseñas de las cuentas demo se gestionan fuera del repositorio. Antes de presentar, ejecutar el recorrido completo con datos ficticios y guardar capturas o video de respaldo sin datos personales. El protocolo de participantes está en [`PROTOCOLO_PRUEBA_USUARIO.md`](PROTOCOLO_PRUEBA_USUARIO.md).

## Respaldo y correcciones del bloque local

`output/phase7-local-workflow/` conserva cuatro PNG (cotización, proyecto, instalación y portal), más `cliente-local.webm` y `administracion-local.webm`. Las identidades son ficticias y los servicios locales son reales. El recorrido exige dirección, medidas y producto correctos, pagos registrados, instalación, saldo cero y ocho eventos. Se reproduce con `./frontend/quality/verify-local.ps1` sobre Supabase local limpio. Christian autorizó versionar estas evidencias y los reportes JSON; el inventario está en [`output/README.md`](../output/README.md). Los duplicados y temporales se conservan locales. El respaldo no sustituye el ensayo o el smoke autenticado público.

La integración detectó y corrigió dos fallos: snapshots antiguos del seed que rompían la lista de cotizaciones y un detalle administrativo sin datos de proyecto. La migración nueva repara únicamente tres fixtures y conserva importes, pedidos y pagos. La ampliación de lectura de pedidos expone el snapshot inmutable, incluidos varios artículos y la dirección guardada; conserva la autorización existente. Backend y contrato requieren revisión de Dexter e integración antes de desplegar esta ampliación.

Al integrar el libro financiero de main se validaron gastos reales locales, reintentos, reversión y totales por cinco periodos contra SQL independiente. Se corrigió el rechazo de gastos causado por guardar `None` como JSON `null` en auditoría: los campos opcionales ahora usan nulo SQL. La migración de reparación del seed recibió un identificador único para conservar también la migración de gastos. Esta evidencia cierra la validación técnica local de Fase 9; no certifica el entorno publicado.
