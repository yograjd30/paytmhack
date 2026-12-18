"""Identity repository (DB access only)."""

from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.identity.models import RefreshToken, User


class IdentityRepository:
    """Data-access layer for users and refresh tokens."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_user_by_id(self, user_id: str) -> User | None:
        """Fetch user by ID."""
        return self.db.get(User, user_id)

    def get_user_by_email_hash(self, email_hash: str) -> User | None:
        """Fetch user by HMAC email hash."""
        stmt = select(User).where(User.email_hash == email_hash)
        return self.db.execute(stmt).scalar_one_or_none()

    def create_user(self, user: User) -> User:
        """Persist a new user."""
        self.db.add(user)
        self.db.flush()
        return user

    def create_refresh_token(self, token: RefreshToken) -> RefreshToken:
        """Persist a new refresh token record."""
        self.db.add(token)
        self.db.flush()
        return token

    def get_refresh_token(self, jti: str) -> RefreshToken | None:
        """Fetch refresh token by JTI."""
        return self.db.get(RefreshToken, jti)

    def revoke_family(self, family_id: str) -> None:
        """Revoke all active tokens in a refresh token family."""
        stmt = (
            update(RefreshToken)
            .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
        self.db.execute(stmt)
