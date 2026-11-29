# Manual breve del administrador

Esta guía resume las tareas principales del rol **Administrador** en Mueblería Iván. Inicia sesión con tu cuenta autorizada; cada administrador debe usar su propia cuenta. Los operadores tienen acceso a menos secciones.

También puedes abrir la versión rápida desde el botón **Manual**, arriba a la derecha en el panel administrativo.

## Rutina de trabajo

1. **Resumen** (`/admin`): revisa pedidos activos, próximas entregas, saldos pendientes y movimientos recientes.
2. **Cotizaciones** (`/admin/cotizaciones`): consulta datos y alcance del proyecto. Inicia la revisión, aprueba o rechaza. Una cotización aprobada aún debe convertirse en pedido.
3. **Pedidos y Producción** (`/admin/pedidos`, `/admin/kanban`): busca el pedido y actualiza su etapa conforme avanza el taller. Verifica el anticipo antes de iniciar producción y el saldo antes de entregar.
4. **Pagos** (`/admin/pagos`): registra el importe recibido, fecha y medio de pago. Revisa el historial para confirmar los movimientos. Los pagos no se borran: una corrección se registra mediante reversión.
5. **Clientes** (`/admin/clientes`): busca por nombre o teléfono, filtra por actividad y revisa historial, compras y saldos pendientes.

## Herramientas del administrador

- **Ingresos** (`/admin/ingresos`): selecciona día, semana, mes, año o rango; fija la fecha de corte y compara periodos. Aquí se registran gastos ya pagados y se revierten si hace falta corregirlos. El resultado neto es cobros menos gastos pagados; no equivale a utilidad contable.
- **Catálogo** (`/admin/catalogo`): revisa los productos y agrega imágenes con una descripción accesible. Esta pantalla administra imágenes, no precios.
- **Análisis IA** (`/admin/analitica`): consulta tendencias, pedidos por categoría y evaluación de modelos. Lee la etiqueta de los datos: los resultados marcados **Datos de prueba** son de demostración, no resultados comerciales. Ninguna predicción modifica pedidos o pagos.
- **Optimizaciones** (`/admin/optimizaciones`): prueba rutas de entrega con A* o secuencias del taller con Hill Climbing. Son sugerencias; el sistema no las aplica automáticamente.
- **Equipo** (`/admin/equipo`): invita operadores o administradores, edita nombre y rol, y activa o desactiva accesos. Mantén al menos un administrador activo; no puedes quitarte tu propio acceso desde esta pantalla.

## Antes de cerrar

- Confirma que los importes y fechas de pagos y gastos coincidan con los comprobantes.
- Atiende pedidos con saldo pendiente antes de coordinar la entrega.
- No compartas tu contraseña ni registres como real un indicador marcado **Datos de prueba**.
