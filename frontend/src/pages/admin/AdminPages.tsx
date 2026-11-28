import { useEffect, useMemo, useState } from 'react';
import { AdminLayout, navigate } from '../../components/layout';
import { Button, Modal, Pagination, PaymentBadge, StatCard, StatusBadge } from '../../components/ui';
import type { Customer, Order, OrderStatus } from '../../types';
import type { PaymentHandler } from '../../api/modules/orders';
import { PaymentModal } from './PaymentModal';
import { OrderActivityPanel, PaymentHistory, orderStageName } from './OrderActivityPanel';
export { PaymentModal } from './PaymentModal';
import { usePagination } from '../../hooks/usePagination';
import { date, money, statusSteps } from '../../utils/format';
import { useAuth } from '../../auth/AuthProvider';
import { getDemandForecast } from '../../utils/analytics';
const dashboardWidgets = [
  { id: 'metrics', label: 'Indicadores comerciales' },
  { id: 'sales', label: 'Ingresos y ventas' },
  { id: 'recent', label: 'Pedidos recientes' },
  { id: 'production', label: 'Producción' },
  { id: 'forecast', label: 'Proyección de demanda' },
] as const;
type DashboardWidget = typeof dashboardWidgets[number]['id'];
const dashboardPreferenceKey = 'muebleria.dashboard.widgets.v1';
function loadDashboardWidgets(): DashboardWidget[] {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(dashboardPreferenceKey) ?? 'null');
    if (Array.isArray(saved)) return dashboardWidgets.map(({id})=>id).filter(id=>saved.includes(id));
  } catch { /* Use the default panel arrangement. */ }
  return dashboardWidgets.map(({id})=>id);
}
export function Dashboard({orders}:{orders:Order[]}){
  const auth=useAuth();
  const [visible,setVisible]=useState<DashboardWidget[]>(loadDashboardWidgets);
  const [customizing,setCustomizing]=useState(false);
  const active=orders.filter(o=>o.status!=='instalado').length;
  const due=orders.filter(o=>o.status==='listo').length;
  const pending=orders.reduce((sum,o)=>sum+o.remainingBalance,0);
  const now=new Date();
  const currentMonth=`${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,'0')}`;
  const monthlyOrders=orders.filter(o=>o.createdAt.startsWith(currentMonth));
  const monthlySales=monthlyOrders.reduce((sum,o)=>sum+o.total,0);
  const received=monthlyOrders.reduce((sum,o)=>sum+o.advancePaid,0);
  const forecast=getDemandForecast(30,orders);
  const projected=forecast[forecast.length-1]?.value??0;
  const maxForecast=Math.max(1,...forecast.map(point=>point.value));
  const name=auth?.profile?.fullName?.split(' ')[0]??'equipo';
  const toggleWidget=(id:DashboardWidget)=>setVisible(current=>{
    const next=current.includes(id)?current.filter(item=>item!==id):[...current,id];
    localStorage.setItem(dashboardPreferenceKey,JSON.stringify(next));
    return next;
  });
  return <AdminLayout title={`Hola, ${name}`} subtitle="RESUMEN GENERAL"><div className="dashboard dashboard-custom">
    <div className="dashboard-toolbar"><button className="dashboard-customize-button" onClick={()=>setCustomizing(value=>!value)} aria-expanded={customizing}>{customizing?'Guardar vista':'⚙ Personalizar paneles'}</button></div>
    {customizing&&<section className="dashboard-customizer" aria-label="Personalizar paneles"><strong>Mostrar en mi resumen</strong>{dashboardWidgets.map(widget=><label key={widget.id}><input type="checkbox" checked={visible.includes(widget.id)} onChange={()=>toggleWidget(widget.id)}/>{widget.label}</label>)}</section>}
    {visible.includes('metrics')&&<section className="stats-grid"><StatCard icon="▦" label="Pedidos activos" value={String(active)}/><StatCard icon="◴" label="Por entregar" value={String(due)} tone="amber"/><StatCard icon="S/" label="Saldo pendiente" value={money(pending)} tone="red"/><StatCard icon="↗" label="Pedidos del mes" value={String(monthlyOrders.length)} tone="green"/></section>}
    {visible.includes('sales')&&<section className="dashboard-financial"><article className="admin-card"><small>VENTAS CONFIRMADAS ESTE MES</small><strong>{money(monthlySales)}</strong><span>Valor total de pedidos registrados</span></article><article className="admin-card"><small>COBRADO DE PEDIDOS DEL MES</small><strong>{money(received)}</strong><span>Pagos registrados en esos pedidos</span></article></section>}
    <section className="dash-grid">
      {visible.includes('recent')&&<article className="admin-card recent"><div className="card-title"><div><h2>Pedidos recientes</h2><p>Últimos pedidos de la API.</p></div><button className="text-button" onClick={()=>navigate('/admin/pedidos')}>Ver todos →</button></div><OrdersTable orders={orders.slice(0,5)}/></article>}
      {visible.includes('production')&&<article className="admin-card production"><div className="card-title"><div><h2>Resumen de producción</h2><p>Distribución actual por etapa.</p></div></div>{statusSteps.map(status=><div className="production-row" key={status}><StatusBadge status={status}/><span>{orders.filter(o=>o.status===status).length} pedidos</span></div>)}</article>}
    </section>
    {visible.includes('forecast')&&<section className="admin-card dashboard-forecast"><div className="card-title"><div><h2>Demanda estimada</h2><p>Proyección lineal de pedidos basada en hasta seis meses del historial.</p></div><button className="text-button" onClick={()=>navigate('/admin/analitica')}>Ver análisis →</button></div><div className="dashboard-bars" role="img" aria-label={`Proyección consultiva: ${projected} pedidos para el próximo mes`}>{forecast.map(point=><div key={`${point.label}-${point.projected?'future':'past'}`} className={point.projected?'projected':''}><span>{point.value}</span><i style={{height:`${Math.max(8,point.value/maxForecast*96)}px`}}/><small>{point.label}</small></div>)}</div><small className="forecast-disclaimer">Estimación orientativa, no es una predicción de ingresos ni sustituye el registro real.</small></section>}
    <section className="tip"><span>✦</span><p><b>Revisa los cobros pendientes.</b> Los indicadores se calculan con los pedidos y pagos disponibles para tu cuenta.</p><Button variant="ghost" onClick={()=>navigate('/admin/pagos')}>Ver pagos →</Button></section>
  </div></AdminLayout>}
