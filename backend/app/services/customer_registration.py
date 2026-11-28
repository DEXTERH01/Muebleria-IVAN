"""Create confirmed customer identities through Supabase Auth Admin."""

from uuid import UUID

import httpx

from app.core.config import Settings


class CustomerRegistrationError(Exception):
    """A registration failure safe to expose to the public client."""

    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        self.message = message
        super().__init__(message)


async def register_customer(
    *,
    email: str,
    password: str,
    full_name: str,
    settings: Settings,
) -> dict[str, str]:
    """Create a confirmed Auth user; the database trigger creates its customer profile."""
    if not settings.supabase_url or not settings.supabase_secret_key:
        raise CustomerRegistrationError(
            503,
            "El registro de clientes no está configurado en el servidor.",
        )

    secret_key = settings.supabase_secret_key.get_secret_value()
    users_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users"
    headers = {
        "apikey": secret_key,
        "Authorization": f"Bearer {secret_key}",
    }
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                users_url,
                headers=headers,
                json={
                    "email": email,
                    "password": password,
                    "email_confirm": True,
                    "user_metadata": {"full_name": full_name},
                },
            )
    except httpx.HTTPError as error:
        raise CustomerRegistrationError(
            502,
            "No pudimos conectar con el servicio de registro.",
        ) from error

    if response.status_code == 429:
        raise CustomerRegistrationError(
            429,
            "Hay demasiados registros en este momento. Inténtalo más tarde.",
        )
    if response.status_code in {400, 409, 422}:
        try:
            provider_message = str(response.json()).lower()
        except ValueError:
            provider_message = ""
        account_exists = any(
            marker in provider_message for marker in ("already", "registered", "exists")
        )
        if account_exists:
            raise CustomerRegistrationError(
                409,
                "Ya existe una cuenta con este correo Gmail.",
            )
        raise CustomerRegistrationError(
            422,
            "No pudimos registrar esas credenciales. Revisa el correo y la contraseña.",
        )
    if response.status_code >= 400:
        raise CustomerRegistrationError(
            502,
            "El servicio de registro no está disponible en este momento.",
        )

    try:
        user_id = UUID(response.json()["id"])
    except (ValueError, KeyError, TypeError):
        raise CustomerRegistrationError(
            502,
            "La cuenta se creó, pero no pudimos verificar su perfil.",
        ) from None

    return {
        "user_id": str(user_id),
        "email": email,
        "full_name": full_name,
        "role": "customer",
    }
