# app/presentation/api/routers/auth.py
from fastapi import APIRouter, Depends, status

from app.application.use_cases.auth.confirm_password_reset import ConfirmPasswordResetUseCase
from app.application.use_cases.auth.login import LoginUseCase
from app.application.use_cases.auth.logout import LogoutUseCase
from app.application.use_cases.auth.refresh_token import RefreshTokenUseCase
from app.application.use_cases.auth.register_user import RegisterUserUseCase
from app.application.use_cases.auth.request_password_reset import RequestPasswordResetUseCase
from app.application.use_cases.auth.verify_token import VerifyTokenUseCase
from app.domain.entities.user import User
from app.presentation.api.dependencies import (
    get_confirm_password_reset_use_case,
    get_current_user,
    get_login_use_case,
    get_logout_use_case,
    get_refresh_token_use_case,
    get_register_use_case,
    get_request_password_reset_use_case,
    get_verify_token_use_case,
)
from app.presentation.api.schemas.auth import (
    LoginIn,
    LogoutIn,
    RegisterIn,
    TokenRefreshIn,
    TokenRefreshOut,
    TokenResponse,
    TokenVerifyIn,
)
from app.presentation.api.schemas.password_reset import PasswordResetConfirmIn, PasswordResetRequestIn
from app.presentation.api.schemas.user import UserOut
from tests.test_auth import _register

router = APIRouter(prefix="/auth", tags=["auth"])


def _to_token_response(resultado) -> TokenResponse:
    return TokenResponse(
        access=resultado.access,
        refresh=resultado.refresh,
        user_id=resultado.user.id,
        username=resultado.user.username,
        email=resultado.user.email,
        is_staff=resultado.user.is_staff,
    )


@router.post("/register/", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterIn,
    use_case: RegisterUserUseCase = Depends(get_register_use_case),
) -> TokenResponse:
    resultado = use_case.execute(payload.username, payload.email, payload.password, payload.password2)
    return _to_token_response(resultado)


@router.post("/login/", response_model=TokenResponse)
def login(
    payload: LoginIn,
    use_case: LoginUseCase = Depends(get_login_use_case),
) -> TokenResponse:
    resultado = use_case.execute(payload.username, payload.password)
    return _to_token_response(resultado)


@router.get("/me/", response_model=UserOut)
def me(usuario: User = Depends(get_current_user)) -> User:
    return usuario


@router.post("/token/refresh/", response_model=TokenRefreshOut)
def refresh_token(
    payload: TokenRefreshIn,
    use_case: RefreshTokenUseCase = Depends(get_refresh_token_use_case),
) -> TokenRefreshOut:
    resultado = use_case.execute(payload.refresh)
    return TokenRefreshOut(access=resultado.access, refresh=resultado.refresh)


@router.post("/token/verify/", status_code=status.HTTP_200_OK)
def verify_token(
    payload: TokenVerifyIn,
    use_case: VerifyTokenUseCase = Depends(get_verify_token_use_case),
) -> dict:
    use_case.execute(payload.token)
    return {}


@router.post("/logout/", response_model=None)
def logout(
    payload: LogoutIn,
    usuario: User = Depends(get_current_user),
    use_case: LogoutUseCase = Depends(get_logout_use_case),
) -> dict:
    mensaje = use_case.execute(payload.refresh)
    return {"message": mensaje}

# tests/test_auth.py — se añade al final del archivo de la página 6
def test_me_requiere_token_valido(client):
    _register(client)
    login = client.post("/api/auth/login/", json={"username": "ana", "password": "clave12345"})
    access = login.json()["access"]
    response = client.get("/api/auth/me/", headers={"Authorization": f"Bearer {access}"})
    assert response.status_code == 200
    assert response.json()["username"] == "ana"


def test_me_sin_token_falla(client):
    response = client.get("/api/auth/me/")
    assert response.status_code in (401, 403)


def test_refresh_rota_el_token_y_blacklistea_el_anterior(client):
    _register(client)
    login = client.post("/api/auth/login/", json={"username": "ana", "password": "clave12345"})
    refresh = login.json()["refresh"]

    primero = client.post("/api/auth/token/refresh/", json={"refresh": refresh})
    assert primero.status_code == 200
    assert "access" in primero.json()

    reuso = client.post("/api/auth/token/refresh/", json={"refresh": refresh})
    assert reuso.status_code == 401
    assert reuso.json() == {"detail": "Token is invalid or expired."}


def test_verify_token_valido_e_invalido(client):
    _register(client)
    login = client.post("/api/auth/login/", json={"username": "ana", "password": "clave12345"})
    access = login.json()["access"]

    ok = client.post("/api/auth/token/verify/", json={"token": access})
    assert ok.status_code == 200
    assert ok.json() == {}

    mal = client.post("/api/auth/token/verify/", json={"token": "no-es-un-jwt"})
    assert mal.status_code == 401


def test_logout_requiere_refresh(client):
    _register(client)
    login = client.post("/api/auth/login/", json={"username": "ana", "password": "clave12345"})
    access = login.json()["access"]

    sin_refresh = client.post(
        "/api/auth/logout/",
        json={},
        headers={"Authorization": f"Bearer {access}"},
    )
    assert sin_refresh.status_code == 400
    assert sin_refresh.json() == {"error": "Refresh token is required."}


def test_logout_exitoso_y_reuso_falla(client):
    _register(client)
    login = client.post("/api/auth/login/", json={"username": "ana", "password": "clave12345"})
    access = login.json()["access"]
    refresh = login.json()["refresh"]

    ok = client.post(
        "/api/auth/logout/",
        json={"refresh": refresh},
        headers={"Authorization": f"Bearer {access}"},
    )
    assert ok.status_code == 200
    assert ok.json() == {"message": "Session closed successfully."}

    reuso = client.post(
        "/api/auth/logout/",
        json={"refresh": refresh},
        headers={"Authorization": f"Bearer {access}"},
    )
    assert reuso.status_code == 400
    assert reuso.json() == {"error": "Token is invalid or expired."}
    
    
    
    
# app/presentation/api/routers/auth.py — se añade al final

@router.post("/password-reset/")
def request_password_reset(
    payload: PasswordResetRequestIn,
    use_case: RequestPasswordResetUseCase = Depends(get_request_password_reset_use_case),
) -> dict:
    return use_case.execute(payload.email)


@router.post("/password-reset/confirm/")
def confirm_password_reset(
    payload: PasswordResetConfirmIn,
    use_case: ConfirmPasswordResetUseCase = Depends(get_confirm_password_reset_use_case),
) -> dict:
    return use_case.execute(payload.uid, payload.token, payload.new_password, payload.new_password2)