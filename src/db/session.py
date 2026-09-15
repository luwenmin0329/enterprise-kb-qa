"""
数据库连接与会话管理（M2-1）

职责：按 .env 的 DB_TYPE 构建引擎（Demo 默认 SQLite，生产可切 PostgreSQL），
提供会话工厂与上下文管理器，供 init 脚本 / MCP 工具 / API 层统一使用。

对应文档：SDD-SUPPLEMENT 1.4（Demo 用 SQLite、代码可切换）/ SDD 11.3（DB_* 配置项）

设计约定：
- SQLite 路径取 settings.db_path（相对项目根），自动创建父目录
- PostgreSQL 连接项（DB_HOST 等）不在 A 冻结的 settings.py 里，
  切换时直接从环境变量读取（SDD 11.3 已定义这些变量名），避免改公共配置文件
- 引擎/会话工厂懒加载单例，import 本模块不产生连接（脚本安全）
"""
import os
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.config.settings import BASE_DIR, settings
from src.db.models import Base


def get_database_url() -> str:
    """根据 DB_TYPE 组装数据库连接 URL。

    - sqlite（Demo 默认）：文件路径 = 项目根 / settings.db_path
    - postgresql（生产）：从环境变量读 DB_HOST/DB_PORT/DB_NAME/DB_USER/DB_PASSWORD
    """
    db_type = settings.db_type.lower()
    if db_type == "sqlite":
        db_file = (BASE_DIR / settings.db_path).resolve()
        db_file.parent.mkdir(parents=True, exist_ok=True)  # 首次运行自动建 data/ 目录
        return f"sqlite+pysqlite:///{db_file}"
    if db_type == "postgresql":
        host = os.getenv("DB_HOST", "localhost")
        port = os.getenv("DB_PORT", "5432")
        name = os.getenv("DB_NAME", "zhida")
        user = os.getenv("DB_USER", "postgres")
        password = os.getenv("DB_PASSWORD", "")
        return f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{name}"
    raise ValueError(f"不支持的 DB_TYPE: {settings.db_type}（仅支持 sqlite / postgresql）")


# ── 懒加载单例：import 本模块不会真正建连接 ──
_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    """获取全局引擎（首次调用时创建）。"""
    global _engine
    if _engine is None:
        url = get_database_url()
        kwargs: dict = {"future": True}
        if url.startswith("sqlite"):
            # SQLite 默认禁止跨线程复用连接，FastAPI 多线程场景需要放开
            kwargs["connect_args"] = {"check_same_thread": False}
        _engine = create_engine(url, **kwargs)
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """获取全局会话工厂（首次调用时创建）。"""
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)
    return _session_factory


@contextmanager
def get_db():
    """会话上下文管理器：正常退出提交，异常回滚，最终关闭。

    用法：
        with get_db() as session:
            session.add(obj)
    """
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_models() -> None:
    """按 models.py 建全部表（已存在则跳过，幂等）。"""
    Base.metadata.create_all(get_engine())
