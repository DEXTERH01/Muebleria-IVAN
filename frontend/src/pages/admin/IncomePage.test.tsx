import { cleanup, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { getIncomeSummary } from '../../api/modules/analytics';
import { listExpenses } from '../../api/modules/expenses';
import { IncomePage, parseAmountMinor, periodRange } from './IncomePage';

vi.mock('../../components/layout', () => ({
  AdminLayout: ({ children }: { children: React.ReactNode }) => <main>{children}</main>,
}));
vi.mock('./IncomeForecast', () => ({ IncomeForecast: () => null }));
vi.mock('../../api/modules/analytics', () => ({
  getIncomeSummary: vi.fn(),
}));
vi.mock('../../api/modules/expenses', () => ({
  createExpense: vi.fn(),
  listExpenses: vi.fn(),
  voidExpense: vi.fn(),
}));

const summary = {
  startDate: '2026-11-01', endDate: '2026-11-30', collectedMinor: 10000,
  expensesMinor: 2500, netCashMinor: 7500, paymentCount: 1, expenseCount: 1,
  paymentsByMethod: [{ method: 'cash', amountMinor: 10000, count: 1 }],
  expensesByCategory: [{ category: 'materials', amountMinor: 2500, count: 1 }],
  daily: [{ date: '2026-11-03', collectedMinor: 10000, expensesMinor: 2500, netCashMinor: 7500 }],
  dataLabel: 'Datos de demostración',
} as never;

beforeEach(() => {
  vi.mocked(getIncomeSummary).mockResolvedValue(summary);
  vi.mocked(listExpenses).mockResolvedValue([]);
});
afterEach(cleanup);

it('muestra cobros, gastos y resultado neto desde el resumen de la API', async () => {
  render(<IncomePage />);
  const collected = await screen.findByText('COBROS REGISTRADOS');
  expect(collected.closest('article')).toHaveTextContent('100');
  expect(screen.getByText('GASTOS PAGADOS').closest('article')).toHaveTextContent('25');
  expect(screen.getByText('RESULTADO NETO DE CAJA').closest('article')).toHaveTextContent('75');
  expect(screen.getByText(/Datos de demostración/)).toBeInTheDocument();
});

it('permite seleccionar el periodo anual del año de corte', async () => {
  render(<IncomePage />);
  screen.getByRole('button', { name: 'Año' }).click();
  const cutoff = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/Lima', year: 'numeric', month: '2-digit', day: '2-digit',
  }).format(new Date());
  await waitFor(() => expect(getIncomeSummary).toHaveBeenLastCalledWith(
    `${cutoff.slice(0, 4)}-01-01`, cutoff,
  ));
});

it('calcula límites de periodo comercial y parsea soles sin redondeo de coma flotante', () => {
  expect(periodRange('week', '2026-11-25', '', '')).toEqual({
    start: '2026-11-23', end: '2026-11-25',
  });
  expect(periodRange('month', '2026-02-10', '', '')).toEqual({
    start: '2026-02-01', end: '2026-02-10',
  });
  expect(periodRange('year', '2024-06-01', '', '')).toEqual({
    start: '2024-01-01', end: '2024-06-01',
  });
  expect(parseAmountMinor('12.3')).toBe(1230);
  expect(parseAmountMinor('0.01')).toBe(1);
  expect(parseAmountMinor('12.345')).toBeNull();
  expect(parseAmountMinor('0')).toBeNull();
});
