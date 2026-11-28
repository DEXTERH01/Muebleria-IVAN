# Ruta: ingresos, análisis IA y datos operativos

## Objetivo

Ordenar la administración financiera y el análisis predictivo para que cada pantalla tenga una función clara, y preparar un entorno con tres meses de actividad ficticia coherente que permita recorrer el sistema como una mueblería en operación.

Las capturas compartidas son referencias del estado visual actual, no especificaciones técnicas. Esta ruta toma como requisitos la solicitud del usuario y las reglas de `PLAN_MAESTRO.md`, `BASE_DATOS.md` y `AGENTS.md`.

## Estado observado

- **Ingresos** ya resume pagos registrados con filtros diario, semanal y mensual, método de pago y evolución de cobros. Le faltan periodos anual/personalizado, comparación de periodos y registro de costos/gastos para calcular utilidad.
- **Análisis IA** muestra demanda mensual de pedidos y riesgo. La proyección mostrada en la captura es una tendencia lineal de pedidos y debe identificarse como tal, separada del pronóstico de dinero.
- **Ingresos** ya incluye un comparador de seis métodos de pronóstico de cobros, bajo demanda. Debe ser el lugar para responder “¿cuánto se cobró y cuánto se podría cobrar?”, no duplicarse como otra proyección de demanda.
- La aplicación ya persiste catálogo, cotizaciones, pedidos, producción y pagos en PostgreSQL/Supabase. El seed reproducible actual es pequeño y el proyecto remoto se denomina de demo; no son la misma cosa.
- Los modelos supervisados existentes sirven días de producción y riesgo de retraso. Los artefactos ML existentes usan datos sintéticos de entrenamiento y deben conservar la etiqueta **Datos de prueba**.

## Resultado del inventario F0 · 2026-11-28

- El proyecto Supabase de Mueblería Iván es `MuebleriaIvan` (`uyntocgzizflkpdlhtgp`), estado `ACTIVE_HEALTHY`, PostgreSQL 17.12. El nombre del proyecto no contiene “demo”; el backend contempla un entorno `demo` y la URL pública está enlazada a este proyecto. No se confirmó aquí la configuración activa de Render/Cloudflare.
- La base tiene 52 productos, 50 clientes, 125 cotizaciones, 75 pedidos, 75 artículos de pedido, 486 eventos de estado, 297 tareas de producción, 58 entregas y 123 filas de pagos. Los pedidos abarcan 2026-01-07 a 2026-11-22 y pagos 2026-01-08 a 2026-11-23; no son un escenario limitado a tres meses.
- Hay 121 pagos PEN registrados no reversos por S/ 64,483.50, una fila de reversa registrada por S/ 900.00 y una fila original anulada por S/ 900.00. Los pedidos actuales incluyen 47 instalados, cinco cancelados y 23 en otros estados. Son conteos agregados; no se leyeron nombres ni contactos.
- El origen de los datos existentes no está marcado por fila, así que no se puede afirmar que todos sean sintéticos ni convertirlos en datos operativos reales. No se debe etiquetar o borrar este conjunto sin verificar su procedencia y acordar respaldo/retención.
- El esquema actual no contiene libro de gastos ni campo general de origen de datos. `app.payments` sí conserva pagos y reversas append-only. El endpoint de pronóstico de cobros existe; `/analytics/overview` y `/analytics/ml/models` siguen en HTTP 501.

### Contrato financiero acordado para diseño

- **Cobros del periodo**: suma de `payments.amount_minor` en PEN, `status=recorded`, `reverses_payment_id IS NULL`, usando la fecha comercial `paymentDate` (fecha calendario que el usuario registró; se persiste como medianoche UTC y la UI filtra ese día sin conversión de zona). No es el total contratado de los pedidos.
- **Gastos pagados del periodo**: suma de asientos de gastos marcados pagados, por su fecha de pago, excluyendo reversados. El libro mínimo se propone para compra de materiales, mano de obra, alquiler/servicios, transporte/entrega, mantenimiento y otros; cada asiento requiere fecha, categoría, descripción, importe PEN en céntimos, estado, actor y referencia opcional, con reversión auditada.
- **Resultado neto de caja**: cobros registrados menos gastos pagados del mismo periodo. La interfaz lo llamará “Resultado neto de caja”, no utilidad contable; el alcance actual no incluye inventario, devengo, impuestos ni costo de ventas completo.
- **Periodos**: día local Lima; semana desde lunes hasta la fecha de corte; mes desde el primer día hasta la fecha de corte; año desde el 1 de enero hasta la fecha de corte; rango personalizado inclusivo. Comparar contra el periodo inmediatamente anterior de la misma duración cuando el usuario lo active. Los días sin movimientos suman cero. En API, recibir fechas civiles `YYYY-MM-DD` explícitas evita diferencias de zona horaria.

