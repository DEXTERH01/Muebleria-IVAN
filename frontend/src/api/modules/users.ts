import { apiRequest } from '../client/http';
import type { components } from '../generated/schema';

export type TeamRole = components['schemas']['UserInvitationRequest']['role'];
export type UserInvitation = components['schemas']['UserInvitationData'];

export type TeamMember = components['schemas']['TeamMemberData'];
export type TeamMemberChanges = components['schemas']['TeamMemberUpdateRequest'];

export async function inviteTeamMember(input: UserInvitation): Promise<components['schemas']['UserInvitationResponse']> {
  return apiRequest<components['schemas']['UserInvitationResponse']>('/api/v1/users/invitations', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export async function listTeamMembers(): Promise<TeamMember[]> {
  const response = await apiRequest<components['schemas']['TeamMemberListResponse']>('/api/v1/users');
  return response.data;
}

export async function updateTeamMember(
  userId: string,
  changes: TeamMemberChanges,
): Promise<TeamMember> {
  const response = await apiRequest<components['schemas']['TeamMemberUpdateResponse']>(`/api/v1/users/${userId}`, {
    method: 'PATCH',
    body: JSON.stringify(changes),
  });
  return response.data;
}
