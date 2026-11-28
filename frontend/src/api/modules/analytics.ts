import type { components } from '../generated/schema';
import { apiRequest } from '../client/http';

export type IncomeForecastData = components['schemas']['IncomeForecastData'];
export type IncomeSummaryData = components['schemas']['IncomeSummaryData'];
export type OrderCategoryCount = components['schemas']['OrderCategoryCount'];

export async function getIncomeSummary(startDate: string, endDate: string): Promise<IncomeSummaryData> {
  const query = new URLSearchParams({ startDate, endDate });
  const response = await apiRequest<components['schemas']['IncomeSummaryResponse']>(
    `/api/v1/analytics/income-summary?${query}`,
  );
  return response.data;
}

export async function getOrderCategoryCounts(): Promise<OrderCategoryCount[]> {
  const response = await apiRequest<components['schemas']['OrderCategoryResponse']>(
    '/api/v1/analytics/orders-by-category',
  );
  return response.data;
}

export async function getIncomeForecast(): Promise<IncomeForecastData> {
  const response = await apiRequest<components['schemas']['IncomeForecastResponse']>(
    '/api/v1/analytics/income-forecast',
  );
  return response.data;
}
