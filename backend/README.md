# Backend de Mueblería Iván

## Preparación en PowerShell

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

## Desarrollo

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Para activar la Fase 2 configura en `backend/.env` una URL PostgreSQL con el driver `postgresql+psycopg://` y la URL del proyecto Supabase. Usa `backend/.env.example` como plantilla. El endpoint `GET /api/v1/auth/me` exige un JWT de Supabase y lee `app.profiles(user_id, role, active)`; esos nombres de columnas deben coincidir con la migración que implementa Cristian.

El endpoint público `POST /api/v1/auth/register` requiere también
`MUEBLERIA_SUPABASE_SECRET_KEY` en FastAPI. Acepta únicamente un Gmail, nombre y
contraseña, crea la identidad ya confirmada y deja que el trigger de base de datos genere
un perfil `customer` independiente. FastAPI reenvía la contraseña por HTTPS a Supabase
Auth y no la persiste en `app`; el endpoint limita por origen los intentos por
hora mediante `MUEBLERIA_CUSTOMER_REGISTRATION_REQUESTS_PER_HOUR`.

Las cargas firmadas de media requieren `MUEBLERIA_CLOUDINARY_CLOUD_NAME`, `MUEBLERIA_CLOUDINARY_API_KEY` y `MUEBLERIA_CLOUDINARY_API_SECRET`. El secreto solo se usa en el backend. Los tests de integración PostgreSQL se activan con `SUPABASE_TEST_DATABASE_URL` apuntando a una base local migrada y sembrada.

## Asistente Mía con Groq

Mía mantiene sus respuestas deterministas para catálogo, cotizaciones y pedidos, y usa
Groq solo como fallback para preguntas abiertas sobre muebles. Crea una API key en Groq y
configura `MUEBLERIA_GROQ_API_KEY` exclusivamente en `backend/.env` o en Render. Nunca la
expongas como variable `VITE_*` ni la guardes en Git.

El modelo predeterminado es `openai/gpt-oss-20b`. Se puede cambiar con
`MUEBLERIA_GROQ_MODEL`. El endpoint público `POST /api/v1/assistant/chat` limita las
consultas por cliente; si falta la clave, Groq no responde o se agota la cuota, el frontend
continúa usando el bot local basado en reglas.

Para validar una base Supabase publicada sin conservar datos de prueba, configura
`MUEBLERIA_DATABASE_URL` y ejecuta:

```powershell
.\.venv\Scripts\python.exe scripts\run_remote_pgtap.py
```

Las suites SQL administran su propia transacción y terminan con `ROLLBACK`.

Las sesiones SQLAlchemy se cierran al terminar la solicitud. Los servicios que escriban datos deben confirmar explícitamente sus transacciones; esta capa no crea ni modifica tablas. Las migraciones SQL viven en `supabase/migrations/`.

## Cuentas de evaluación por rol

El seed SQL crea perfiles ficticios, pero no cuentas capaces de iniciar sesión. Para crear o
actualizar cuentas reales de Supabase Auth y sincronizar sus roles en app.profiles, ejecuta el
script desde una terminal. Solicita de forma oculta una clave secreta sb_secret_... o la antigua
service_role; nunca uses la clave publishable/anon. También solicita una contraseña común de al
menos ocho caracteres. El script actualiza la contraseña de estas cuentas cada vez que se ejecuta.

Desde la raíz del repositorio, en PowerShell; cuando la solicite, ingresa la clave secreta del
proyecto Supabase y luego la contraseña temporal que usarán todas las cuentas:

~~~powershell
backend\.venv\Scripts\python.exe backend\scripts\bootstrap_demo_accounts.py
~~~

El script lee MUEBLERIA_SUPABASE_URL y MUEBLERIA_DATABASE_URL desde backend/.env, no imprime
la clave ni la contraseña, no las guarda y puede repetirse para reparar perfiles. Crea estas
cuentas con la misma contraseña temporal indicada:

| Correo | Rol |
| --- | --- |
| admin.demo@example.com | Administrador (admin) |
| operador.demo@example.com | Operador (operator) |
| cliente.ana.demo@example.com | Cliente (customer) |
| cliente.luis.demo@example.com | Cliente (customer) |

Los nombres visibles se identifican como cuentas de evaluación. No guardes estas credenciales en
el repositorio ni configures la clave secreta en Cloudflare Pages o Render. Para una exposición
pública, usa una contraseña temporal y cámbiala o elimina las cuentas al terminar.

Si Supabase Auth responde 429 Too Many Requests o no está disponible durante la preparación de
la demo, se puede usar el modo de recuperación con la conexión PostgreSQL configurada. Este modo
crea o actualiza transaccionalmente el usuario, su identidad de correo y el perfil:

