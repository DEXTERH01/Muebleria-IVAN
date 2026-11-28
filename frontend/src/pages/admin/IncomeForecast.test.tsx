import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { getIncomeForecast } from '../../api/modules/analytics';
import { IncomeForecast } from './IncomeForecast';

vi.mock('../../api/modules/analytics', () => ({ getIncomeForecast: vi.fn() }));
beforeEach(() => vi.resetAllMocks());
afterEach(cleanup);
describe('Pronóstico de cobros', () => {
  it('explica que faltan datos sin mostrar estimaciones inventadas', async () => {
    vi.mocked(getIncomeForecast).mockResolvedValue({ status: 'insufficient_history',
      message: 'Faltan semanas completas.', dataLabel: 'Datos de demostración', history: [],
      forecast: [], scores: [], horizonWeeks: 4, validationFolds: 0 });
    render(<IncomeForecast />);
    expect(getIncomeForecast).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Comparar modelos' }));
    expect(await screen.findByText('Faltan semanas completas.')).toBeInTheDocument();
    expect(screen.queryByText('COBROS ESTIMADOS · 4 SEMANAS')).not.toBeInTheDocument();
  });
  it('permite reintentar tras un error de cálculo', async () => {
    vi.mocked(getIncomeForecast).mockRejectedValue(new Error('Reintenta más tarde.'));
    render(<IncomeForecast />);
    fireEvent.click(screen.getByRole('button', { name: 'Comparar modelos' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Reintenta más tarde.');
    expect(screen.getByRole('button', { name: 'Comparar modelos' })).toBeEnabled();
  });
  it('muestra el modelo elegido y distingue fallos de un error cero', async () => {
    vi.mocked(getIncomeForecast).mockResolvedValue({ status: 'validated', message: 'Mejora validada.',
      dataLabel: 'Datos de demostración', history: [], selectedModel: 'linear', validationFolds: 3, horizonWeeks: 4,
      forecast: [{ date: '2026-11-23', amountMinor: 10000 }],
      scores: [{ model: 'linear', status: 'evaluated', maeMinor: 0 },
        { model: 'prophet', status: 'unavailable', maeMinor: null }] });
    render(<IncomeForecast />);
    fireEvent.click(screen.getByRole('button', { name: 'Comparar modelos' }));
    expect(await screen.findByText('Regresión lineal · Elegido')).toBeInTheDocument();
    expect(screen.getByText('No disponible')).toBeInTheDocument();
    expect(screen.getByText('COBROS ESTIMADOS · 4 SEMANAS')).toBeInTheDocument();
  });
});
