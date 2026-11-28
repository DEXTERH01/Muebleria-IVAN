import type { components } from '../generated/schema';
import { apiRequest } from '../client/http';

export type IncomeForecastData = components['schemas']['IncomeForecastData'];
export async function getIncomeForecast(): Promise<IncomeForecastData> {
  const response = await apiRequest<components['schemas']['IncomeForecastResponse']>(
    '/api/v1/analytics/income-forecast',
  );
  return response.data;
}
