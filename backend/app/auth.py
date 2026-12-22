from collections import defaultdict, deque
from datetime import UTC, date, datetime, timedelta
from threading import Lock
from time import monotonic
from typing import Annotated

import jwt
from argon2 import PasswordHasher
from fastapi import Depends, HTTPException, Request

from .config import JWT_SECRET, SECURE
from .database import DB
from .models import User

hasher = PasswordHasher()
attempts = defaultdict(deque)
lock = Lock()


def limit(key, cap=12, window=60):
    with lock:
        t = monotonic()
        queue = attempts[key]
        while queue and t - queue[0] >= window:
            queue.popleft()
        if len(queue) >= cap:
            raise HTTPException(
                429, f"Please try again in {max(1, int(window - t + queue[0]) + 1)} seconds."
            )
        queue.append(t)


def touch(user):
    today = date.today()
    if today != user.last_active_date:
        user.current_streak = (
            user.current_streak + 1 if user.last_active_date == today - timedelta(days=1) else 1
        )
        user.last_active_date = today


def signin(db, user, response):
    touch(user)
    db.commit()
    expiry = timedelta(days=7 if user.demo else 30)
    token = jwt.encode(
        {
            "sub": str(user.id),
            "ver": user.session_version,
            "email": user.email,
            "exp": datetime.now(UTC) + expiry,
        },
        JWT_SECRET,
        algorithm="HS256",
    )
    response.set_cookie(
        "careerly",
        token,
        httponly=True,
        secure=SECURE,
        samesite="lax",
        max_age=int(expiry.total_seconds()),
    )
    return {"ok": True}


def current(request: Request, db: DB):
    try:
        claims = jwt.decode(
            request.cookies.get("careerly", ""),
            JWT_SECRET,
            algorithms=["HS256"],
            options={"require": ["exp", "sub", "ver", "email"]},
        )
        user = db.get(User, int(claims["sub"]))
        if user and user.session_version == claims["ver"] and user.email == claims["email"]:
            if user.last_active_date != date.today():
                touch(user)
                db.commit()
            return user
    except (ValueError, jwt.InvalidTokenError, TypeError):
        pass
    raise HTTPException(401, "Please sign in.")


ActiveUser = Annotated[User, Depends(current)]
