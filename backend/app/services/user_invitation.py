"""Manage team invitations and accounts through Supabase Auth."""

from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.audit_log import AuditLog
from app.models.profile import Profile


class UserInvitationError(Exception):
    """An invitation failure with a safe message suitable for an API response."""

    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        self.message = message
        super().__init__(message)


def _admin_headers(settings: Settings) -> dict[str, str]:
    if not settings.supabase_url or not settings.supabase_secret_key:
        raise UserInvitationError(
            503,
            "La administración de usuarios no está configurada en el servidor.",
        )
    secret_key = settings.supabase_secret_key.get_secret_value()
    return {"apikey": secret_key, "Authorization": f"Bearer {secret_key}"}


async def list_team_members(*, session: Session, settings: Settings) -> list[dict]:
    """Return administrator/operator profiles with their Auth email addresses."""
    headers = _admin_headers(settings)
    profiles = session.scalars(
        select(Profile)
        .where(Profile.role.in_(("admin", "operator")))
        .order_by(Profile.created_at, Profile.user_id)
    ).all()
    auth_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users"
    auth_users: dict[str, dict] = {}
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            page = 1
            while True:
                response = await client.get(
                    auth_url,
                    params={"page": page, "per_page": 100},
                    headers=headers,
                )
                if response.status_code >= 400:
                    raise UserInvitationError(502, "No pudimos cargar los correos del equipo.")
                users = response.json().get("users", [])
                for auth_user in users:
                    auth_users[str(auth_user.get("id"))] = auth_user
                if len(users) < 100:
                    break
                page += 1
    except UserInvitationError:
        raise
    except (httpx.HTTPError, ValueError, TypeError) as error:
        raise UserInvitationError(502, "No pudimos cargar las cuentas del equipo.") from error

    return [
        {
            "id": profile.user_id,
            "email": auth_users.get(str(profile.user_id), {}).get("email"),
            "full_name": profile.full_name,
            "role": profile.role,
            "active": profile.active,
            "created_at": profile.created_at,
        }
        for profile in profiles
    ]


async def update_team_member(
    *,
    user_id: UUID,
    actor_user_id: UUID,
    changes: dict,
    session: Session,
    settings: Settings,
) -> dict:
    """Edit a staff profile, or deactivate/reactivate its Auth account."""
    profile = session.get(Profile, user_id)
    if profile is None or profile.role not in {"admin", "operator"}:
        raise UserInvitationError(404, "No encontramos a esa persona del equipo.")
    removes_own_admin_access = (
        changes.get("active") is False or changes.get("role") == "operator"
    )
    if user_id == actor_user_id and removes_own_admin_access:
        raise UserInvitationError(
            409,
            "No puedes desactivar ni quitarte el acceso de administrador.",
        )

    next_role = changes.get("role", profile.role)
    next_active = changes.get("active", profile.active)
    if profile.role == "admin" and profile.active and (next_role != "admin" or not next_active):
        active_admins = session.scalars(
            select(Profile.user_id)
            .where(Profile.role == "admin", Profile.active.is_(True))
            .with_for_update()
        ).all()
        if len(active_admins) <= 1:
            raise UserInvitationError(409, "Debe quedar al menos un administrador activo.")

    old_values = {
        "full_name": profile.full_name,
        "role": profile.role,
        "active": profile.active,
    }
    if "full_name" in changes:
        profile.full_name = changes["full_name"]
    profile.role = next_role
    profile.active = next_active

    if next_active != old_values["active"]:
        headers = _admin_headers(settings)
        auth_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users/{user_id}"
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                response = await client.put(
                    auth_url,
                    headers=headers,
                    json={"ban_duration": "none" if next_active else "876000h"},
                )
        except httpx.HTTPError as error:
            raise UserInvitationError(
                502,
                "No pudimos actualizar el acceso de esa cuenta.",
            ) from error
        if response.status_code >= 400:
            raise UserInvitationError(502, "Supabase no pudo actualizar el acceso de esa cuenta.")

    new_values = {
        "full_name": profile.full_name,
        "role": profile.role,
        "active": profile.active,
    }
    action = (
        "user.activated" if next_active else "user.deactivated"
    ) if next_active != old_values["active"] else (
        "user.role_changed" if next_role != old_values["role"] else "user.profile_updated"
    )
    session.add(
        AuditLog(
            actor_user_id=actor_user_id,
            action=action,
            entity_type="user_role",
            entity_id=user_id,
            old_values=old_values,
            new_values=new_values,
        )
    )
    try:
        session.commit()
    except Exception as error:
        session.rollback()
        if next_active != old_values["active"]:
            try:
                async with httpx.AsyncClient(timeout=20) as client:
                    await client.put(
                        auth_url,
                        headers=headers,
                        json={"ban_duration": "none" if old_values["active"] else "876000h"},
                    )
            except httpx.HTTPError:
                pass
        raise UserInvitationError(500, "No pudimos guardar los cambios del equipo.") from error
    return {
        "id": profile.user_id,
        "email": None,
        "full_name": profile.full_name,
        "role": profile.role,
        "active": profile.active,
        "created_at": profile.created_at,
    }


async def invite_user(
    *,
    email: str,
    full_name: str,
    role: str,
    actor_user_id: UUID | None,
    session: Session,
    settings: Settings,
) -> dict[str, str]:
    if not settings.supabase_url or not settings.supabase_secret_key:
        raise UserInvitationError(
            503,
            "Las invitaciones no están configuradas en el servidor.",
        )

    secret_key = settings.supabase_secret_key.get_secret_value()
    invite_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/invite"
    headers = {
        "apikey": secret_key,
        "Authorization": f"Bearer {secret_key}",
    }
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                invite_url,
                params={"redirect_to": settings.supabase_invite_redirect_url},
                headers=headers,
                json={"email": email, "data": {"full_name": full_name}},
            )
    except httpx.HTTPError as error:
        raise UserInvitationError(
            502,
            "No pudimos conectar con el servicio de invitaciones.",
        ) from error

    if response.status_code in {400, 422}:
        raise UserInvitationError(
            409,
            "No se pudo invitar ese correo. Verifica que no tenga ya una cuenta.",
        )
    if response.status_code >= 400:
        raise UserInvitationError(
            502,
            "El servicio de correo no pudo enviar la invitación.",
        )

    try:
        user_id = UUID(response.json()["id"])
    except (ValueError, KeyError, TypeError):
        raise UserInvitationError(
            502,
            "La invitación se envió, pero no pudimos completar el perfil.",
        ) from None

    profile = session.get(Profile, user_id)
    if profile is None:
        raise UserInvitationError(
            502,
            "La invitación se envió, pero no pudimos completar el perfil.",
        )

    previous_role = profile.role
    profile.role = role
    profile.full_name = full_name
    session.add(
        AuditLog(
            actor_user_id=actor_user_id,
            action="user.invited",
            entity_type="user_role",
            entity_id=user_id,
            old_values={"role": previous_role},
            new_values={"role": role},
        )
    )
    session.commit()
    return {"email": email, "full_name": full_name, "role": role}
