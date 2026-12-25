from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.user import User
from app.schemas.auth import (
    SignupRequest,
    TokenResponse,
    LoginRequest
)
from app.core.security import hash_password, verify_password, create_access_token
import logging
from fastapi import HTTPException, status
from app.core.config import settings

logger = logging.getLogger(__name__)

async def signup_user(db: AsyncSession, data:SignupRequest,) -> User:
    try:

            normalization_email = str(data.email).strip().lower()
        
            result = await db.execute(
                select(User).where(User.email == normalization_email)
            )
        
            if result.scalar_one_or_none():
                raise ValueError("An account with this email already exists.")
        
            user = User(
                email = normalization_email,
                display_name= data.display_name.strip(),
                password_hash =hash_password(data.password)
            )
        
            db.add(user)

            await db.commit()


    except IntegrityError:
        await db.rollback()
        raise ValueError("An account with this email exists.")
    await db.refresh(user)
    return user

async def login_user(db: AsyncSession, data: LoginRequest) -> TokenResponse:
    try:
          normalized_email = str(data.email).strip().lower()

          result = await db.execute(
               select(User).where(User.email == normalized_email)
          )

          user = result.scalar_one_or_none()

          if (user is None or user.password_hash is None or not verify_password(data.password, user.password_hash)):
               raise ValueError("Invalid Email or password.")

          token = create_access_token(user.id)

          return TokenResponse(
               access_token=token,
               expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
          ) 

    except Exception as e:
         logger.error(f"Unexpected error: {e}", exc_info=True)

         raise HTTPException(
              status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
              detail=f"Internal Server Error: {str(e)}"
         )