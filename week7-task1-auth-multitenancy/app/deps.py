from dataclasses import dataclass

from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

from app.database import tenant_session
from app.security import decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")  # missing token -> 401


@dataclass
class CurrentUser:
    username: str
    tenant_id: int
    role: str


def get_current_user(token: str = Depends(oauth2_scheme)) -> CurrentUser:
    payload = decode_token(token)
    sub, tenant_id = payload.get("sub"), payload.get("tenant_id")
    if sub is None or tenant_id is None:
        raise HTTPException(401, "Invalid token", headers={"WWW-Authenticate": "Bearer"})
    return CurrentUser(sub, int(tenant_id), payload.get("role", "user"))


def require_role(*roles: str):
    def checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in roles:
            raise HTTPException(403, "Forbidden: wrong role")
        return user
    return checker


def get_tenant_db(user: CurrentUser = Depends(get_current_user)):
    db = tenant_session(user.tenant_id)  # sets app.tenant_id for RLS
    try:
        yield db
    finally:
        db.close()