from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Union

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.user import UserCreate, UserLogin, UserResponse, Token
from app.services.auth_service import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(user_in: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new customer, agent, or administrator."""
    return await auth_service.register(db, user_in)

@router.post("/login", response_model=Token)
async def login(
    response: Response,
    login_data: UserLogin,
    db: AsyncSession = Depends(get_db)
):
    """Authenticate with JSON payload and receive JWT access and refresh tokens."""
    token = await auth_service.authenticate(db, login_data)
    # Set cookie for seamless dashboard session
    response.set_cookie(
        key="access_token",
        value=f"Bearer {token.access_token}",
        httponly=False,
        max_age=86400,
        samesite="lax"
    )
    return token

@router.post("/token", response_model=Token)
async def login_form(
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db)
):
    """OAuth2 compatible token login for Swagger UI documentation."""
    login_data = UserLogin(email=form_data.username, password=form_data.password)
    token = await auth_service.authenticate(db, login_data)
    response.set_cookie(
        key="access_token",
        value=f"Bearer {token.access_token}",
        httponly=False,
        max_age=86400,
        samesite="lax"
    )
    return token

@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """Retrieve details of the authenticated caller."""
    return current_user

@router.post("/logout")
async def logout(response: Response):
    """Clear session cookie."""
    response.delete_cookie("access_token")
    return {"message": "Successfully logged out"}