F0 queda completo para inventario, reglas de indicadores y contratos existentes. La copia restaurable se exigirá antes de la F4 (cambio/retiro remoto), no para comenzar una migración aditiva en el proyecto actual. La instancia remota permanece intacta.

## Experiencia objetivo

### Ingresos · control financiero

Panel administrativo/dueño con filtros **Día, Semana, Mes, Año y Rango personalizado**, fecha de corte y comparación opcional con el periodo anterior. Mostrar cobros registrados, número de operaciones, ticket medio, anulaciones/reversiones excluidas y desglose por método. En cuanto existan gastos registrados, mostrar egresos y utilidad neta con una definición explícita; si faltan gastos, decir “Utilidad no disponible: registra gastos”.

El CTA **Analizar pronóstico de cobros** ejecutará el endpoint ya existente `/api/v1/analytics/income-forecast`, mostrará periodo, historial usado, modelo seleccionado, candidatos comparados, error de validación y etiqueta del origen de datos. Deberá indicar que proyecta cobros, no ventas contratadas ni utilidad, y que no altera pagos.

### Análisis IA · análisis consultivo

Renombrar el encabezado de menú a **Análisis IA** y describir los análisis disponibles en lenguaje de negocio. Separar tarjetas o pestañas:

1. **Demanda de pedidos**: botón “Analizar demanda”; histórico y proyección de pedidos, algoritmo, ventana, cobertura, incertidumbre y origen de datos.
2. **Producción**: estimación de días y modelo/versión activa, MAE y etiqueta de datos.
3. **Riesgo de retraso**: clasificación por pedido con factores legibles y modelo/versión; recomendación humana.
4. **Segmentación de clientes**: K-Means/DBSCAN, objetivo descriptivo, características agregadas y limitaciones.
5. **Optimizaciones**: conservar A* para rutas y Hill Climbing para secuencia del taller bajo la pantalla existente de Optimizaciones, enlazada desde IA pero sin presentarlos como modelos de ML.

No mostrar cifras ficticias manuales ni prometer que los métodos candidatos están activos. Para cada análisis diferenciar **método activo**, **métodos comparados**, **datos de prueba** y **historial operativo**. Cuando una serie sea insuficiente, mostrar el motivo y no simular confianza.

## Ruta de implementación

### F0 · Inventario y contrato

- [x] Confirmar el proyecto Supabase actual y revisar conteos agregados y cobertura temporal sin consultar datos personales.
- [x] Fijar la regla de cobros, reversiones, moneda, fechas comerciales y nombre del indicador neto; detalles arriba.
- [x] Inventariar API: forecast de cobros está implementado; resumen y listado de modelos devuelven 501; no existe API ni tabla de gastos.
- [ ] Revisar configuración activa de despliegue y crear/verificar respaldo restaurable antes de retirar el entorno actual (puerta F4; no bloquea cambios aditivos).

### F1 · Ingresos y gastos

- [x] Extender filtros y agregaciones por día, semana, mes, año hasta fecha de corte y rango; incluir días vacíos como cero y comparar cobros, gastos y resultado neto contra periodo anterior.
- [x] Implementar libro auditable de gastos pagados: fecha, categoría, descripción, céntimos, método/referencia opcional, actor, idempotencia y reversión enlazada.
- [x] Definir resultado neto de caja y documentar límites contables: no equivale a utilidad contable y excluye inventario, impuestos y devengos.
- [x] Implementar API admin de gastos y resumen; generar contrato OpenAPI, tipos frontend y añadir pruebas backend/frontend.
- [x] Mantener el pronóstico de cobros en Ingresos, separado del análisis de demanda.
- [ ] Aplicar y ejecutar pgTAP de la migración en Supabase local; Supabase CLI/runtime local no está disponible en este entorno. No se aplicó ningún cambio al proyecto remoto.