export function OrdersTable({orders}:{orders:Order[]}){return <div className="table-wrap"><table><thead><tr><th>Código</th><th>Cliente</th><th>Proyecto</th><th>Entrega</th><th>Estado</th><th>Pago</th><th></th></tr></thead><tbody>{orders.map(o=><tr key={o.id}><td><b>{o.id}</b></td><td>{o.customerName}</td><td>{o.productType}</td><td>{date(o.deliveryDate)}</td><td><StatusBadge status={o.status}/></td><td><PaymentBadge status={o.paymentStatus}/></td><td><button className="arrow-link" onClick={()=>navigate(`/admin/pedido/${o.id}`)}>→</button></td></tr>)}</tbody></table></div>}
export function OrdersPage({orders}:{orders:Order[]}){const [query,setQuery]=useState('');const list=orders.filter(o=>`${o.id} ${o.customerName} ${o.productType}`.toLowerCase().includes(query.toLowerCase()));const {page,pageItems,setPage,totalPages}=usePagination(list,12);useEffect(()=>setPage(1),[query,setPage]);return <AdminLayout title="Pedidos" subtitle="GESTIÓN DE PEDIDOS"><div className="page-actions"><label className="search"><span>⌕</span><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Buscar por cliente o pedido..."/></label><Button onClick={()=>navigate('/cotizador')}>+ Nuevo pedido</Button></div><article className="admin-card"><div className="card-title"><div><h2>Todos los pedidos</h2><p>{list.length} proyectos registrados</p></div></div><OrdersTable orders={pageItems}/><Pagination page={page} totalPages={totalPages} totalItems={list.length} onPageChange={setPage} label="pedidos"/></article></AdminLayout>}
const columns:OrderStatus[]=['material-pendiente','corte','armado','listo','instalado'];
export function KanbanPage({orders,onMove,showToast}:{orders:Order[];onMove:(id:string,status:OrderStatus)=>void;showToast:(message:string)=>void}){const {page,pageItems,setPage,totalPages}=usePagination(orders,25);const move=(order:Order,direction:number)=>{const i=columns.indexOf(order.status);const target=columns[i+direction];if(target){onMove(order.id,target);showToast('Pedido actualizado correctamente.')}};return <AdminLayout title="Producción" subtitle="TABLERO DE PRODUCCIÓN"><div className="kanban-intro"><p>Mueve los proyectos según su avance para tener una vista clara del taller.</p><span>{orders.filter(o=>o.status!=='instalado').length} proyectos activos</span></div><div className="kanban">{columns.map(status=><section className="kanban-column" key={status}><header><StatusBadge status={status}/><b>{orders.filter(o=>o.status===status).length}</b></header><div>{pageItems.filter(o=>o.status===status).map(order=><article className="order-card" key={order.id}><div className="order-card-top"><b>{order.id}</b><PaymentBadge status={order.paymentStatus}/></div><h3>{order.customerName}</h3><p>{order.productType}</p><div className="order-card-meta"><span>◷ {date(order.deliveryDate)}</span><b>{money(order.total)}</b></div>{order.status==='listo'&&order.remainingBalance>0&&<div className="card-alert">⚠ Saldo: {money(order.remainingBalance)}</div>}<div className="move-actions"><button onClick={()=>move(order,-1)} disabled={status==='material-pendiente'}>← Anterior</button><button onClick={()=>move(order,1)} disabled={status==='instalado'}>Siguiente →</button></div></article>)}</div></section>)}</div><Pagination page={page} totalPages={totalPages} totalItems={orders.length} onPageChange={setPage} label="pedidos de producción"/></AdminLayout>}
export function OrderDetail({order,customer,onMove,onPayment}:{order:Order;customer?:Customer;onMove:(id:string,status:OrderStatus)=>void;onPayment:PaymentHandler}){const [payment,setPayment]=useState(false);const idx=columns.indexOf(order.status);return <AdminLayout title={order.id} subtitle="DETALLE DEL PEDIDO"><button className="breadcrumb" onClick={()=>navigate('/admin/pedidos')}>← Volver a pedidos</button>{order.status==='listo'&&order.remainingBalance>0&&<div className="balance-alert"><span>⚠</span><div><b>ATENCIÓN</b><p>Este pedido tiene {money(order.remainingBalance)} pendientes de cobro.</p></div><Button onClick={()=>setPayment(true)}>Registrar pago</Button></div>}<div className="order-header"><div><h2>{order.productType}</h2><p>{order.customerName} · Entrega {date(order.deliveryDate)}</p></div><span className={`badge status-${order.status} order-stage-${order.apiStatus}`}>{orderStageName(order.apiStatus)}</span></div><div className="detail-admin-grid"><section className="admin-card"><h2>Cliente</h2><dl className="info-list"><div><dt>Nombre</dt><dd>{order.customerName}</dd></div><div><dt>Teléfono</dt><dd>{customer?.phone??'—'}</dd></div><div><dt>Dirección</dt><dd>{customer?.address??'—'}</dd></div></dl></section><section className="admin-card production-detail"><h2>Estado de producción</h2><p className="contact-help">Consulta las etapas y sus fechas en el historial del pedido.</p><div className="move-order"><Button onClick={()=>idx<4&&onMove(order.id,columns[idx+1])} disabled={idx===4}>Siguiente etapa →</Button></div></section><section className="admin-card finance"><h2>Resumen financiero</h2><div><p>Total <b>{money(order.total)}</b></p><p>Anticipo requerido <b>{money((order.depositRequiredMinor??Math.ceil(order.total*50))/100)}</b></p><p>Total pagado <b className="green-text">{money(order.advancePaid)}</b></p><p className="remaining">Saldo pendiente <b>{money(order.remainingBalance)}</b></p></div><PaymentBadge status={order.paymentStatus}/>{order.remainingBalance>0&&<Button onClick={()=>setPayment(true)}>Registrar pago</Button>}</section></div><OrderActivityPanel orderId={order.apiId} refreshKey={`${order.version}:${order.advancePaid}:${order.remainingBalance}`}/>{payment&&<PaymentModal open order={order} onClose={()=>setPayment(false)} onSave={(input,key)=>onPayment(order.id,input,key)}/>}</AdminLayout>}
export function PaymentsPage({orders,onPayment,showToast}:{orders:Order[];onPayment:PaymentHandler;showToast:(m:string)=>void}){const [filter,setFilter]=useState('Todos');const [selected,setSelected]=useState<Order|null>(null);const [historyOrder,setHistoryOrder]=useState<Order|null>(null);const list=useMemo(()=>orders.filter(o=>filter==='Todos'||(filter==='Anticipo pendiente'&&o.paymentStatus==='pendiente')||(filter==='Saldo pendiente'&&o.paymentStatus==='anticipo-pagado')||(filter==='Pagados'&&o.paymentStatus==='pagado')),[orders,filter]);const {page,pageItems,setPage,totalPages}=usePagination(list,12);useEffect(()=>setPage(1),[filter,setPage]);return <AdminLayout title="Control de pagos" subtitle="SEGUIMIENTO 50 / 50"><div className="payment-summary"><StatCard icon="S/" label="Por cobrar" value={money(orders.reduce((n,o)=>n+o.remainingBalance,0))} tone="red"/><StatCard icon="✓" label="Pagos completos" value={String(orders.filter(o=>o.paymentStatus==='pagado').length)} tone="green"/></div><div className="filters payment-filters">{['Todos','Anticipo pendiente','Saldo pendiente','Pagados'].map(f=><button key={f} onClick={()=>setFilter(f)} className={filter===f?'selected':''}>{f}</button>)}</div><article className="admin-card"><OrdersPaymentTable orders={pageItems} onPay={setSelected} onHistory={setHistoryOrder}/><Pagination page={page} totalPages={totalPages} totalItems={list.length} onPageChange={setPage} label="pedidos"/></article>{selected&&<PaymentModal open={true} order={selected} onClose={()=>setSelected(null)} onSave={(input,key)=>onPayment(selected.id,input,key).then(()=>showToast('Pago registrado correctamente.'))}/>}<Modal open={!!historyOrder} onClose={()=>setHistoryOrder(null)} title={historyOrder?`Movimientos de ${historyOrder.code}`:'Movimientos de pago'}>{historyOrder&&<PaymentHistory orderId={historyOrder.apiId}/>}</Modal></AdminLayout>}
function OrdersPaymentTable({orders,onPay,onHistory}:{orders:Order[];onPay:(o:Order)=>void;onHistory:(o:Order)=>void}){return <div className="table-wrap"><table><thead><tr><th>Pedido</th><th>Cliente</th><th>Total</th><th>Pagado</th><th>Saldo</th><th>Estado</th><th>Entrega</th><th></th></tr></thead><tbody>{orders.map(o=><tr key={o.id}><td><b>{o.id}</b></td><td>{o.customerName}</td><td>{money(o.total)}</td><td>{money(o.advancePaid)}</td><td className={o.remainingBalance?'red-text':''}>{money(o.remainingBalance)}</td><td><PaymentBadge status={o.paymentStatus}/></td><td>{date(o.deliveryDate)}</td><td>{o.remainingBalance>0&&<button className="text-button" onClick={()=>onPay(o)}>Registrar</button>}<button className="text-button" aria-label={`Ver movimientos de ${o.code}`} onClick={()=>onHistory(o)}>Ver movimientos</button></td></tr>)}</tbody></table></div>}
export function CustomersPage({customers,orders}:{customers:Customer[];orders:Order[]}){
  const [selected,setSelected]=useState<Customer|null>(null);
  const [query,setQuery]=useState('');
  const [activity,setActivity]=useState('all');
  const now=Date.now();
  const customerOrders=useMemo(()=>new Map(customers.map(customer=>[
    customer.id,orders.filter(order=>order.customerId===customer.id),
  ])),[customers,orders]);
  const recentCount=(days:number)=>customers.filter(customer=>(customerOrders.get(customer.id)??[])
    .some(order=>now-new Date(order.createdAt).getTime()<=days*24*60*60*1000
      &&now-new Date(order.createdAt).getTime()>=0)).length;
  const filtered=useMemo(()=>customers.filter(customer=>{
    const customerOrdersList=customerOrders.get(customer.id)??[];
    const due=customerOrdersList.some(order=>order.remainingBalance>0);
    const recentDays=activity==='week'?7:activity==='month'?30:null;
    const hasRecent=recentDays===null||customerOrdersList.some(order=>{
      const age=now-new Date(order.createdAt).getTime();
      return age>=0&&age<=recentDays*24*60*60*1000;
    });
    const matchesActivity=activity==='all'
      ||(activity==='week'&&hasRecent)
      ||(activity==='month'&&hasRecent)
      ||(activity==='orders'&&customerOrdersList.length>0)
      ||(activity==='balance'&&due);
    const matchesQuery=`${customer.name} ${customer.phone} ${customer.address}`.toLocaleLowerCase()
      .includes(query.trim().toLocaleLowerCase());
    return matchesActivity&&matchesQuery;
  }),[activity,customerOrders,customers,now,query]);
  const {page,pageItems,setPage,totalPages}=usePagination(filtered,12);
  useEffect(()=>setPage(1),[activity,query,setPage]);
  return <AdminLayout title="Clientes" subtitle="RELACIÓN CON CLIENTES">
    <section className="stats-grid customer-stats">
      <StatCard icon="♙" label="Clientes registrados" value={String(customers.length)}/>
      <StatCard icon="↗" label="Con pedidos últimos 7 días" value={String(recentCount(7))} tone="green"/>
      <StatCard icon="◷" label="Con pedidos últimos 30 días" value={String(recentCount(30))} tone="amber"/>
      <StatCard icon="S/" label="Con saldo pendiente" value={String(customers.filter(customer=>(customerOrders.get(customer.id)??[]).some(order=>order.remainingBalance>0)).length)} tone="red"/>
    </section>
    <article className="admin-card customer-directory"><div className="card-title"><div><h2>Directorio de clientes</h2><p>Conoce el historial y estado de cada proyecto.</p></div></div>
      <div className="customer-filters">
        <label className="customer-search">Buscar cliente<input type="search" value={query} onChange={event=>setQuery(event.target.value)} placeholder="Nombre, teléfono o dirección"/></label>
        <label>Actividad<select value={activity} onChange={event=>setActivity(event.target.value)}><option value="all">Todos los clientes</option><option value="week">Pedidos últimos 7 días</option><option value="month">Pedidos últimos 30 días</option><option value="orders">Con pedidos</option><option value="balance">Con saldo pendiente</option></select></label>
      </div>
      <div className="table-wrap"><table><thead><tr><th>Cliente</th><th>Teléfono</th><th>Pedidos</th><th>Compras totales</th><th>Saldo pendiente</th><th>Último pedido</th><th></th></tr></thead><tbody>{pageItems.map(c=>{const co=customerOrders.get(c.id)??[];const due=co.reduce((n,o)=>n+o.remainingBalance,0);return <tr key={c.id}><td><b>{c.name}</b></td><td>{c.phone}</td><td>{co.length}</td><td>{money(c.totalPurchases)}</td><td className={due?'red-text':''}>{money(due)}</td><td>{c.lastOrder}</td><td><button className="arrow-link" onClick={()=>setSelected(c)} aria-label={`Ver historial de ${c.name}`}>→</button></td></tr>})}</tbody></table>
        {filtered.length===0&&<p className="customer-empty">No hay clientes que coincidan con los filtros.</p>}
      </div><Pagination page={page} totalPages={totalPages} totalItems={filtered.length} onPageChange={setPage} label="clientes"/></article>
    <Modal open={!!selected} onClose={()=>setSelected(null)} title={selected?.name??''}>{selected&&<div className="customer-modal"><p><b>Teléfono:</b> {selected.phone}</p><p><b>Dirección:</b> {selected.address}</p><h3>Historial de pedidos</h3>{orders.filter(o=>o.customerId===selected.id).map(o=><div className="customer-order" key={o.id}><span><b>{o.id}</b><small>{o.productType}</small></span><span>{money(o.total)}<PaymentBadge status={o.paymentStatus}/></span></div>)}</div>}</Modal>
  </AdminLayout>
}
