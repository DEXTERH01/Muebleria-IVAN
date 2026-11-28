# Frontend de Mueblería Iván

Aplicación React, TypeScript y Vite preparada para desplegarse en Cloudflare Pages.

Cloudflare debe usar `frontend/` como directorio raíz, `npm run build` como comando
de construcción y `dist` como directorio de salida. La versión de Node está fijada
en `.node-version` y `public/_redirects` conserva las rutas de la SPA al abrirlas
directamente.

## Liderazgo

Cristian Gonza lidera este frente, con apoyo de Dexter en tareas acordadas. Leer `../AGENTS.md`, `../docs/PLAN_TRABAJO_PARALELO.md` y `../docs/FRONTEND_ROADMAP.md` antes de modificar esta carpeta.

## Desarrollo

```powershell
cd frontend
npm install
npm run dev
```

Para habilitar inicio de sesión, copia `.env.example` como `.env.local` y completa
la URL de Supabase y su clave `anon` pública. No uses la `service_role` en el frontend.
En Supabase Auth, configura la URL local y `/restablecer-contrasena` como destinos permitidos.

El registro de clientes solicita nombre, correo `@gmail.com` y contraseña. FastAPI crea
una identidad confirmada mediante Supabase Auth y el frontend inicia sesión de inmediato;
la contraseña nunca se guarda en tablas comerciales ni se devuelve en la respuesta. El
portal muestra el nombre y Gmail del perfil activo y ofrece **Cerrar sesión**.

## Recorrido E2E local

La suite E2E usa respuestas de API controladas y una sesión de demostración ficticia; no necesita credenciales de Supabase ni modifica datos. Instala Chromium una vez y ejecuta:

```powershell
npx playwright install chromium
npm run test:e2e
```

Playwright inicia Vite en `http://127.0.0.1:4173` durante la ejecución. La suite cubre el envío de cotización, la aprobación administrativa, accesibilidad de teclado y responsive en 360, 768 y 1440 px.

Para comprobar la demo publicada con el navegador y la API reales, sin crear cotizaciones ni modificar datos, ejecuta:

```powershell
$env:DEPLOYED_BASE_URL = 'https://muebleria-ivan.pages.dev'
npm run test:e2e -- deployed-smoke.spec.ts
```

Esta prueba revisa catálogo, detalle, estimación y redirección del portal sin sesión. Se omite en la suite local cuando `DEPLOYED_BASE_URL` no está definido. Las acciones de administrador, pagos y recuperación de contraseña requieren una validación integral separada con cuentas de demo.

## Verificación

### Pagos y vouchers

El detalle del pedido y el control de pagos permiten registrar importes con céntimos, fecha y referencia, y adjuntar un voucher opcional JPG, PNG, WebP o PDF de hasta 10 MB. El navegador solicita una firma a FastAPI, carga el archivo como privado y confirma el recurso antes de asociar su UUID al pago. La clave de idempotencia y el archivo confirmado se reutilizan al reintentar la misma operación desde el formulario.

Las pruebas de `PaymentModal.test.tsx`, `payment-media.test.ts` y `e2e/payment-voucher.spec.ts` cubren importes inválidos, error de carga, doble envío y reintento, además de accesibilidad y responsive. Usan respuestas controladas; queda validar la carga real en Cloudinary con las cuentas y configuración de demo.

### Historial del pedido y movimientos

El detalle administrativo consulta el historial de etapas desde FastAPI y muestra las notas y horas de Perú. La etapa actual conserva el estado canónico, incluyendo acabado, entrega e instalación. Los movimientos de pago muestran importe, fecha, método, referencia y estado, con paginación de 10 registros. También se pueden consultar desde Control de pagos mediante **Ver movimientos**.

Cada consulta tiene carga, vacío, error y reintento independientes; se actualizan al cambiar la versión o los importes del pedido. El saldo financiero se toma de la API del pedido, sin sumar los movimientos del historial. La prueba `e2e/order-history.spec.ts` cubre navegación protegida, reintento, paginación, accesibilidad y responsive con datos controlados.

### Bloque integral local

Con Python 3.12+, `backend/.venv` preparado y Supabase local migrado y sembrado, ejecuta desde la raíz:

```powershell
./frontend/quality/verify-local.ps1
```

El comando comprueba SQL, frontend, backend, integración de ML y el recorrido real en navegador: inicio de sesión de cliente, envío de cotización, aprobación y conversión por administrador, anticipo, producción, saldo e instalación, con consulta del historial del cliente. Crea cuentas y operaciones ficticias únicamente en Supabase local. No reinicia ni borra la base automáticamente; usa una base desechable preparada con `supabase db reset`.

Para ejecutar solo SQL, integración PostgreSQL/ML, Ruff y el navegador con servicios reales, usa `./frontend/quality/verify-local.ps1 -IntegrationOnly`. Esta variante no ejecuta las pruebas unitarias, el build ni los E2E con respuestas controladas. El comando sin opciones conserva esas comprobaciones. Las pruebas SQL comprueban los recuentos del seed: antes de repetir el bloque completo, vuelve a preparar exclusivamente la base local desechable con `supabase db reset --local`. Los registros auditados de pruebas anteriores no se eliminan automáticamente.

La medición de ambos endpoints ML guarda 30 muestras calientes secuenciales y 30 con tres trabajadores por endpoint; conserva la primera solicitud por separado en `output/phase7-ml-performance.json`. Incluye FastAPI TestClient, JWT y persistencia PostgreSQL; no representa latencia del despliegue público. Las pruebas exigen persistencia versionada, deniegan acceso a visitantes/clientes y comprueban que inferencia y fallback no alteren pedidos ni pagos.

El recorrido autenticado guarda cuatro capturas y dos videos WebM, con identidades locales ficticias, en `output/phase7-local-workflow/`. Son respaldo local de cliente y administración; no prueban el despliegue público ni la carga real en Cloudinary. Estas evidencias y los reportes JSON se versionan por solicitud explícita de Christian; el inventario está en [`output/README.md`](../output/README.md). Los resultados y el método de las mediciones están en [`quality/PERFORMANCE_BASELINE.md`](quality/PERFORMANCE_BASELINE.md).

El detalle administrativo muestra los artículos y la dirección capturados al convertir el pedido. Usa `items` y `deliveryAddress` de la API, incluidos los nombres históricos de material, acabado y accesorios; convierte las medidas de mm a cm para presentarlas y no consulta el catálogo actual para reconstruir el proyecto. La consulta se comparte con el historial, sin pedir todas las cotizaciones ni añadir lecturas por cada fila de la lista de pedidos. Despliega primero el backend con el contrato ampliado para disponer de esos datos.

Para medir las rutas públicas sin crear operaciones, desde la raíz:

```powershell
node frontend/quality/measure-api.mjs --base-url https://muebleria-ivan.onrender.com --samples 50 --concurrency 3 --output output/phase7-public-performance.json
```

En esta estación, Node requiere `--use-system-ca` para usar las autoridades de certificados instaladas. El script limita las muestras a 200 y la concurrencia a cinco, registra errores HTTP/red y termina con código distinto de cero si los detecta.

```powershell
npm run test
npm run build
```

## Límites

- No guardar secretos en variables `VITE_`.
- No consultar tablas comerciales de Supabase directamente.
- No editar manualmente tipos generados desde OpenAPI.
- No incorporar datos hardcodeados nuevos; los existentes se retirarán por fases.