### F2 · Claridad de IA

- [x] Identificar la proyección de pedidos como tendencia lineal heurística, bajo acción “Analizar demanda”, separada del forecast de cobros en Ingresos.
- [x] Consultar el registro real de modelos ML y mostrar objetivo, algoritmo, versión, estado, etiqueta de datos y métrica de prueba disponible.
- [x] Retirar las recomendaciones y estimaciones por categoría codificadas como si fueran resultados; dejar los conteos observados.
- [x] Enlazar los algoritmos de optimización a Optimizaciones y rotular el riesgo visible como heurístico, separado del clasificador ML.
- [x] Mostrar objetivos, algoritmos, estado, dataset y métricas registrados para producción, riesgo ML y segmentación; indicar historial insuficiente para demanda.
- [ ] Habilitar inferencia de producción/riesgo por pedido después de construir un mapeo validado de las variables ML desde registros operativos. El contrato actual pide 13 variables y algunas (complejidad y carga del taller) no existen en el detalle de pedidos; no se deben inventar.

### F3 · Dataset operativo de tres meses

- [x] Inventariar el generador existente: `backend/scripts/bootstrap_demo_history.py` produce una historia determinista de enero a noviembre (48 clientes y 120 cotizaciones), sincroniza mediante `MUEBLERIA_DATABASE_URL` y no carga gastos.
- [x] Crear un perfil separado de exactamente 90 días, incluyendo gastos y origen sintético; `backend/scripts/bootstrap_operational_scenario.py` previsualiza y valida antes de escribir, y exige destino local/aislado explícito. El script histórico existente no se ejecutó ni se modificó para escribir en remoto.
- El escenario debe incluir clientes ficticios, cotizaciones con estados variados, conversiones, pedidos, artículos, etapas/eventos de producción, anticipos y saldos, pagos por fecha/método, algunas reversiones y gastos categorizados.
- Cubrir temporadas y días sin operación, tiempos de taller, entregas, cotizaciones vencidas/rechazadas y cuentas por cobrar; usar soles/céntimos, medidas en milímetros, reglas 50/50 y referencias cruzadas válidas.
- Mantener nombres/contactos/direcciones sintéticos reservados (`.test`), sin vouchers reales, sin credenciales utilizables y sin datos personales. No mezclar el CSV académico de ML con los registros transaccionales.
- Separar los perfiles de ejecución: seed pequeño para pruebas automatizadas; escenario de tres meses para entorno de evaluación; producción futura vacía. Cada registro sintético llevará un indicador/origen auditable y la interfaz lo etiquetará **Datos de prueba**.
- Validar conteos, balances, integridad relacional, repetibilidad, cronología, privacidad y que cobros menos reversiones cuadren con Ingresos. La carga debe ser idempotente y dirigida solo a entorno aislado.

Evidencia F3: semilla y UUID deterministas, ventana 2026-08-31 a 2026-11-28, correos
reservados `.test`, auditoría de origen por entidad, importes PEN en céntimos, medidas en
milímetros, anticipos 50/50, reversiones enlazadas y guardas CLI para `local`/`isolated`.
El modo normal es previsualización; el escenario se aplicó a Supabase tras aprobar los conteos.

Extensión autorizada para evaluación: `backend/scripts/bootstrap_portfolio_history.py` añade
39 semanas previas con 48 clientes, 120 cotizaciones, 72 pedidos, pagos y eventos. Usa alias
Gmail bajo los dos buzones indicados por el responsable, crea identidades Auth de cliente con
contraseñas aleatorias y las vincula con las cotizaciones. El origen permanece marcado como
**Datos de evaluación**; no se recibió ni importó una cartera real. En Supabase quedaron
48/48 perfiles enlazados, 120 cotizaciones de esos clientes y 52 semanas con cobros.

### F4 · Sustitución controlada del entorno “demo”

