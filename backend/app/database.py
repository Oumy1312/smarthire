from collections.abc import Generator

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import database_url

SQLITE = database_url().startswith("sqlite")
CONNECT_ARGS = {"check_same_thread": False} if SQLITE else {}
engine = create_engine(database_url(), connect_args=CONNECT_ARGS)

if SQLITE:

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def ensure_schema() -> None:
    """Crée les tables, puis ajoute l'accord d'entretien sur une base déjà existante."""
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    if "applications" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("applications")}
    statements: list[str] = []
    if "interview_granted" not in columns:
        default = "0" if engine.dialect.name == "sqlite" else "false"
        statements.append(
            f"ALTER TABLE applications ADD COLUMN interview_granted BOOLEAN NOT NULL DEFAULT {default}"
        )
    if "interview_granted_at" not in columns:
        statements.append("ALTER TABLE applications ADD COLUMN interview_granted_at DATETIME")
    if not statements:
        return
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
