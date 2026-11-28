import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { getOrderCategoryCounts } from '../../api/modules/analytics';
import { listMlModels } from '../../api/modules/ml';
import { AnalyticsPage } from './AnalyticsPage';

vi.mock('../../components/layout', () => ({
  AdminLayout: ({ children }: { children: React.ReactNode }) => <main>{children}</main>,
  navigate: vi.fn(),
}));
vi.mock('../../api/modules/ml', () => ({ listMlModels: vi.fn() }));
vi.mock('../../api/modules/analytics', () => ({ getOrderCategoryCounts: vi.fn() }));

afterEach(cleanup);

it('separa la proyección lineal del registro real de modelos ML', async () => {
  vi.mocked(getOrderCategoryCounts).mockResolvedValue([
    { category: 'Dormitorio', orderCount: 3 },
    { category: 'Oficina', orderCount: 1 },
  ]);
  vi.mocked(listMlModels).mockResolvedValue([{
    id: 'model-1', problem: 'delay_risk', algorithm: 'knn', version: 1,
    artifactHash: 'hash', parameters: {}, metrics: { test: { f1: 0.82 }, dataLabel: 'Datos de prueba' },
    status: 'active', createdAt: '2026-11-01T00:00:00Z',
  }, {
    id: 'model-2', problem: 'customer_segments', algorithm: 'kmeans', version: 1,
    artifactHash: 'hash2', parameters: {}, metrics: { comparison: { kmeans: { silhouette: 0.41, daviesBouldin: 0.83 } }, dataLabel: 'Datos de prueba' },
    status: 'candidate', createdAt: '2026-11-01T00:00:00Z',
  }, {
    id: 'model-3', problem: 'production_days', algorithm: 'random_forest', version: 2,
    artifactHash: 'hash3', parameters: {}, metrics: { test: { mae: 1.2, rmse: 1.6 }, dataLabel: 'Datos de prueba' },
    status: 'active', createdAt: '2026-11-01T00:00:00Z',
  }]);
  render(<AnalyticsPage orders={[]} />);

  expect(screen.getByText('Sin analizar')).toBeInTheDocument();
  expect(await screen.findByText('Riesgo de retraso')).toBeInTheDocument();
  expect(screen.getByText(/F1 0.82/)).toBeInTheDocument();
  expect(screen.getByText(/Combina varios árboles de decisión para producir una estimación/)).toBeInTheDocument();
  expect(screen.getByText('MAE 1.20')).toBeInTheDocument();
  expect(screen.getByText('RMSE 1.60')).toBeInTheDocument();
  expect(screen.getByText(/Forma grupos de clientes con patrones de compra similares/)).toBeInTheDocument();
  expect(screen.getByText(/K-Means: Silhouette 0.41 · Davies-Bouldin 0.83/)).toBeInTheDocument();
  expect(await screen.findByText('Dormitorio')).toBeInTheDocument();
  expect(screen.getByText('3 pedidos')).toBeInTheDocument();
  expect(screen.getByRole('heading', { name: 'Análisis de algoritmos' })).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Ver análisis de algoritmos →' }))
    .toHaveAttribute('href', '#algorithm-analysis');
  expect(screen.queryByText(/mayor demanda de closets/i)).not.toBeInTheDocument();

  fireEvent.click(screen.getByRole('button', { name: 'Analizar demanda' }));
  expect(await screen.findByRole('img', { name: /demanda histórica y proyectada/i })).toBeInTheDocument();
  expect(screen.getByText(/Historial insuficiente/)).toBeInTheDocument();
  expect(screen.getByText('Estimación lineal')).toBeInTheDocument();
});
