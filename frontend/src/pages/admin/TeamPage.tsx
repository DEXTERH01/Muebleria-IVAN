import { useCallback, useEffect, useState, type FormEvent } from 'react';

import {
  inviteTeamMember,
  listTeamMembers,
  updateTeamMember,
  type TeamMember,
  type TeamRole,
} from '../../api/modules/users';
import { AdminLayout } from '../../components/layout';
import { Button, Modal } from '../../components/ui';
import { useAuth } from '../../auth/AuthProvider';
import { date } from '../../utils/format';

const roleLabels: Record<TeamRole | 'admin' | 'operator', string> = {
  admin: 'Administrador',
  operator: 'Operador',
  customer: 'Cliente',
};

export function TeamPage() {
  const auth = useAuth();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [role, setRole] = useState<TeamRole>('operator');
  const [message, setMessage] = useState<string | null>(null);
  const [membersNotice, setMembersNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [members, setMembers] = useState<TeamMember[]>([]);
  const [membersLoading, setMembersLoading] = useState(true);
  const [membersError, setMembersError] = useState<string | null>(null);
  const [editing, setEditing] = useState<TeamMember | null>(null);
  const [editName, setEditName] = useState('');
  const [editRole, setEditRole] = useState<'admin' | 'operator'>('operator');
  const [editBusy, setEditBusy] = useState(false);

  const reloadMembers = useCallback(async () => {
    setMembersLoading(true);
    setMembersError(null);
    try {
      setMembers(await listTeamMembers());
    } catch (reason) {
      setMembersError(reason instanceof Error ? reason.message : 'No pudimos cargar el equipo.');
    } finally {
      setMembersLoading(false);
    }
  }, []);

  useEffect(() => { void reloadMembers(); }, [reloadMembers]);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    setError(null);
    try {
      const result = await inviteTeamMember({ fullName: fullName.trim(), email: email.trim(), role });
      const invitation = result.data;
      if (invitation.role !== 'customer') await reloadMembers();
      setMessage(`Invitación enviada a ${invitation.email}. La persona definirá su contraseña desde el correo.`);
      setFullName('');
      setEmail('');
      setRole('operator');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'No pudimos enviar la invitación.');
    } finally {
      setBusy(false);
    }
  };

  const openEdit = (member: TeamMember) => {
    setEditing(member);
    setEditName(member.fullName ?? '');
    setEditRole(member.role);
    setError(null);
  };

  const saveEdit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!editing) return;
    setEditBusy(true);
    setMembersError(null);
    try {
      const updated = await updateTeamMember(editing.id, {
        fullName: editName.trim(),
        role: editRole,
      });
      setMembers((current) => current.map((member) => member.id === updated.id
        ? { ...member, ...updated, email: member.email }
        : member));
      setEditing(null);
      setMembersNotice('Los datos del equipo se actualizaron.');
    } catch (reason) {
      setMembersError(reason instanceof Error ? reason.message : 'No pudimos guardar los cambios.');
    } finally {
      setEditBusy(false);
    }
  };

  const toggleActive = async (member: TeamMember) => {
    const action = member.active ? 'desactivar' : 'reactivar';
    if (!window.confirm(`¿Quieres ${action} el acceso de ${member.fullName ?? member.email ?? 'esta persona'}?`)) return;
    setMembersError(null);
    try {
      const updated = await updateTeamMember(member.id, { active: !member.active });
      setMembers((current) => current.map((item) => item.id === updated.id
        ? { ...item, ...updated, email: item.email }
        : item));
      setMembersNotice(member.active
        ? 'Acceso desactivado. Se conservan sus registros e historial.'
        : 'Acceso reactivado.');
    } catch (reason) {
      setMembersError(reason instanceof Error ? reason.message : 'No pudimos cambiar el acceso.');
    }
  };

  return (
    <AdminLayout title="Equipo y accesos" subtitle="ADMINISTRACIÓN DE USUARIOS">
      <div className="team-page">
        <section className="admin-card team-invite-card">
          <div className="card-title">
            <div>
              <h2>Invitar a una persona</h2>
              <p>Enviaremos un enlace para que configure su propia contraseña.</p>
            </div>
          </div>
          <form className="team-invite-form" onSubmit={submit}>
            <label>
              Nombre completo
              <input
                autoComplete="name"
                value={fullName}
                onChange={(event) => setFullName(event.target.value)}
                minLength={2}
                maxLength={120}
                required
              />
            </label>
            <label>
              Correo electrónico
              <input
                type="email"
                autoComplete="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                maxLength={254}
                required
              />
            </label>
            <label>
              Rol de acceso
              <select value={role} onChange={(event) => setRole(event.target.value as TeamRole)}>
                <option value="operator">Operador · pedidos y taller</option>
                <option value="admin">Administrador · acceso completo</option>
                <option value="customer">Cliente · cotizaciones propias</option>
              </select>
            </label>
            {error && <p className="form-error" role="alert">{error}</p>}
            {message && <p className="form-success" role="status">{message}</p>}
            <Button type="submit" disabled={busy}>
              {busy ? 'Enviando invitación…' : 'Enviar invitación'}
            </Button>
          </form>
          <p className="team-security-note">
            Asigna Administrador solo a personas que deban gestionar accesos, catálogo y cotizaciones.
          </p>
        </section>

        <section className="admin-card team-members-card">
          <div className="card-title">
            <div><h2>Personas del equipo</h2><p>Administradores y operadores con acceso al sistema.</p></div>
            <button className="text-button" type="button" onClick={() => void reloadMembers()} disabled={membersLoading}>Actualizar</button>
          </div>
          {membersError && <p className="form-error" role="alert">{membersError}</p>}
          {membersNotice && <p className="form-success" role="status">{membersNotice}</p>}
          {membersLoading ? <p className="team-empty" role="status">Cargando equipo…</p>
            : members.length === 0 ? <p className="team-empty">No hay personas del equipo para mostrar.</p>
              : <div className="table-wrap"><table><thead><tr><th>Persona</th><th>Rol</th><th>Estado</th><th>Desde</th><th>Acciones</th></tr></thead>
                <tbody>{members.map((member) => <tr key={member.id}>
                  <td><strong>{member.fullName || 'Sin nombre'}</strong><small className="team-email">{member.email ?? 'Correo no disponible'}</small></td>
                  <td>{roleLabels[member.role]}</td>
                  <td><span className={`team-status ${member.active ? 'is-active' : 'is-inactive'}`}>{member.active ? 'Activo' : 'Desactivado'}</span></td>
                  <td>{date(member.createdAt.slice(0, 10))}</td>
                  <td className="team-actions"><button type="button" className="text-button" onClick={() => openEdit(member)}>Editar</button>
                    <button type="button" className="text-button" onClick={() => void toggleActive(member)} disabled={member.id === auth?.session?.user.id && member.active}>{member.active ? 'Desactivar' : 'Reactivar'}</button></td>
                </tr>)}</tbody></table></div>}
          <p className="team-security-note">Desactivar bloquea el inicio de sesión y conserva la información histórica de pedidos y auditoría.</p>
        </section>
      </div>
      <Modal open={!!editing} onClose={() => setEditing(null)} title="Editar persona del equipo">
        {editing && <form className="team-invite-form" onSubmit={saveEdit}>
          <label>Nombre completo<input value={editName} onChange={(event) => setEditName(event.target.value)} minLength={2} maxLength={120} required /></label>
          <label>Correo electrónico<input value={editing.email ?? ''} disabled readOnly /></label>
          <label>Rol de acceso<select value={editRole} disabled={editing.id === auth?.session?.user.id} onChange={(event) => setEditRole(event.target.value as 'admin' | 'operator')}>
            <option value="operator">Operador · pedidos y taller</option><option value="admin">Administrador · acceso completo</option>
          </select></label>
          {membersError && <p className="form-error" role="alert">{membersError}</p>}
          <Button type="submit" disabled={editBusy}>{editBusy ? 'Guardando…' : 'Guardar cambios'}</Button>
        </form>}
      </Modal>
    </AdminLayout>
  );
}
