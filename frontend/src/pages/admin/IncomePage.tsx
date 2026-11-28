import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react';
import { createExpense, listExpenses, voidExpense, type Expense, type ExpenseCreate } from '../../api/modules/expenses';
import { getIncomeSummary, type IncomeSummaryData } from '../../api/modules/analytics';
import { AdminLayout } from '../../components/layout';
import { moneyMinor } from '../../utils/format';
import './income.css';
import { IncomeForecast } from './IncomeForecast';

const methods = [
  { id: 'bank_transfer', label: 'Transferencia', color: '#397D72' },
  { id: 'cash', label: 'Efectivo', color: '#C58B46' },
  { id: 'card', label: 'Tarjeta', color: '#737AA8' },
  { id: 'other', label: 'Otros', color: '#B46E62' },
] as const;
const expenseCategories = [
  { id: 'materials', label: 'Materiales' },
  { id: 'labor', label: 'Mano de obra' },
  { id: 'rent_services', label: 'Alquiler y servicios' },
  { id: 'delivery', label: 'Transporte y entrega' },
  { id: 'maintenance', label: 'Mantenimiento' },
  { id: 'other', label: 'Otros' },
] as const;
type Period = 'day' | 'week' | 'month' | 'year' | 'custom';

function todayInLima() {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/Lima', year: 'numeric', month: '2-digit', day: '2-digit',
  }).format(new Date());
}
function utcDate(value: string) { return new Date(`${value}T12:00:00Z`); }
function isoDate(value: Date) { return value.toISOString().slice(0, 10); }
export function periodRange(period: Period, anchor: string, customStart: string, customEnd: string) {
  if (period === 'custom') return { start: customStart, end: customEnd };
  const current = utcDate(anchor);
  if (period === 'day') return { start: anchor, end: anchor };
  if (period === 'week') {
    const monday = new Date(current);
    monday.setUTCDate(current.getUTCDate() - ((current.getUTCDay() + 6) % 7));
    return { start: isoDate(monday), end: anchor };
  }
  if (period === 'month') {
    return {
      start: isoDate(new Date(Date.UTC(current.getUTCFullYear(), current.getUTCMonth(), 1, 12))),
      end: anchor,
    };
  }
  return {
    start: `${current.getUTCFullYear()}-01-01`,
    end: anchor,
  };
}
function previousPeriod(start: string, end: string) {
  const days = Math.round((utcDate(end).getTime() - utcDate(start).getTime()) / 86_400_000) + 1;
  const previousEnd = new Date(utcDate(start));
  previousEnd.setUTCDate(previousEnd.getUTCDate() - 1);
  const previousStart = new Date(previousEnd);
  previousStart.setUTCDate(previousStart.getUTCDate() - days + 1);
  return { start: isoDate(previousStart), end: isoDate(previousEnd) };
}
export function parseAmountMinor(value: string) {
  const match = /^(\d+)(?:\.(\d{1,2}))?$/.exec(value.trim());
  if (!match) return null;
  const minor = Number(match[1]) * 100 + Number((match[2] ?? '').padEnd(2, '0'));
  return Number.isSafeInteger(minor) && minor > 0 ? minor : null;
}
function comparisonPercent(current: number, previous: number | undefined) {
  if (previous === undefined) return '';
  if (previous === 0) return current === 0 ? 'Sin variación' : 'Sin base anterior';
  const change = (current - previous) / previous * 100;
  return `${change >= 0 ? '+' : ''}${change.toFixed(1)}% vs. periodo anterior`;
}
function dayLabel(value: string) {
  return new Intl.DateTimeFormat('es-PE', {
    day: '2-digit', month: 'short', timeZone: 'UTC',
  }).format(utcDate(value));
}

