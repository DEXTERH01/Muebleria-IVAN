"""Protected auth endpoints: identity and role verification.

/api/v1/auth/me returns the authenticated user's profile fields that the
frontend needs without exposing PII that it does not need.
"""

from collections import defaultdict, deque
from datetime import datetime
from re import fullmatch
from threading import Lock
from time import monotonic
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import Settings, get_settings
from app.core.security import CurrentUser, get_current_user
from app.services.customer_registration import CustomerRegistrationError, register_customer

router = APIRouter(prefix="/auth", tags=["auth"])
_registration_times: dict[str, deque[float]] = defaultdict(deque)
_registration_rate_limit_lock = Lock()


def _camel(field: str) -> str:
    parts = field.split("_")
    return parts[0] + "".join(p.title() for p in parts[1:])


class MeData(BaseModel):
    model_config = ConfigDict(alias_generator=_camel, populate_by_name=True)

    user_id: UUID
    role: str
    full_name: str | None = Field(default=None)
    phone: str | None = Field(default=None)
    created_at: datetime | None = Field(default=None)


class MeResponse(BaseModel):
    data: MeData


class CustomerRegistrationRequest(BaseModel):
    model_config = ConfigDict(alias_generator=_camel, populate_by_name=True)

    email: str = Field(min_length=6, max_length=254)
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=2, max_length=120)

    @field_validator("email")
    @classmethod
    def validate_gmail(cls, value: str) -> str:
        email = value.strip().lower()
        local, separator, domain = email.partition("@")
        base, _, alias = local.partition("+")
        valid_base = bool(fullmatch(r"[a-z0-9](?:[a-z0-9.]*[a-z0-9])?", base))
        valid_alias = not alias or bool(fullmatch(r"[a-z0-9._-]+", alias))
        if (
            not separator
            or domain != "gmail.com"
            or not valid_base
            or not valid_alias
            or ".." in base
        ):
            raise ValueError("Ingresa un correo válido terminado en @gmail.com.")
        return email

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        name = " ".join(value.split())
        if len(name) < 2:
            raise ValueError("Ingresa tu nombre completo.")
        return name


class CustomerRegistrationData(BaseModel):
    model_config = ConfigDict(alias_generator=_camel, populate_by_name=True)

    user_id: UUID
    email: str
    full_name: str
    role: str


class CustomerRegistrationResponse(BaseModel):
    data: CustomerRegistrationData
    message: str = "Cuenta de cliente creada."


def _registration_client_key(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "").split(",", maxsplit=1)[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else "unknown"


def _check_registration_rate_limit(client_key: str, limit: int) -> None:
    now = monotonic()
    with _registration_rate_limit_lock:
        timestamps = _registration_times[client_key]
        while timestamps and timestamps[0] <= now - 3600:
            timestamps.popleft()
        if len(timestamps) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Has creado demasiadas cuentas. Inténtalo nuevamente más tarde.",
            )
        timestamps.append(now)


@router.post(
    "/register",
    response_model=CustomerRegistrationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar cliente sin confirmación por correo",
)
async def create_customer_account(
    payload: CustomerRegistrationRequest,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> CustomerRegistrationResponse:
    _check_registration_rate_limit(
        _registration_client_key(request),
        settings.customer_registration_requests_per_hour,
    )
    try:
        data = await register_customer(
            email=payload.email,
            password=payload.password,
            full_name=payload.full_name,
            settings=settings,
        )
    except CustomerRegistrationError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error
    return CustomerRegistrationResponse(data=CustomerRegistrationData(**data))


@router.get("/me", response_model=MeResponse, summary="Perfil del usuario autenticado")
def me(user: Annotated[CurrentUser, Depends(get_current_user)]) -> MeResponse:
    """Return the authenticated user's public profile fields.

    All fields are loaded by get_current_user in a single DB query so this
    handler requires no additional database access.
    """
    return MeResponse(
        data=MeData(
            user_id=user.user_id,
            role=user.role,
            full_name=user.full_name,
            phone=user.phone,
            created_at=user.created_at,
        )
    )
