# app/routers/auth.py — POST /auth/token

from datetime import timedelta

from fastapi import APIRouter, HTTPException, status

from app.auth import authenticate_user, create_access_token
from app.config import get_settings
from app.schemas import TokenRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["Auth"])
settings = get_settings()


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="Obtain a JWT access token",
    description=(
        "Submit username + password. Returns a Bearer token valid for "
        "`JWT_EXPIRE_MINUTES` (default 60 min).\n\n"
        "**MVP seed users:** `admin` / `operator` / `field_tech` — "
        "passwords are set via environment variables (see `.env.example`)."
    ),
)
async def login(body: TokenRequest) -> TokenResponse:
    user = authenticate_user(body.username, body.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(
        data={"sub": user["username"], "role": user["role"]},
        expires_delta=timedelta(minutes=settings.jwt_expire_minutes),
    )

    return TokenResponse(
        access_token=token,
        expires_in=settings.jwt_expire_minutes * 60,
    )
