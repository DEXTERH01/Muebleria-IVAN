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
      forecast: [], forecasts: {}, scores: [], horizonWeeks: 4, validationFolds: 0 });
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
      dataLabel: 'Datos de demostración', history: [], selectedModel: 'linear', bestModel: 'linear', validationFolds: 3, horizonWeeks: 4,
      forecast: [{ date: '2026-11-23', amountMinor: 10000 }],
      forecasts: { linear: [{ date: '2026-11-23', amountMinor: 10000 }] },
      scores: [{ model: 'linear', status: 'evaluated', maeMinor: 0 },
        { model: 'prophet', status: 'unavailable', maeMinor: null }] });
    render(<IncomeForecast />);
    fireEvent.click(screen.getByRole('button', { name: 'Comparar modelos' }));
    expect(await screen.findByText('Regresión lineal · Mejor validado · Proyección')).toBeInTheDocument();
    expect(screen.getByText('No disponible')).toBeInTheDocument();
    expect(screen.getByText('COBROS ESTIMADOS · 4 SEMANAS')).toBeInTheDocument();
    expect(screen.getByLabelText('Modelo para la proyección')).toHaveValue('linear');
    expect(screen.getByText('MEJOR EN VALIDACIÓN')).toBeInTheDocument();
  });

  it('inicia con el modelo variable mejor puntuado sin ocultar al ganador global', async () => {
    const predictionDates = ['2026-11-23', '2026-11-30', '2026-12-07', '2026-12-14'];
    vi.mocked(getIncomeForecast).mockResolvedValue({ status: 'baseline', message: 'Se conserva la referencia.',
      dataLabel: 'Datos de demostración', history: [], selectedModel: 'recent_mean', bestModel: 'recent_mean',
      validationFolds: 3, horizonWeeks: 4,
      forecast: [{ date: '2026-11-23', amountMinor: 10000 }],
      forecasts: {
        recent_mean: [10000, 10000, 10000, 10000].map((amountMinor, index) => ({ date: predictionDates[index], amountMinor })),
        linear: [11000, 12000, 13000, 14000].map((amountMinor, index) => ({ date: predictionDates[index], amountMinor })),
        prophet: [12000, 13000, 14000, 15000].map((amountMinor, index) => ({ date: predictionDates[index], amountMinor })),
      },
      scores: [{ model: 'recent_mean', status: 'evaluated', maeMinor: 300 },
        { model: 'linear', status: 'evaluated', maeMinor: 700 },
        { model: 'prophet', status: 'evaluated', maeMinor: 500 }] });
    render(<IncomeForecast />);
    fireEvent.click(screen.getByRole('button', { name: 'Comparar modelos' }));
    const modelSelect = await screen.findByLabelText('Modelo para la proyección');
    expect(modelSelect).toHaveValue('prophet');
    expect(screen.getByText('Promedio de 4 semanas')).toBeInTheDocument();
    expect(document.querySelector('.forecast-trend')).toHaveTextContent(/S\/\s*120/);
    fireEvent.change(modelSelect, { target: { value: 'linear' } });
    expect(document.querySelector('.forecast-trend')).toHaveTextContent(/S\/\s*110/);
  });
});
