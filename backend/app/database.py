import os 
from pathlib import Path

from sqlmodel import SQLModel, create_engine, Session

# 支持通过环境变量覆盖路径（方便未来挂载持久化磁盘）
DB_DIR = Path(os.getenv("DATA_DIR", "./data"))
DB_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_URL = f"sqlite:///{DB_DIR}/etl_records.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)


def init_db():
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session
