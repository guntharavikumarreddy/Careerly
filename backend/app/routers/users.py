from datetime import date
from secrets import token_hex

from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, HTTPException, Request, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .. import config
from ..auth import ActiveUser, hasher, limit, signin
from ..database import DB
from ..models import ProfilePhoto, User
from ..schemas import Login, Register, Settings
from ..services.demo import create_sample
from ..services.photos import avatar_jpeg
from ..services import windows_voice
from .voice import forget

router = APIRouter()


@router.post("/auth/register")
def register(payload: Register, request: Request, response: Response, db: DB):
    limit(("register", request.client.host), 8)
    user = User(
        **payload.model_dump(exclude={"password"}), password_hash=hasher.hash(payload.password)
    )
    db.add(user)
    try:
        db.flush()
        return signin(db, user, response)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists. Try signing in.")


@router.post("/auth/login")
def login(payload: Login, request: Request, response: Response, db: DB):
    limit(("login", request.client.host), 15)
    user = db.scalar(select(User).where(User.email == payload.email, ~User.demo))
    if user:
        try:
            if hasher.verify(user.password_hash, payload.password):
                return signin(db, user, response)
        except (VerificationError, InvalidHashError):
            pass
    raise HTTPException(401, "Email or password is incorrect.")


@router.post("/auth/demo")
def demo(request: Request, response: Response, db: DB):
    if not config.ALLOW_DEMO:
        raise HTTPException(403, "Demo mode is disabled.")
    limit(("demo", request.client.host), 12)
    return signin(db, create_sample(db), response)


@router.post("/auth/logout")
def logout(response: Response, user: ActiveUser, db: DB):
    forget(user)
    if user.demo:
        db.delete(user)
    else:
        user.session_version += 1
    db.commit()
    response.delete_cookie("careerly")
    return {"ok": True}


@router.get("/profile")
def profile(user: ActiveUser, db: DB):
    version = db.scalar(select(ProfilePhoto.version).where(ProfilePhoto.user_id == user.id))
    return {
        "photo": "/api/profile/photo?v=" + version if version else None,
        "id": user.id,
        "name": user.name,
        "email": None if user.demo else user.email,
        "role_level": user.role_level,
        "streak": user.current_streak,
        "demo": user.demo,
        "gemini": user.gemini,
        "available": bool(config.GEMINI_KEY),
        "windows": windows_voice.AVAILABLE,
        "today": date.today(),
    }


@router.put("/profile")
def settings(settings: Settings, user: ActiveUser, db: DB):
    if settings.gemini and (user.demo or not config.GEMINI_KEY):
        raise HTTPException(
            400, "Create an account and configure the server's Gemini API key first."
        )
    for k, v in settings.model_dump().items():
        setattr(user, k, v)
    db.commit()
    return profile(user, db)


@router.get("/profile/photo")
def get_photo(user: ActiveUser, db: DB, v: str = ""):
    photo = db.get(ProfilePhoto, user.id)
    if not photo or (v and photo.version != v):
        raise HTTPException(404, "Profile photo not found.")
    return Response(
        photo.image,
        media_type="image/jpeg",
        headers={"Cross-Origin-Resource-Policy": "same-origin"},
    )


@router.post("/profile/photo")
def upload_photo(file: UploadFile, user: ActiveUser, db: DB):
    limit(("photo", user.id), 10)
    image = avatar_jpeg(file.file.read(5 * 1024 * 1024 + 1))
    photo = db.get(ProfilePhoto, user.id) or ProfilePhoto(user_id=user.id)
    photo.image = image
    photo.version = token_hex(12)
    db.add(photo)
    db.commit()
    return profile(user, db)


@router.delete("/profile/photo")
def remove_photo(user: ActiveUser, db: DB):
    photo = db.get(ProfilePhoto, user.id)
    if photo:
        db.delete(photo)
        db.commit()
    return profile(user, db)


@router.delete("/profile")
def remove(response: Response, user: ActiveUser, db: DB):
    forget(user)
    db.delete(user)
    db.commit()
    response.delete_cookie("careerly")
    return {"ok": True}
