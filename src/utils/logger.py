"""
日志模块（最小可用版，M3-5 / M3-6 引入；步 6 扩展，接口不变）

对外函数（接口冻结，步 6 只增不改）：
- get_logger(name)：按名获取 logger（zhida.<name>），首次获取时挂 console + 按天文件 handler
- log_llm_call(model, duration_ms, success, error_code=None, error_msg="")：记录一次 LLM 调用
- log_error(error_code, message, module="")：记录一次模块级错误（带错误码，SDD 5.3）

落盘规则（已确认 claude-read.md 问题 8）：
- 先落文件，按天切割：logs/YYYY-MM-DD.log（目录来自 settings.log_dir，相对路径基于项目根）
- TODO(步6)：越权日志（chunk 维度）、问答关键日志入库 —— 步 6 在
  prefilter / retriever 侧补充入库逻辑时扩展本模块，上述三个函数签名保持不变
"""
import logging
import os
from datetime import datetime

from src.config.constants import CODE_DB_ERROR
from src.config.settings import BASE_DIR, settings

_LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s - %(message)s"


class _DailyFileHandler(logging.Handler):
    """按天落盘的 FileHandler：日期变化时自动切换到新的 logs/YYYY-MM-DD.log"""

    def __init__(self, log_dir: str) -> None:
        super().__init__()
        self._log_dir = log_dir
        self._date: str = ""
        self._file_handler: logging.FileHandler | None = None
        self._ensure_today()

    def _ensure_today(self) -> None:
        today = datetime.now().strftime("%Y-%m-%d")
        if today == self._date:
            return
        self._date = today
        os.makedirs(self._log_dir, exist_ok=True)
        self._file_handler = logging.FileHandler(
            os.path.join(self._log_dir, f"{today}.log"), encoding="utf-8"
        )
        self._file_handler.setFormatter(logging.Formatter(_LOG_FORMAT))

    def emit(self, record: logging.LogRecord) -> None:
        self._ensure_today()  # 每次落盘前检查日期，跨天自动切文件
        if self._file_handler is not None:
            self._file_handler.emit(record)


def _resolve_log_dir() -> str:
    """settings.log_dir 支持相对 / 绝对路径；相对路径基于项目根目录"""
    log_dir = str(settings.log_dir)
    if not os.path.isabs(log_dir):
        log_dir = str(BASE_DIR / log_dir)
    return log_dir


_loggers: dict[str, logging.Logger] = {}


def get_logger(name: str) -> logging.Logger:
    """按名获取 logger（zhida.<name>）。

    首次获取时挂载 console + 按天文件 handler，重复获取复用同一实例；
    避免各模块各自配置 handler 导致重复输出。
    """
    if name not in _loggers:
        logger = logging.getLogger(f"zhida.{name}")
        if not logger.handlers:
            logger.setLevel(logging.INFO)
            console = logging.StreamHandler()
            console.setFormatter(logging.Formatter(_LOG_FORMAT))
            logger.addHandler(console)
            logger.addHandler(_DailyFileHandler(_resolve_log_dir()))
        logger.propagate = False  # 不向 root logger 重复传播
        _loggers[name] = logger
    return _loggers[name]


def log_llm_call(
    model: str,
    duration_ms: int,
    success: bool,
    error_code: int | None = None,
    error_msg: str = "",
) -> None:
    """记录一次 LLM 调用（成功或失败）。

    步 6 及以后如需补充字段（如 endpoint / 意图），只增不改签名。
    """
    logger = get_logger("llm")
    if success:
        logger.info("llm_call model=%s duration_ms=%d success=True", model, duration_ms)
    else:
        logger.warning(
            "llm_call model=%s duration_ms=%d success=False error_code=%s error=%s",
            model, duration_ms, error_code, error_msg,
        )


def log_error(error_code: int, message: str, module: str = "") -> None:
    """记录一次模块级错误（带错误码，SDD 5.3 全局错误码）。"""
    logger = get_logger(module or "error")
    logger.error("error_code=%s message=%s", error_code, message)


def _to_int_or_none(user_id: str | int | None) -> int | None:
    """user_id 转 int（表列是 BIGINT）；无法转换返回 None（列可空）。"""
    if user_id is None:
        return None
    try:
        return int(user_id)
    except (TypeError, ValueError):
        return None


def log_unauthorized(
    user_id: str | int | None,
    user_role: str,
    chunk_id: str,
    allowed_roles: list[str],
    endpoint: str,
    resource_id: str = "",
    tool_name: str = "hybrid_retrieve",
) -> None:
    """越权日志（SDD 8.4）：落文件（zhida.security）+ 写 SQLite unauthorized_log 表。

    参数映射（表结构见 src/db/models.py 的 UnauthorizedLog）：
    - resource_id：资源标识；RAG 侧用 chunk 的来源标识（如 after_sales_sop）
    - tool_name：默认 hybrid_retrieve，与 B 的 MCP 侧越权日志区分
    入库失败只记 ERROR 日志、不抛异常（与 B 的 base_tool 约定一致：日志不影响业务）。
    """
    logger = get_logger("security")
    logger.warning(
        "unauthorized user_id=%s user_role=%s chunk_id=%s allowed_roles=%s endpoint=%s resource_id=%s",
        user_id, user_role, chunk_id, allowed_roles, endpoint, resource_id,
    )
    try:
        # 延迟导入：utils 被全项目引用，避免 import 期引入 db 依赖（B 的 session 懒加载同理）
        from src.db.models import UnauthorizedLog
        from src.db.session import get_db

        with get_db() as session:
            session.add(UnauthorizedLog(
                user_id=_to_int_or_none(user_id),
                user_role=str(user_role),
                resource_id=str(resource_id),
                endpoint=str(endpoint),
                tool_name=tool_name,
            ))
    except Exception as e:
        log_error(CODE_DB_ERROR, f"unauthorized_log 入库失败（不影响业务）: {e}")
