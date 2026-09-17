"""
全局配置模块（骨架）

职责：
- 读取项目根目录 .env，统一提供全局配置项
- 与 constants.py 的分工：settings 管「随环境变化的可配置项」，constants 管「代码级固定常量」

冻结说明（SDD-SUPPLEMENT 13.1）：.env 配置项由成员 A 负责，第 2 轮结束冻结；
新增/修改配置项需在群里同步 B、C。

对应文档：SDD 11.3 配置文件说明；SDD-SUPPLEMENT 1.2 / 1.3 / 1.4
"""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# 项目根目录：settings.py 位于 src/config/ 下，向上三级即项目根
BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """全局配置类。

    字段名使用 snake_case，pydantic-settings 默认大小写不敏感，
    自动匹配 .env 中的大写变量名（如 deepseek_api_key <-> DEEPSEEK_API_KEY）。
    """

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",  # .env 中出现未声明字段时不报错（方便 B/C 后续补充 MCP 等配置）
    )

    # ── 大模型配置（SDD 1.3.2 / SDD-SUPPLEMENT 1.2）──
    # DeepSeek 走 OpenAI 兼容接口；模型名以官方文档为准，不写死在代码里
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"
    llm_primary: str = "deepseek"     # 主模型标识（SDD 11.3）
    llm_fallback: str = "claude"      # 备选模型标识，主超时/失败时切换（SDD 13.3）
    claude_api_key: str = ""
    llm_timeout: int = 30             # 单次 LLM 调用超时（秒，SDD 5.4）

    # 是否走真实 Agent（False 走 demo_engine 降级，True 走 A 的 Agent；默认 False 不破坏现有行为）
    # 联调/测试用：C 在 .env 里配 USE_REAL_AGENT=true 开启（2026-09-17 新增，.env 冻结由 A 负责）
    use_real_agent: bool = False

    # ── Embedding 配置（SDD-SUPPLEMENT 1.3）──
    # 方案A（推荐）：用在线模型名，首次运行自动下载（约 1.3GB）
    # 方案B：网络受限时填本地模型路径（优先于在线下载）
    embedding_model: str = "BAAI/bge-large-zh-v1.5"
    embedding_model_path: str = ""

    # ── 向量库配置（SDD 4.2）──
    vector_store_type: str = "faiss"
    vector_store_path: str = "data/vector_store/faiss_index"

    # ── 数据库配置（SDD-SUPPLEMENT 1.4）──
    # Demo 默认 SQLite；代码保持可切换，生产切 postgresql
    db_type: str = "sqlite"
    db_path: str = "data/zhida.db"

    # ── 置信度阈值（SDD 3.4.5）──
    # confidence = 0.4*retrieval + 0.3*coverage + 0.3*consistency
    # > high 高（直接返回）；mid~high 中（提示核对原文）；< mid 低（员工端人工复核/消费者端转人工）
    confidence_high: float = 0.7
    confidence_mid: float = 0.4

    # ── 检索配置（SDD 3.4 + 已确认参数）──
    retrieval_top_k: int = 5        # 最终返回片段数（SDD 2.6.1）
    chunk_size: int = 500           # 分块大小，按字符（已确认）
    chunk_overlap: int = 50         # 块间重叠，按字符（已确认）
    rrf_k: int = 60                 # RRF 融合参数（已确认）

    # ── 日志配置（已确认：先落文件按天；越权/问答关键日志入库）──
    log_dir: str = "logs"


settings = Settings()
