import { render, screen, within } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { IncomePage } from './IncomePage';

vi.mock('../../components/layout', () => ({ AdminLayout: ({ children }: { children: React.ReactNode }) => <main>{children}</main> }));
vi.mock('./IncomeForecast', () => ({ IncomeForecast: () => null }));
vi.mock('../../api/modules/orders', () => ({
  listOrders: vi.fn().mockResolvedValue([{ id: 'order' }]),
  listPayments: vi.fn().mockImplementation(async () => {
    const paymentDate = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Lima', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
    return [
      { id: 'valid', amountMinor: 10000, status: 'recorded', method: 'cash', paymentDate },
      { id: 'void', amountMinor: 90000, status: 'voided', method: 'cash', paymentDate },
      { id: 'reversal', amountMinor: 90000, status: 'recorded', reversesPaymentId: 'void', method: 'cash', paymentDate },
    ];
  }),
}));

it('solo suma cobros vigentes y excluye registros de reversión', async () => {
  render(<IncomePage />);
  const label = await screen.findByText('PAGOS REGISTRADOS');
  expect(within(label.closest('article')!).getByText('1')).toBeInTheDocument();
  const income = screen.getByText('INGRESOS COBRADOS').closest('article')!;
  expect(income).toHaveTextContent('100');
  expect(income).not.toHaveTextContent('1,000');
});
