from datetime import datetime, timedelta, timezone
from jose import jwt
from passlib.context import CryptContext
from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.config import settings
from app.db import get_db
from sqlalchemy.orm import Session
from app.models import User
pwd=CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer=HTTPBearer(auto_error=False)
def hash_password(password:str)->str: return pwd.hash(password)
def verify_password(password:str, hashed:str)->bool: return pwd.verify(password, hashed)
def make_token(user:User):
    exp=datetime.now(timezone.utc)+timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode({"sub":user.email,"role":user.role,"exp":exp},settings.secret_key,algorithm="HS256")
def current_user(creds:HTTPAuthorizationCredentials=Depends(bearer), db:Session=Depends(get_db)):
    if not creds: raise HTTPException(401,"Authentication required")
    try: payload=jwt.decode(creds.credentials,settings.secret_key,algorithms=["HS256"])
    except Exception: raise HTTPException(401,"Invalid or expired token")
    user=db.query(User).filter(User.email==payload.get("sub"),User.is_active==True).first()
    if not user: raise HTTPException(401,"User not found or inactive")
    return user
def require_roles(*roles):
    def guard(user:User=Depends(current_user)):
        if user.role not in roles: raise HTTPException(403,"This workspace is not available to your account")
        return user
    return guard