~~~powershell
backend\.venv\Scripts\python.exe backend\scripts\bootstrap_demo_accounts.py --database-auth
~~~

## Administrador inicial e invitaciones del equipo

El registro público solo crea clientes. Para dar acceso al equipo sin contraseñas compartidas:

1. Desde Supabase Dashboard, abre **Authentication → Users → Add user → Send invitation** e invita al correo del administrador inicial.
2. La persona acepta la invitación y confirma su correo.
3. Desde una terminal confiable, el responsable del proyecto asigna el rol inicial:

~~~powershell
backend\.venv\Scripts\python.exe backend\scripts\promote_first_admin.py dexterneira.12@gmail.com --full-name "Dexter Peña"
~~~

El comando exige que la cuenta exista y esté confirmada, asigna `admin` y registra el cambio en `app.audit_logs`. Usa `MUEBLERIA_DATABASE_URL` con permisos de propietario solo en la terminal; no la publiques ni configures en el navegador.

Después del despliegue, configura en Render `MUEBLERIA_SUPABASE_SECRET_KEY` con una clave secreta `sb_secret_...` (o `service_role` heredada) y `MUEBLERIA_SUPABASE_INVITE_REDIRECT_URL` con la URL pública `/restablecer-contrasena`. Añade esa URL a la lista de redirecciones permitidas en Supabase Auth. La clave se usa exclusivamente en FastAPI y nunca se configura como `VITE_*`.

En el panel administrativo, abre **Equipo**, registra el nombre y correo personal de cada integrante y asigna el menor rol que necesite: `operator` para operar pedidos y taller, `admin` para gestionar catálogo, cotizaciones y accesos, o `customer` para probar la experiencia de cliente. Supabase envía un enlace individual; cada persona elige su propia contraseña. Los cambios de rol quedan auditados.

Para probar cotizaciones y pedidos sin mezclar datos comerciales, emplea contactos, direcciones y pagos ficticios identificados como prueba. Las cuatro cuentas demo existentes siguen separadas y el script demo no es necesario para invitar al equipo.

## Escenario operativo sintético de 90 días

`scripts/bootstrap_operational_scenario.py` genera un escenario determinista de exactamente
90 días para evaluación: clientes y direcciones `.test`, cotizaciones variadas, pedidos,
producción, entregas, anticipos/saldos, reversiones de pagos y gastos categorizados. Todos los
registros quedan vinculados a `SCENARIO-90D-2026` mediante auditoría y se rotulan **Datos de
prueba**. No crea cuentas, vouchers ni credenciales.

El modo predeterminado solo consulta el catálogo, valida relaciones/balances y muestra conteos;
no escribe:

```powershell
.\.venv\Scripts\python.exe scripts\bootstrap_operational_scenario.py --preview
```

La escritura exige un destino explícito y es idempotente. Para Supabase local:

```powershell
.\.venv\Scripts\python.exe scripts\bootstrap_operational_scenario.py --apply --target local
```

Para otra base aislada se exige además confirmar su nombre exacto:

```powershell
.\.venv\Scripts\python.exe scripts\bootstrap_operational_scenario.py --apply --target isolated --confirm-database nombre_base
```

La base debe tener todas las migraciones, incluida `app.expenses`, y un catálogo activo. El
seed SQL pequeño permanece para desarrollo/pruebas; este escenario es solo de evaluación y una
instancia futura de producción debe iniciarse vacía. No ejecutar el generador histórico antiguo
contra una URL remota compartida.

## Historial ampliado de evaluación

Para ampliar el pronóstico a un año, `scripts/bootstrap_portfolio_history.py` carga 39 semanas
anteriores al escenario reciente. Usa clientes ficticios, artículos reales del catálogo y los
Gmail base que autorice el responsable. Los clientes usan alias `+clienteNNN`, y cada alias es
una identidad customer de Supabase Auth vinculada a sus cotizaciones. Las contraseñas se generan
aleatoriamente y se establecen desde el flujo **Olvidé mi contraseña**; no se guardan en el repo.

Previsualiza con los Gmail autorizados:

```powershell
.\.venv\Scripts\python.exe scripts\bootstrap_portfolio_history.py --preview --gmail-base cuenta1@gmail.com --gmail-base cuenta2@gmail.com
```

Para escribir, añade `--apply --target isolated --confirm-database postgres`. Las direcciones
alias entregan mensajes al buzón Gmail base y las filas quedan identificadas como datos de
evaluación. No representa una importación de una cartera real.

Para retirar el historial anterior y conservar únicamente este escenario, primero revisa los
conteos:

```powershell
.\.venv\Scripts\python.exe scripts\replace_with_operational_scenario.py --preview
```

