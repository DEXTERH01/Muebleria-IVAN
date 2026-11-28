import { useState } from 'react';
import { getIncomeForecast, type IncomeForecastData } from '../../api/modules/analytics';
import { moneyMinor } from '../../utils/format';

const names: Record<string, string> = {
  last_value: 'Última semana', recent_mean: 'Promedio de 4 semanas',
  linear: 'Regresión lineal', ets: 'Holt amortiguado (ETS)', arima: 'ARIMA', prophet: 'Prophet',
};
const weekLabel = (date: string) => new Intl.DateTimeFormat('es-PE', {
  day: 'numeric', month: 'short', timeZone: 'UTC',
}).format(new Date(`${date}T12:00:00Z`));

function defaultForecastModel(data: IncomeForecastData) {
  const hasWeeklyVariation = (model: string) => {
    const amounts = data.forecasts?.[model]?.map((point) => point.amountMinor) ?? [];
    return amounts.length > 1 && amounts.some((amount) => amount !== amounts[0]);
  };
  if (data.bestModel && hasWeeklyVariation(data.bestModel)) return data.bestModel;
  const varied = data.scores?.filter((score) => score.status === 'evaluated'
    && score.maeMinor != null && hasWeeklyVariation(score.model))
    .sort((first, second) => (first.maeMinor ?? Infinity) - (second.maeMinor ?? Infinity));
  return varied?.[0]?.model ?? data.selectedModel ?? data.bestModel ?? '';
}

export function IncomeForecast() {
  const [data, setData] = useState<IncomeForecastData | null>(null);
  const [selectedModel, setSelectedModel] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function calculate() {
    setLoading(true); setError(null); setData(null);
    try {
      const result = await getIncomeForecast();
      setData(result);
      setSelectedModel(defaultForecastModel(result));
    }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'No pudimos calcular el pronóstico.'); }
    finally { setLoading(false); }
  }
  const activeModel = selectedModel || data?.selectedModel || '';
  const forecast = data?.forecasts?.[activeModel] ?? data?.forecast ?? [];
  const availableScores = data?.scores?.filter((score) => score.status === 'evaluated'
    && data.forecasts?.[score.model]) ?? [];
  const bestScore = data?.scores?.find((score) => score.model === data.bestModel);
  const chart = [...(data?.history.slice(-8) ?? []).map(point => ({ ...point, projected: false })),
    ...forecast.map(point => ({ ...point, projected: true }))];
  const max = Math.max(1, ...chart.map(point => point.amountMinor));
  return <section className="admin-card income-forecast" aria-labelledby="forecast-title" aria-busy={loading}>
    <header className="income-toolbar"><div><h2 id="forecast-title">Anticipa tus próximos cobros</h2>
      <p>Proyección de 4 semanas desde la semana actual. Usa el historial completo, independientemente del filtro superior.</p>
    </div><button className="forecast-button" disabled={loading} onClick={calculate}>{loading ? 'Calculando…' : 'Comparar modelos'}</button></header>
    {loading && <p role="status">Evaluando seis modelos con periodos históricos separados. Puede tardar unos segundos.</p>}
    {error && <p role="alert">{error}</p>}
    {data && <>
      <p className="forecast-label">{data.dataLabel} · {data.history.length} semanas completas</p>
      <p role="status">{data.message}</p>
      {!!forecast.length && <>
        <div className="forecast-summary"><div><small>MEJOR EN VALIDACIÓN</small><strong>{names[data.bestModel ?? ''] ?? data.bestModel}</strong>
            <span>{bestScore?.maeMinor == null ? 'Sin error calculado' : `Error medio: ${moneyMinor(bestScore.maeMinor)} por semana`}</span></div>
          <div><small>COBROS ESTIMADOS · 4 SEMANAS</small><strong>{moneyMinor(forecast.reduce((sum, point) => sum + point.amountMinor, 0))}</strong>
            <span>Orientativo; no garantiza ingresos futuros.</span></div>
          <div className="forecast-model-control"><label htmlFor="forecast-model">Modelo para la proyección</label>
            <select id="forecast-model" value={activeModel} onChange={(event) => setSelectedModel(event.target.value)}>
              {availableScores.map((score) => <option key={score.model} value={score.model}>
                {names[score.model] ?? score.model}{score.model === data.bestModel ? ' · Mejor MAE' : ''}
              </option>)}
            </select>
            <span>La proyección inicia con el menor error entre los modelos que varían por semana; arriba ves el ganador general.</span>
            <span>{activeModel === 'recent_mean'
              ? 'El promedio móvil conserva el mismo valor semanal por definición.'
              : 'Las coincidencias entre semanas pueden reflejar una estimación estable.'}</span></div></div>
        <div className="income-grid"><div><h3>Historial y proyección semanal</h3><p>Verde: cobros registrados · Terracota: estimaciones</p>
          <div className="income-trend forecast-trend">{chart.map(point => <div key={point.date}>
            <span>{weekLabel(point.date)}{point.projected ? ' *' : ''}</span><div><i className={point.projected ? 'projected' : ''} style={{ width: `${point.amountMinor / max * 100}%` }} /></div><b>{moneyMinor(point.amountMinor)}</b>
          </div>)}</div><p>* Estimación de la semana que comienza en esa fecha.</p></div>
          <div><h3>Comparación de algoritmos</h3><p>Error absoluto medio por semana en {data.validationFolds} pruebas de 4 semanas. Menor es mejor.</p>
            <table className="forecast-table"><thead><tr><th>Modelo</th><th>Error medio</th></tr></thead><tbody>{data.scores?.map(score => <tr key={score.model} className={score.model === activeModel ? 'selected' : ''}>
              <td>{names[score.model] ?? score.model}{score.model === data.bestModel ? ' · Mejor validado' : ''}{score.model === activeModel ? ' · Proyección' : ''}</td><td>{score.maeMinor == null ? 'No disponible' : moneyMinor(score.maeMinor)}</td>
            </tr>)}</tbody></table></div></div>
      </>}
    </>}
    <p className="income-note">Se excluyen anulaciones, reversiones y semanas incompletas. Los periodos sin cobros registrados cuentan como cero. Las estimaciones no modifican pedidos ni pagos y no representan ganancias.</p>
  </section>;
}
