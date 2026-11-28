import type { components } from '../generated/schema';
import { apiRequest } from '../client/http';

export type Expense = components['schemas']['ExpenseOut'];
export type ExpenseCreate = components['schemas']['ExpenseCreate'];
type ExpenseListResponse = components['schemas']['ExpenseListResponse'];
type ExpenseResponse = components['schemas']['ExpenseResponse'];

async function page(startDate: string, endDate: string, pageNumber: number): Promise<ExpenseListResponse> {
  const query = new URLSearchParams({ startDate, endDate, page: String(pageNumber), pageSize: '100' });
  return apiRequest<ExpenseListResponse>(`/api/v1/expenses?${query}`);
}

export async function listExpenses(startDate: string, endDate: string): Promise<Expense[]> {
  const first = await page(startDate, endDate, 1);
  const remaining = await Promise.all(
    Array.from({ length: Math.ceil(first.total / 100) - 1 }, (_, index) =>
      page(startDate, endDate, index + 2)),
  );
  return [...first.data, ...remaining.flatMap((result) => result.data)];
}

export async function createExpense(input: ExpenseCreate, idempotencyKey: string): Promise<Expense> {
  const response = await apiRequest<ExpenseResponse>('/api/v1/expenses', {
    method: 'POST',
    headers: { 'Idempotency-Key': idempotencyKey },
    body: JSON.stringify(input),
  });
  return response.data;
}

export async function voidExpense(expenseId: string, reason: string): Promise<Expense> {
  const response = await apiRequest<ExpenseResponse>(
    `/api/v1/expenses/${encodeURIComponent(expenseId)}/void`,
    { method: 'POST', body: JSON.stringify({ reason }) },
  );
  return response.data;
}
