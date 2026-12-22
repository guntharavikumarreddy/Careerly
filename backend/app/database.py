from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.orm import Session as DatabaseSession

from .config import DB_URL


class Base(DeclarativeBase):
    pass


engine = create_engine(
    DB_URL,
    pool_pre_ping=True,
    **(
        {"connect_args": {"check_same_thread": False, "timeout": 20}}
        if DB_URL.startswith("sqlite")
        else {}
    ),
)
if DB_URL.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def setup(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")


Session = sessionmaker(engine, expire_on_commit=False)


def database():
    with Session() as session:
        yield session


DB = Annotated[DatabaseSession, Depends(database)]