export function IncomePage() {
  const today = todayInLima();
  const [period, setPeriod] = useState<Period>('month');
  const [date, setDate] = useState(today);
  const initialRange = periodRange('month', today, today.slice(0, 8) + '01', today);
  const [customStart, setCustomStart] = useState(initialRange.start);
  const [customEnd, setCustomEnd] = useState(initialRange.end);
  const [compare, setCompare] = useState(false);
  const [summary, setSummary] = useState<IncomeSummaryData | null>(null);
  const [comparison, setComparison] = useState<IncomeSummaryData | null>(null);
  const [expenses, setExpenses] = useState<Expense[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const [showExpenseForm, setShowExpenseForm] = useState(false);
  const [expenseDescription, setExpenseDescription] = useState('');
  const [expenseAmount, setExpenseAmount] = useState('');
  const [expenseCategory, setExpenseCategory] = useState<ExpenseCreate['category']>('materials');
  const [expenseMethod, setExpenseMethod] = useState<ExpenseCreate['method']>('bank_transfer');
  const [expenseDate, setExpenseDate] = useState(today);
  const [expenseReference, setExpenseReference] = useState('');
  const [savingExpense, setSavingExpense] = useState(false);
  const [expenseError, setExpenseError] = useState<string | null>(null);
  const expenseIdempotencyKey = useRef(crypto.randomUUID());
  const range = useMemo(
    () => periodRange(period, date, customStart, customEnd),
    [period, date, customStart, customEnd],
  );
  const validRange = Boolean(range.start && range.end && range.start <= range.end);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    if (!validRange) {
      setError('El rango de fechas no es válido.');
      setLoading(false);
      return () => { active = false; };
    }
    const comparisonRange = compare ? previousPeriod(range.start, range.end) : null;
    Promise.all([
      getIncomeSummary(range.start, range.end),
      listExpenses(range.start, range.end),
      comparisonRange
        ? getIncomeSummary(comparisonRange.start, comparisonRange.end)
        : Promise.resolve(null),
    ]).then(([current, rows, prior]) => {
      if (!active) return;
      setSummary(current);
      setExpenses(rows);
      setComparison(prior);
    }).catch(() => {
      if (active) setError('No pudimos cargar el resumen financiero. Reintenta para consultar los movimientos completos.');
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [range.start, range.end, compare, reload, validRange]);

  async function submitExpense(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const amountMinor = parseAmountMinor(expenseAmount);
    if (amountMinor === null) {
      setExpenseError('Ingresa un importe mayor que cero con hasta dos decimales.');
      return;
    }
    setSavingExpense(true);
    setExpenseError(null);
    try {
      await createExpense({
        amountMinor,
        category: expenseCategory,
        description: expenseDescription.trim(),
        paymentDate: expenseDate,
        ...(expenseMethod ? { method: expenseMethod } : {}),
        ...(expenseReference.trim() ? { reference: expenseReference.trim() } : {}),
      }, expenseIdempotencyKey.current);
      expenseIdempotencyKey.current = crypto.randomUUID();
      setExpenseDescription('');
      setExpenseAmount('');
      setExpenseReference('');
      setShowExpenseForm(false);
      setReload((value) => value + 1);
    } catch (cause) {
      setExpenseError(cause instanceof Error ? cause.message : 'No se pudo registrar el gasto.');
    } finally {
      setSavingExpense(false);
    }
  }

  async function reverseExpense(expense: Expense) {
    if (!window.confirm(`¿Revertir ${moneyMinor(expense.amountMinor)} de “${expense.description}”?`)) return;
    try {
      await voidExpense(expense.id, 'Corrección registrada desde el panel de Ingresos');
      setReload((value) => value + 1);
    } catch {
      setError('No se pudo revertir el gasto. Actualiza la lista e inténtalo de nuevo.');
    }
  }

  const total = summary?.collectedMinor ?? 0;
  const methodRows = methods.map((method) => ({
    ...method,
    amount: summary?.paymentsByMethod.find((item) => item.method === method.id)?.amountMinor ?? 0,
    count: summary?.paymentsByMethod.find((item) => item.method === method.id)?.count ?? 0,
  }));
  let accumulated = 0;
  const distribution = methodRows.map((method) => {
    const from = accumulated;
    accumulated += total ? method.amount / total * 100 : 0;
    return { ...method, segment: `${method.color} ${from}% ${accumulated}%` };
  });
  const max = Math.max(1, ...(summary?.daily ?? []).map((point) =>
    Math.max(point.collectedMinor, point.expensesMinor)));
  const periodOptions: [Period, string][] = [
    ['day', 'Día'], ['week', 'Semana'], ['month', 'Mes'], ['year', 'Año'], ['custom', 'Rango'],
  ];
  return <AdminLayout title="Ingresos" subtitle="CONTROL FINANCIERO · DUEÑO">
    <div className="income-page">
      <header className="income-toolbar"><div>
        <h2>Tu negocio, en cifras claras</h2>
        <p>Cobros y gastos pagados según su fecha comercial. Importes en soles.</p>
      </div><button className="text-button" onClick={() => setReload((value) => value + 1)}>Actualizar</button></header>
      <div className="income-filters">
        <div role="group" aria-label="Periodo de ingresos">{periodOptions.map(([id, label]) =>
          <button key={id} aria-pressed={period === id} onClick={() => setPeriod(id)}>{label}</button>)}</div>
        {period === 'custom' ? <div className="income-date-range">
          <label>Desde<input type="date" value={customStart} onChange={(event) => setCustomStart(event.target.value)} required /></label>
          <label>Hasta<input type="date" value={customEnd} onChange={(event) => setCustomEnd(event.target.value)} required /></label>
        </div> : <label>Fecha de corte<input type="date" value={date} onChange={(event) => { if (event.target.value) setDate(event.target.value); }} required /></label>}
        <label className="income-compare"><input type="checkbox" checked={compare} onChange={(event) => setCompare(event.target.checked)} />Comparar periodo anterior</label>
      </div>
      {loading ? <p role="status">Cargando movimientos financieros…</p> : error ? <p role="alert">{error}</p> : summary && <>
        <section className="income-kpis">
          <article><small>COBROS REGISTRADOS</small><strong>{moneyMinor(summary.collectedMinor)}</strong>
            <span>{range.start} — {range.end}{compare && comparison ? ` · ${comparisonPercent(summary.collectedMinor, comparison.collectedMinor)}` : ''}</span></article>
          <article><small>GASTOS PAGADOS</small><strong>{moneyMinor(summary.expensesMinor)}</strong>
            <span>{summary.expenseCount} movimientos{compare && comparison ? ` · ${comparisonPercent(summary.expensesMinor, comparison.expensesMinor)}` : ' en el periodo'}</span></article>
          <article><small>RESULTADO NETO DE CAJA</small><strong>{moneyMinor(summary.netCashMinor)}</strong>
            <span>{compare && comparison
              ? `Cambio ${moneyMinor(summary.netCashMinor - comparison.netCashMinor)} frente al periodo anterior`
              : 'Cobros menos gastos pagados; no es utilidad contable'}</span></article>
          <article><small>MOVIMIENTOS</small><strong>{summary.paymentCount + summary.expenseCount}</strong>
            <span>{summary.paymentCount} cobros · {summary.expenseCount} gastos</span></article>
        </section>
        <div className="income-grid">
          <section className="admin-card"><h2>¿Cómo te pagan?</h2><p>Distribución de cobros por medio de pago</p>
            <div className="income-distribution"><div className="income-donut" role="img" aria-label={`Cobros totales: ${moneyMinor(total)}. Desglose en la leyenda.`}
              style={{ background: total ? `conic-gradient(${distribution.map((item) => item.segment).join(',')})` : 'var(--line)' }}>
              <div><small>Total cobrado</small><strong>{moneyMinor(total)}</strong></div></div>
              <ul>{distribution.map((item) => <li key={item.id}><i style={{ background: item.color }} />
                <span>{item.label}<small>{total ? (item.amount / total * 100).toFixed(1) : '0'}% · {item.count} cobros</small></span><b>{moneyMinor(item.amount)}</b></li>)}</ul>
            </div>
          </section>
          <section className="admin-card"><h2>Movimiento diario</h2><p>Cobros y gastos por fecha del periodo</p>
            {summary.daily.some((point) => point.collectedMinor || point.expensesMinor) ?
              <div className="income-trend">{summary.daily.filter((point) => point.collectedMinor || point.expensesMinor).map((point) =>
                <div className="income-daily-row" key={point.date}><span>{dayLabel(point.date)}</span><div>
                  <i style={{ width: `${point.collectedMinor / max * 100}%` }} />
                  <i className="expense-bar" style={{ width: `${point.expensesMinor / max * 100}%` }} />
                </div><b>{moneyMinor(point.netCashMinor)}</b></div>)}</div>
              : <p className="income-empty">Sin movimientos registrados en este periodo.</p>}
            <p className="income-legend"><i /> Cobros <i className="expense-key" /> Gastos</p>
          </section>
        </div>
        <section className="admin-card expense-ledger">
          <header className="income-toolbar"><div><h2>Gastos del periodo</h2>
            <p>Registra egresos pagados. Las correcciones se guardan mediante reversión.</p></div>
            <button className="forecast-button" onClick={() => { setExpenseError(null); setShowExpenseForm((value) => !value); }}>
              {showExpenseForm ? 'Cerrar formulario' : 'Registrar gasto'}
            </button></header>
          {showExpenseForm && <form className="expense-form" onSubmit={(event) => void submitExpense(event)}>
            <label>Descripción<input value={expenseDescription} onChange={(event) => setExpenseDescription(event.target.value)} maxLength={500} required /></label>
            <label>Categoría<select value={expenseCategory} onChange={(event) => setExpenseCategory(event.target.value as ExpenseCreate['category'])}>
              {expenseCategories.map((category) => <option key={category.id} value={category.id}>{category.label}</option>)}</select></label>
            <label>Importe (S/)<input inputMode="decimal" placeholder="0.00" value={expenseAmount} onChange={(event) => setExpenseAmount(event.target.value)} required /></label>
            <label>Fecha de pago<input type="date" value={expenseDate} onChange={(event) => setExpenseDate(event.target.value)} required /></label>
            <label>Medio de pago<select value={expenseMethod ?? ''} onChange={(event) => setExpenseMethod((event.target.value || undefined) as ExpenseCreate['method'])}>
              <option value="">No especificado</option>{methods.map((method) => <option key={method.id} value={method.id}>{method.label}</option>)}</select></label>
            <label>Referencia (opcional)<input value={expenseReference} onChange={(event) => setExpenseReference(event.target.value)} maxLength={200} /></label>
            {expenseError && <p role="alert">{expenseError}</p>}
            <button className="forecast-button" type="submit" disabled={savingExpense}>{savingExpense ? 'Guardando…' : 'Guardar gasto pagado'}</button>
          </form>}
          {expenseError && !showExpenseForm && <p role="alert">{expenseError}</p>}
          {expenses.length ? <div className="expense-table-wrap"><table className="expense-table"><thead><tr>
            <th>Fecha</th><th>Categoría</th><th>Descripción</th><th>Importe</th><th>Estado</th><th>Acción</th>
          </tr></thead><tbody>{expenses.map((expense) => <tr key={expense.id}>
            <td>{dayLabel(expense.paymentDate)}</td>
            <td>{expenseCategories.find((item) => item.id === expense.category)?.label ?? expense.category}</td>
            <td>{expense.description}{expense.reference ? <small>{expense.reference}</small> : null}</td>
            <td>{moneyMinor(expense.amountMinor)}</td>
            <td>{expense.status === 'voided' ? 'Revertido' : expense.reversesExpenseId ? 'Reversión' : 'Pagado'}</td>
            <td>{expense.status === 'recorded' && !expense.reversesExpenseId && <button className="text-button" onClick={() => void reverseExpense(expense)}>Revertir</button>}</td>
          </tr>)}</tbody></table></div> : <p className="income-empty">No hay gastos registrados en este periodo.</p>}
          {!!summary.expensesByCategory.length && <ul className="expense-category-totals">
            {summary.expensesByCategory.map((item) => <li key={item.category}>
              <span>{expenseCategories.find((category) => category.id === item.category)?.label ?? item.category}</span>
              <b>{moneyMinor(item.amountMinor)}</b>
            </li>)}
          </ul>}
        </section>
        <p className="income-note">{summary.dataLabel}. El resultado neto de caja no incluye inventario, impuestos ni costos devengados; no equivale a utilidad contable.</p>
      </>}
      <IncomeForecast />
    </div>
  </AdminLayout>;
}
