from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
from authlib.integrations.starlette_client import OAuth
from starlette.requests import Request
from fastapi.responses import RedirectResponse
from app.db import get_db
from app.models import User
from app.security import hash_password, verify_password, make_token
from app.config import settings

router=APIRouter(prefix="/auth",tags=["Authentication"])
oauth=OAuth()
if settings.google_client_id and settings.google_client_secret:
    oauth.register(
        name="google",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={"scope":"openid email profile"},
    )

class RegisterIn(BaseModel):
    email: EmailStr
    password: str
    full_name: str
class LoginIn(BaseModel):
    email: EmailStr
    password: str

@router.post("/register")
def register(data:RegisterIn, db:Session=Depends(get_db)):
    if len(data.password)<8: raise HTTPException(400,"Password must be at least 8 characters")
    if db.query(User).filter_by(email=data.email).first(): raise HTTPException(409,"Email already registered")
    # Public registration is always patient; doctor/staff/management roles are provisioned separately.
    user=User(email=data.email,password_hash=hash_password(data.password),full_name=data.full_name,role="patient")
    db.add(user); db.commit(); db.refresh(user)
    return {"access_token":make_token(user),"token_type":"bearer","role":user.role}

@router.post("/login")
def login(data:LoginIn, db:Session=Depends(get_db)):
    user=db.query(User).filter_by(email=data.email).first()
    if not user or not user.password_hash or not verify_password(data.password,user.password_hash):
        raise HTTPException(401,"Incorrect email or password")
    if not user.is_active: raise HTTPException(403,"Account inactive")
    return {"access_token":make_token(user),"token_type":"bearer","role":user.role}

@router.get("/google")
async def google_login(request:Request):
    if not settings.google_client_id or not settings.google_client_secret:
        raise HTTPException(503,"Google OAuth credentials are not configured")
    return await oauth.google.authorize_redirect(request,settings.google_redirect_uri)

@router.get("/google/callback")
async def google_callback(request:Request, db:Session=Depends(get_db)):
    if not settings.google_client_id or not settings.google_client_secret:
        raise HTTPException(503,"Google OAuth credentials are not configured")
    token=await oauth.google.authorize_access_token(request)
    info=token.get("userinfo")
    if not info:
        info=await oauth.google.parse_id_token(request,token)
    if not info or not info.get("email") or not info.get("email_verified"):
        raise HTTPException(401,"Google account email must be verified")
    email=info["email"].lower()
    user=db.query(User).filter_by(email=email).first()
    if not user:
        user=User(email=email,full_name=info.get("name",""),role="patient",google_sub=info.get("sub"))
        db.add(user); db.commit(); db.refresh(user)
    elif user.google_sub and user.google_sub != info.get("sub"):
        raise HTTPException(409,"Google identity does not match this account")
    elif not user.google_sub:
        user.google_sub=info.get("sub"); db.commit()
    access=make_token(user)
    # Demo redirect; production should exchange a one-time code rather than expose a JWT in the URL.
    return RedirectResponse(url=f"http://localhost:5173/auth/callback#access_token={access}&role={user.role}")
