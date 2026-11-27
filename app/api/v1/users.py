from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_admin, require_agent_or_admin
from app.models.user import User, UserRole
from app.schemas.user import UserResponse, UserUpdate

router = APIRouter(prefix="/users", tags=["Users"])

@router.get("/agents", response_model=List[UserResponse])
async def list_agents(
    current_user: User = Depends(require_agent_or_admin),
    db: AsyncSession = Depends(get_db)
):
    """List all agents and admins for assignment selection."""
    query = select(User).where(User.role.in_([UserRole.AGENT, UserRole.ADMIN]), User.is_active == True)
    result = await db.execute(query)
    users = result.scalars().all()
    return [UserResponse.model_validate(u) for u in users]

@router.get("", response_model=List[UserResponse])
async def list_all_users(
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Administrator view of all platform users."""
    query = select(User).order_by(User.id.asc())
    result = await db.execute(query)
    users = result.scalars().all()
    return [UserResponse.model_validate(u) for u in users]

@router.patch("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    user_update: UserUpdate,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Administrator update of user roles or account status."""
    query = select(User).where(User.id == user_id)
    result = await db.execute(query)
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if user_update.full_name is not None:
        user.full_name = user_update.full_name
    if user_update.role is not None:
        user.role = user_update.role
    if user_update.is_active is not None:
        user.is_active = user_update.is_active
    if user_update.avatar_url is not None:
        user.avatar_url = user_update.avatar_url

    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)
