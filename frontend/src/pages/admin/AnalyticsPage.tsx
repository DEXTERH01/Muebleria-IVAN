import { useEffect, useMemo, useState } from 'react';
import { AdminLayout, navigate } from '../../components/layout';
import { Button, Pagination, StatusBadge } from '../../components/ui';
import { listMlModels, type MlModel } from '../../api/modules/ml';
import { usePagination } from '../../hooks/usePagination';
import type { Order } from '../../types';
import { categoryDemand, getDemandForecast, getOrderRisk } from '../../utils/analytics';
import { date, money } from '../../utils/format';

export function AnalyticsPage({ orders }: { orders: Order[] }) {
  const [period, setPeriod] = useState<30 | 60 | 90>(60);
  const [analyzed, setAnalyzed] = useState(false);
  const [models, setModels] = useState<MlModel[]>([]);
  const [modelsLoaded, setModelsLoaded] = useState(false);
  const [modelsError, setModelsError] = useState(false);
  useEffect(() => {
    let mounted = true;
    listMlModels().then((data) => { if (mounted) { setModels(data); setModelsLoaded(true); } })
      .catch(() => { if (mounted) { setModelsError(true); setModelsLoaded(true); } });
    return () => { mounted = false; };
  }, []);
  const forecast = useMemo(() => analyzed ? getDemandForecast(period, orders) : [], [analyzed, orders, period]);
  const demand = useMemo(() => categoryDemand(orders), [orders]);
  const risks = useMemo(() => orders
    .filter((order) => order.status !== 'instalado')
    .map((order) => ({ order, risk: getOrderRisk(order) }))
    .sort((a, b) => b.risk.score - a.risk.score), [orders]);
  const { page, pageItems: visibleRisks, setPage, totalPages } = usePagination(risks, 4);
  const maxValue = Math.max(1, ...forecast.map((point) => point.value));
  const projectedOrders = analyzed ? forecast[forecast.length - 1]?.value ?? 0 : null;
  const averageTicket = orders.length
    ? Math.round(orders.reduce((sum, order) => sum + order.total, 0) / orders.length)
    : 0;
  const monthsAnalyzed = new Set(orders.map((order) => order.createdAt.slice(0, 7))).size;

  const modelNames: Record<string, string> = {
    production_days: 'Días de producción', delay_risk: 'Riesgo de retraso', customer_segments: 'Segmentación de clientes',
  };
  const algorithmNames: Record<string, string> = {
    linear_regression: 'Regresión lineal', decision_tree: 'Árbol de decisión', random_forest: 'Random Forest',
    logistic_regression: 'Regresión logística', knn: 'K vecinos (KNN)', svm: 'Máquina de vectores de soporte (SVM)',
    kmeans: 'K-Means', dbscan: 'DBSCAN', rule_fallback: 'Reglas de respaldo',
  };
  const modelObjectives: Record<string, string> = {
    production_days: 'Estima días de producción por pedido.',
    delay_risk: 'Clasifica la probabilidad de retraso por pedido.',
    customer_segments: 'Agrupa clientes por características; no asigna riesgo individual.',
  };
  const metricSummary = (model: MlModel) => {
    const metric = (group: unknown, keys: ReadonlyArray<readonly [string, string]>) => {
      if (!group || typeof group !== 'object') return [];
      const values = group as Record<string, unknown>;
      return keys.flatMap(([key, label]) => typeof values[key] === 'number'
        ? [`${label} ${(values[key] as number).toFixed(2)}`] : []);
    };
    if (model.problem === 'customer_segments') {
      const comparison = model.metrics.comparison;
      if (!comparison || typeof comparison !== 'object') return [];
      return Object.entries(comparison as Record<string, unknown>).flatMap(([algorithm, value]) => {
        if (!value || typeof value !== 'object') return [];
        const quality = metric(value, [['silhouette', 'Silhouette'], ['daviesBouldin', 'Davies-Bouldin']]);
        return quality.length ? [`${algorithmNames[algorithm] ?? algorithm}: ${quality.join(' · ')}`] : [];
      });
    }
    const test = model.metrics.test;
    const keys: ReadonlyArray<readonly [string, string]> = model.problem === 'delay_risk'
      ? [['f1', 'F1'], ['rocAuc', 'ROC-AUC']]
      : [['mae', 'MAE'], ['rmse', 'RMSE']];
    return metric(test, keys);
  };

  return <AdminLayout title="Análisis IA" subtitle="MODELOS Y ANÁLISIS PREDICTIVO">
    <div className="analytics-controls">
      <div><h2>Modelos y proyección de pedidos</h2><p>Consulta los modelos ML registrados y calcula una tendencia orientativa sobre los pedidos.</p></div>
      <div className="period-control" aria-label="Periodo de proyección">{([30, 60, 90] as const).map((value) => <button className={period === value ? 'active' : ''} onClick={() => { setPeriod(value); setAnalyzed(false); }} key={value}>{value} días</button>)}</div>
    </div>

    <section className="ai-metrics">
      <article><span className="metric-icon purple">↗</span><div><small>Tendencia de pedidos</small><strong>{projectedOrders === null ? 'Sin analizar' : `${projectedOrders} pedidos`}</strong><em>Estimación lineal, no es un modelo ML</em></div></article>
      <article><span className="metric-icon amber">!</span><div><small>Revisión heurística</small><strong>{risks.filter((item) => item.risk.level !== 'Bajo').length} pedidos</strong><em>No corresponde al clasificador ML</em></div></article>
      <article><span className="metric-icon green">S/</span><div><small>Ticket promedio</small><strong>{money(averageTicket)}</strong><em>Calculado sobre {orders.length} pedidos</em></div></article>
      <article><span className="metric-icon blue">◎</span><div><small>Cobertura histórica</small><strong>{monthsAnalyzed} meses</strong><em>Datos registrados en pedidos</em></div></article>
    </section>

    <section className="analytics-grid">
      <article className="admin-card forecast-card">
        <div className="card-title"><div><h2>Proyección de demanda</h2><p>Tendencia lineal sobre pedidos mensuales; no usa un modelo ML ni proyecta ingresos.</p></div><span className="model-chip">Heurística</span></div>
        {analyzed ? <div className="forecast-chart" role="img" aria-label="Gráfico de demanda histórica y proyectada">
          {forecast.map((point) => <div className={`forecast-column ${point.projected ? 'projected' : ''}`} key={point.label}>
            <span>{point.value}</span><i style={{ height: `${Math.max(18, point.value / maxValue * 150)}px` }}/><small>{point.label}</small>
          </div>)}
        </div> : <p>Selecciona el periodo y analiza para calcular una tendencia con los pedidos registrados.</p>}
        {analyzed && monthsAnalyzed < 2 && <p role="status">Historial insuficiente: hay menos de dos meses de pedidos. La tendencia no permite una comparación confiable.</p>}
        <div className="analytics-actions"><Button onClick={() => setAnalyzed(true)}>Analizar demanda</Button></div>
        {analyzed && <div className="chart-legend"><span><i className="history"/>Histórico</span><span><i className="projection"/>Estimación lineal</span></div>}
      </article>

      <article className="admin-card insight-card">
        <div className="ai-insight-label">MODELOS DE MACHINE LEARNING</div>
        <h2>Registro de modelos</h2>
        <p>Objetivo, algoritmo y métricas de evaluación guardados por el backend. El entrenamiento actual usa datos de prueba.</p>
        {modelsError ? <p role="status">No se pudo cargar el registro de modelos.</p> : models.length ? <ul>
          {models.map((model) => <li key={model.id}><span>{model.status === 'active' ? 'Activo' : model.status}</span><div><b>{modelNames[model.problem] ?? model.problem}</b><small>{modelObjectives[model.problem] ?? 'Objetivo no documentado.'}</small><small>{algorithmNames[model.algorithm] ?? model.algorithm} v{model.version}</small>{metricSummary(model).map((metric) => <small key={metric}>{metric}</small>)}<small>{String(model.metrics.dataLabel ?? 'Datos de prueba')}</small></div></li>)}
        </ul> : <p>{modelsLoaded ? 'No hay modelos registrados en el backend.' : 'Cargando modelos…'}</p>}
        <p>Esta pantalla no genera predicciones por pedido. Para habilitarlas, primero hay que disponer de todas las variables requeridas por el modelo en los datos operativos.</p>
        <Button variant="secondary" onClick={() => navigate('/admin/optimizaciones')}>Ver algoritmos de optimización →</Button>
      </article>
    </section>

    <section className="analytics-grid lower">
      <article className="admin-card demand-card">
        <div className="card-title"><div><h2>Pedidos por categoría</h2><p>Conteo registrado; sin estimaciones por multiplicadores fijos.</p></div></div>
        <div className="demand-list">{demand.map((item) => <div key={item.label}>
          <div><b>{item.label}</b><span>{item.current} pedidos</span></div>
          <div className="demand-track"><i style={{ width: `${Math.min(100, item.current * 18)}%` }}/></div>
        </div>)}</div>
      </article>

      <article className="admin-card risk-card">
        <div className="card-title"><div><h2>Riesgo de retraso</h2><p>Puntaje heurístico por etapa, fecha y pago.</p></div><button className="text-button" onClick={() => navigate('/admin/pedidos')}>Ver pedidos →</button></div>
        <div className="risk-list">{visibleRisks.map(({ order, risk }) => <button onClick={() => navigate(`/admin/pedido/${order.id}`)} key={order.id}>
          <div className={`risk-score ${risk.level.toLowerCase()}`}>{risk.score}<small>%</small></div>
          <div><b>{order.id} · {order.customerName}</b><span>{risk.reason}</span><small>Entrega {date(order.deliveryDate)}</small></div>
          <StatusBadge status={order.status}/><i>→</i>
        </button>)}</div>
        <Pagination page={page} totalPages={totalPages} totalItems={risks.length} onPageChange={setPage} label="pedidos con riesgo" />
      </article>
    </section>
  </AdminLayout>;
}