- [x] Decidir el alcance: conservar el proyecto Supabase, catálogo, Auth, roles, modelos y configuración; retirar únicamente el historial comercial anterior y mantener el escenario `SCENARIO-90D-2026`.
- [x] Aplicar la migración aditiva de gastos, cargar el escenario de tres meses y verificar sus conteos antes de limpiar.
- [x] Ejecutar `backend/scripts/replace_with_operational_scenario.py` con confirmación explícita de base y escenario. La transacción retiró 50 clientes, 126 cotizaciones, 75 pedidos, 123 pagos y sus relaciones anteriores.
- [x] Confirmar el resultado: permanecen 24 clientes, 60 cotizaciones, 36 pedidos, 66 pagos, 32 gastos y 732 auditorías del escenario; no quedan registros comerciales fuera del escenario.
- [x] Mantener URLs y secretos de despliegue porque el proyecto Supabase no cambió. Las cuentas conservadas usan nombres visibles de evaluación y el generador histórico queda bloqueado fuera de bases locales.

La persona responsable decidió que el historial anterior no requería restauración. El escenario
vigente es reconstruible desde migraciones y el generador determinista; no se ejecutó `db reset`
ni se retiró el proyecto Supabase.

### F5 · Aceptación y cierre

- Recorrer con cuentas de cada rol: cobros del día/mes/año, gasto y reversión, utilidad disponible/no disponible, proyección de cobros, demanda, riesgo, producción y aislamiento entre clientes.
- Verificar con datos de prueba etiquetados que los totales de UI coinciden con PostgreSQL/API y que ningún análisis modifica pedidos ni pagos.
- Ejecutar las verificaciones obligatorias del área y actualizar `SEGUIMIENTO.md` solo en las tareas de esta ruta.

## Modelos que deben explicarse en la interfaz

| Análisis | Método/modelos presentes en el código | Qué debe decir la UI |
| --- | --- | --- |
| Días de producción | Regresión lineal, árbol de decisión y Random Forest comparados; se sirve la versión elegida por validación | Días estimados; MAE/R² calculados; datos de prueba mientras aplique |
| Riesgo de retraso | Regresión logística, KNN, SVM y árbol comparados; se sirve el candidato aprobado | Riesgo estimado, F1/ROC-AUC calculados y límites de clasificación |
| Segmentación | K-Means y DBSCAN | Grupos descriptivos, no decisiones sobre clientes |
| Cobros futuros | Último valor, media reciente, regresión lineal, Holt/ETS, ARIMA y Prophet candidatos del endpoint | Mostrar solo candidatos realmente evaluados; indicar validación temporal y modelo seleccionado |
| Demanda | Tendencia lineal visible actualmente; confirmar método del backend antes de rotularlo como ML | Pedidos estimados; no equivale a ingresos ni ventas confirmadas |
| Secuenciación/rutas | Hill Climbing / A* | Algoritmos de optimización, separados de ML y siempre consultivos |

## Responsables y límites

- **Dexter**: coordinación de alcance/documentación, backend de operación, analítica, ML y despliegue según la matriz vigente.
- **Cristian Gonza**: frontend, UX, Supabase/base de datos, catálogo y cotizaciones según la matriz vigente.
- Una sola persona edita cada migración y módulo por tarea. Dexter genera OpenAPI al integrar API; frontend consume contrato generado.
- Esta ruta no autoriza borrar el proyecto remoto ni sustituir variables del despliegue. Esa acción requiere identificar explícitamente el proyecto/destino y completar primero la copia y validación descritas en F4.

## Criterios de salida

1. Ingresos ofrece periodos día/semana/mes/año/rango y distingue cobro, gasto y utilidad sin estimar valores ausentes.
2. Cada vista de IA comunica propósito, método activo, versión, origen de datos y métricas disponibles.
3. Demanda y pronóstico de cobros se entienden como análisis diferentes y se lanzan desde la pantalla apropiada.
4. El escenario de tres meses es reproducible, relacional, auditable, claramente sintético y utilizable sin credenciales reales.
5. La nueva instancia está validada y el respaldo anterior es restaurable antes de retirar el entorno demo.
