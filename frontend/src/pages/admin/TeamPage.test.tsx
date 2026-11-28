import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { inviteTeamMember, listTeamMembers, updateTeamMember } from '../../api/modules/users';
import { TeamPage } from './TeamPage';

vi.mock('../../api/modules/users', () => ({
  inviteTeamMember: vi.fn(),
  listTeamMembers: vi.fn(),
  updateTeamMember: vi.fn(),
}));
vi.mock('../../components/layout', () => ({
  AdminLayout: ({ children, title }: { children: React.ReactNode; title: string }) => (
    <main><h1>{title}</h1>{children}</main>
  ),
}));

const mockedInvite = vi.mocked(inviteTeamMember);
const mockedList = vi.mocked(listTeamMembers);
const mockedUpdate = vi.mocked(updateTeamMember);

describe('TeamPage', () => {
  afterEach(cleanup);
  beforeEach(() => {
    mockedInvite.mockReset();
    mockedList.mockReset().mockResolvedValue([]);
    mockedUpdate.mockReset();
  });

  it('sends an invitation with the selected role and shows confirmation', async () => {
    mockedInvite.mockResolvedValue({
      data: { email: 'ana@example.com', fullName: 'Ana López', role: 'operator' },
      message: 'Invitación enviada por correo.',
    });
    render(<TeamPage />);

    fireEvent.change(screen.getByLabelText('Nombre completo'), { target: { value: 'Ana López' } });
    fireEvent.change(screen.getByLabelText('Correo electrónico'), { target: { value: 'ana@example.com' } });
    fireEvent.click(screen.getByRole('button', { name: 'Enviar invitación' }));

    await waitFor(() => expect(mockedInvite).toHaveBeenCalledWith({
      fullName: 'Ana López',
      email: 'ana@example.com',
      role: 'operator',
    }));
    expect(await screen.findByRole('status')).toHaveTextContent(/Invitación enviada a ana@example\.com/);
  });

  it('keeps the form data and shows an invitation error', async () => {
    mockedInvite.mockResolvedValue(undefined as never);
    render(<TeamPage />);

    fireEvent.change(screen.getByLabelText('Nombre completo'), { target: { value: 'Ana López' } });
    fireEvent.change(screen.getByLabelText('Correo electrónico'), { target: { value: 'ana@example.com' } });
    fireEvent.click(screen.getByRole('button', { name: 'Enviar invitación' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(/data/);
    expect(screen.getByLabelText('Nombre completo')).toHaveValue('Ana López');
  });

  it('lists team members and lets an administrator edit their profile', async () => {
    const member = {
      id: 'member-1', email: 'ana@example.com', fullName: 'Ana López', role: 'operator' as const,
      active: true, createdAt: '2026-11-20T12:00:00Z',
    };
    mockedList.mockResolvedValue([member]);
    mockedUpdate.mockResolvedValue({ ...member, fullName: 'Ana María López', role: 'admin' });
    render(<TeamPage />);

    expect(await screen.findByText('ana@example.com')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Editar' }));
    const dialog = within(screen.getByRole('dialog'));
    fireEvent.change(dialog.getByLabelText('Nombre completo'), {
      target: { value: 'Ana María López' },
    });
    fireEvent.change(dialog.getByLabelText('Rol de acceso'), {
      target: { value: 'admin' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }));

    await waitFor(() => expect(mockedUpdate).toHaveBeenCalledWith('member-1', {
      fullName: 'Ana María López', role: 'admin',
    }));
    expect(await screen.findByText('Administrador')).toBeInTheDocument();
  });

  it('asks before deactivating and refreshes the displayed access status', async () => {
    const member = {
      id: 'member-2', email: 'luis@example.com', fullName: 'Luis Pérez', role: 'operator' as const,
      active: true, createdAt: '2026-11-20T12:00:00Z',
    };
    mockedList.mockResolvedValue([member]);
    mockedUpdate.mockResolvedValue({ ...member, active: false });
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    render(<TeamPage />);

    await screen.findByText('luis@example.com');
    fireEvent.click(screen.getByRole('button', { name: 'Desactivar' }));

    await waitFor(() => expect(mockedUpdate).toHaveBeenCalledWith('member-2', { active: false }));
    expect(await screen.findByText('Desactivado')).toBeInTheDocument();
    vi.restoreAllMocks();
  });
});
