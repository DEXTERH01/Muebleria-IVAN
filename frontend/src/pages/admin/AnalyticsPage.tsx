import { useEffect, useMemo, useState } from 'react';
import { AdminLayout, navigate } from '../../components/layout';
import { Button, Pagination, StatusBadge } from '../../components/ui';
import { getOrderCategoryCounts, type OrderCategoryCount } from '../../api/modules/analytics';
import { listMlModels, type MlModel } from '../../api/modules/ml';
import { usePagination } from '../../hooks/usePagination';
import type { Order } from '../../types';
import { getDemandForecast, getOrderRisk } from '../../utils/analytics';
import { date, money } from '../../utils/format';
import './analytics.css';

export function AnalyticsPage({ orders }: { orders: Order[] }) {
  const [period, setPeriod] = useState<30 | 60 | 90>(60);
  const [analyzed, setAnalyzed] = useState(false);
  const [models, setModels] = useState<MlModel[]>([]);
  const [modelsLoaded, setModelsLoaded] = useState(false);
  const [modelsError, setModelsError] = useState(false);
  const [categoryCounts, setCategoryCounts] = useState<OrderCategoryCount[]>([]);
  const [categoriesLoaded, setCategoriesLoaded] = useState(false);
  const [categoriesError, setCategoriesError] = useState(false);
  useEffect(() => {
    let mounted = true;
    listMlModels().then((data) => { if (mounted) { setModels(data); setModelsLoaded(true); } })
      .catch(() => { if (mounted) { setModelsError(true); setModelsLoaded(true); } });
    getOrderCategoryCounts().then((data) => { if (mounted) setCategoryCounts(data); })
      .catch(() => { if (mounted) setCategoriesError(true); })
      .finally(() => { if (mounted) setCategoriesLoaded(true); });
    return () => { mounted = false; };
  }, []);
  const forecast = useMemo(() => analyzed ? getDemandForecast(period, orders) : [], [analyzed, orders, period]);
  const maxCategoryOrders = Math.max(0, ...categoryCounts.map((item) => item.orderCount));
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
    production_days: 'Da una referencia de cuántos días podría tomar fabricar un pedido.',
    delay_risk: 'Busca señales que suelen aparecer en pedidos con demora.',
    customer_segments: 'Agrupa clientes con características de compra parecidas.',
  };
  const algorithmDescriptions: Record<string, string> = {
    linear_regression: 'Detecta tendencias en los registros anteriores y las prolonga.',
    decision_tree: 'Aplica reglas aprendidas de ejemplos para estimar un resultado.',
    random_forest: 'Combina varios árboles de decisión para producir una estimación.',
    logistic_regression: 'Calcula la probabilidad de pertenecer a una clase, como retraso.',
    knn: 'Compara el caso con pedidos parecidos y usa sus resultados como referencia.',
    svm: 'Aprende a separar grupos de casos a partir de sus características.',
    kmeans: 'Forma grupos de clientes con patrones de compra similares.',
    dbscan: 'Agrupa registros cercanos y deja aparte los casos aislados.',
    rule_fallback: 'Usa reglas conocidas cuando no hay un modelo disponible.',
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
        <div className="ai-insight-label">APOYO PARA PLANIFICAR</div>
        <h2>Qué puede analizar el sistema</h2>
        <p>Resume patrones para ayudar a planificar el taller y conocer mejor los pedidos.</p>
        {modelsError ? <p role="status">No se pudieron cargar las descripciones.</p> : models.length ? <ul className="insight-model-list">
          {models.map((model) => <li key={model.id}><div>
            <b>{modelNames[model.problem] ?? model.problem}</b>
            <small>{modelObjectives[model.problem] ?? 'Ayuda a resumir patrones de los registros.'}</small>
          </div></li>)}
        </ul> : <p>{modelsLoaded ? 'Aún no hay análisis disponibles.' : 'Cargando análisis…'}</p>}
        <p>Son referencias basadas en datos de prueba; las decisiones siguen en manos del equipo.</p>
        <a className="btn btn-secondary" href="#algorithm-analysis">Ver análisis de algoritmos →</a>
      </article>
    </section>

    <section className="analytics-grid lower">
      <article className="admin-card demand-card">
        <div className="card-title"><div><h2>Pedidos por categoría</h2><p>Conteo registrado; sin estimaciones por multiplicadores fijos.</p></div></div>
        {categoriesError ? <p role="status">No se pudieron cargar los pedidos por categoría.</p>
          : !categoriesLoaded ? <p role="status">Cargando categorías…</p>
            : categoryCounts.length ? <div className="demand-list">{categoryCounts.map((item) => <div key={item.category}>
              <div><b>{item.category}</b><span>{item.orderCount} {item.orderCount === 1 ? 'pedido' : 'pedidos'}</span></div>
              <div className="demand-track"><i style={{ width: `${maxCategoryOrders ? item.orderCount / maxCategoryOrders * 100 : 0}%` }}/></div>
            </div>)}</div> : <p>No hay categorías de productos registradas.</p>}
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

    <section className="admin-card algorithm-analysis" id="algorithm-analysis" tabIndex={-1}>
      <div className="card-title"><div><h2>Análisis de algoritmos</h2>
        <p>Qué hace cada método y qué límites tiene en esta demostración.</p></div></div>
      <div className="algorithm-analysis-grid">
        <article><small>DEMANDA</small><h3>Tendencia lineal</h3>
          <p>Usa el número de pedidos de meses anteriores para estimar una tendencia de demanda.</p>
          <span>No predice ingresos ni sustituye los pedidos reales.</span></article>
        <article><small>RUTAS DE ENTREGA</small><h3>A*</h3>
          <p>Compara trayectos en el mapa de puntos disponible y sugiere una ruta de menor distancia.</p>
          <span>No usa GPS ni información de tráfico en vivo.</span></article>
        <article><small>ORDEN DE PRODUCCIÓN</small><h3>Hill Climbing</h3>
          <p>Prueba cambios en el orden de trabajo y conserva secuencias con mejor puntaje.</p>
          <span>La secuencia sugerida se revisa antes de aplicarla.</span></article>
      </div>
      <h3 className="algorithm-model-heading">Modelos de Machine Learning registrados</h3>
      {modelsError ? <p role="status">No se pudieron cargar los resultados de evaluación.</p>
        : !modelsLoaded ? <p role="status">Cargando resultados de evaluación…</p>
          : models.length ? <div className="algorithm-analysis-grid">{models.map((model) => <article key={model.id}>
            <small>{modelNames[model.problem] ?? model.problem}</small>
            <h3>{algorithmNames[model.algorithm] ?? model.algorithm}</h3>
            <p>{algorithmDescriptions[model.algorithm] ?? 'Analiza los registros disponibles para apoyar una decisión.'}</p>
            <span>{modelObjectives[model.problem] ?? 'Ayuda a resumir patrones de los registros.'}</span>
            <div className="algorithm-metrics"><b>Evaluación</b>
              {metricSummary(model).map((metric) => <span key={metric}>{metric}</span>)}
              <span>{String(model.metrics.dataLabel ?? 'Datos de prueba')}</span>
            </div>
          </article>)}</div> : <p>Aún no hay modelos registrados.</p>}
      <p className="algorithm-analysis-note">Los resultados ML se calcularon con datos de prueba y no generan cambios automáticos. La lista de riesgo de arriba usa un puntaje heurístico.</p>
    </section>
  </AdminLayout>;
}