La limpieza remota exige confirmar la base y el código del escenario:

```powershell
.\.venv\Scripts\python.exe scripts\replace_with_operational_scenario.py --apply --target isolated --confirm-database postgres --confirm-scenario SCENARIO-90D-2026
```

La operación es transaccional. Conserva catálogo, materiales, modelos, usuarios, roles y
configuración; retira clientes, cotizaciones, pedidos, pagos, archivos privados y analítica del
historial anterior. El generador histórico legado queda bloqueado para bases no locales.

## Machine learning con datos de prueba

### Pronósticos de cobros para el administrador

`GET /api/v1/analytics/income-forecast` compara último valor, promedio de cuatro
semanas, regresión lineal, Holt amortiguado, ARIMA(1,1,0) y Prophet. Usa cobros PEN
registrados, excluye anulaciones y reversiones y conserva la fecha de pago UTC
almacenada por el formulario. La fecha actual se determina en Lima.

Se omiten la primera semana potencialmente parcial y la semana actual; se rellenan
con cero las semanas intermedias sin cobros. Se conservan hasta 104 semanas.
El mínimo operativo es 30 semanas completas y ocho con cobros: no garantiza
representatividad estadística. Tres cortes cronológicos reservan cuatro semanas
cada uno; el modelo avanzado se elige solo si reduce el MAE al menos un 5% frente
a la mejor referencia. Prophet desactiva estacionalidades por falta de evidencia
de ciclos; no usa regresores externos ni intervalos de confianza.

Los resultados son consultivos, calculados a demanda, con una caché de ocho
historias por proceso y un cálculo simultáneo por proceso. No hay artefactos
persistidos ni cambios de pedidos/pagos. Las dependencias se instalan con el
comando habitual `pip install -e ".[dev]"`. Un modelo que no pueda ajustarse se
marca no disponible; no se inventa su error. La interfaz distingue explícitamente
datos de demostración y posibles registros de prueba. No estima utilidad neta.

La respuesta incluye la proyección de cada modelo disponible. En Ingresos se puede elegir
cuál mostrar, mientras la parte superior conserva el modelo con menor MAE en las tres
validaciones temporales. La proyección inicia con el modelo de menor error entre aquellos
que varían semana a semana, cuando existe uno; así se conserva visible la referencia más
precisa sin ocultar una proyección distinta. El promedio de cuatro semanas repite su valor
por definición; los otros métodos también pueden estimar estabilidad si el historial no
muestra una tendencia clara.

El entrenamiento se ejecuta fuera de las solicitudes web. Para reproducir los 500 pedidos sintéticos, comparar los modelos, generar los artefactos versionados y registrar sus métricas en Supabase:

```powershell
.\.venv\Scripts\python.exe scripts\generate_ml_dataset.py
.\.venv\Scripts\python.exe scripts\train_ml.py
.\.venv\Scripts\python.exe scripts\register_ml_models.py
```

El manifiesto en `artifacts/ml/manifest.json` contiene hashes SHA-256, columnas, separación 70/15/15 y métricas calculadas. La regresión, clasificación y segmentación son consultivas; sus respuestas se etiquetan `Datos de prueba` y nunca modifican pedidos ni precios.

Servicios locales:

- API: `http://127.0.0.1:8000`
- Salud: `http://127.0.0.1:8000/health`
- Swagger: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

## Verificación

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
```

Para ejecutar la integración completa de la Fase 4 contra el entorno local de
Supabase, primero aplica migraciones y seed con `supabase db reset`. Después
carga los datos locales sin imprimir las claves y ejecuta la prueba:

```powershell
$supabaseLocal = supabase status -o json | ConvertFrom-Json
$env:SUPABASE_TEST_DATABASE_URL = $supabaseLocal.DB_URL -replace '^postgresql://', 'postgresql+psycopg://'
$env:SUPABASE_TEST_URL = $supabaseLocal.API_URL
$env:SUPABASE_TEST_PUBLISHABLE_KEY = $supabaseLocal.PUBLISHABLE_KEY
.\.venv\Scripts\python.exe -m pytest tests\integration\test_phase4_workflow_postgres.py
```

La prueba crea usuarios y registros únicos en el entorno local. Como auditoría,
historial y pagos son inmutables, usa `supabase db reset` para limpiar esos datos
de prueba cuando termines.

## Actualizar el contrato del frontend

Después de modificar rutas o esquemas, desde la raíz del repositorio:

```powershell
backend\.venv\Scripts\python.exe backend\scripts\export_openapi.py --output contracts\openapi.json
```

El archivo generado `contracts/openapi.json` debe incluirse en el mismo commit que el cambio de API.
