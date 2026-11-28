import type { components } from '../generated/schema';
import { apiRequest } from '../client/http';

export type MlModel = components['schemas']['ModelVersionData'];

export async function listMlModels(): Promise<MlModel[]> {
  const response = await apiRequest<components['schemas']['ModelVersionListResponse']>(
    '/api/v1/ml/models',
  );
  return response.data;
}
