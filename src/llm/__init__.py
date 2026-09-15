"""LLM 模块（M3-5 / M3-6）：主备双模型 + 超时降级（SDD 13.3）。

Agent 层统一入口：from src.llm import chat_completion
返回 (content, error_code) 二元组，error_code 为 None 表示成功。

降级语义（SDD 13.3）：
- 主模型（DeepSeek）成功 → (content, None)
- 主模型超时/失败 → 记日志并自动切备选（内部切换，单次主模型失败不算错误）
- 备选（Claude）成功 → (content, None)
- 备选超时 → (None, CODE_LLM_TIMEOUT=2002，上层提示「系统繁忙」)
- 备选其他失败（非超时）→ (None, CODE_LLM_ERROR=2001)
"""
import time

from src.config.constants import CODE_LLM_ERROR, CODE_LLM_TIMEOUT
from src.llm.base import LLMAPIError, LLMError, LLMTimeoutError
from src.llm.claude_client import ClaudeClient
from src.llm.deepseek_client import DeepSeekClient
from src.utils.logger import get_logger, log_error, log_llm_call

logger = get_logger("llm")

__all__ = [
    "chat_completion",
    "DeepSeekClient",
    "ClaudeClient",
    "LLMError",
    "LLMTimeoutError",
    "LLMAPIError",
]

_primary: DeepSeekClient | None = None
_fallback: ClaudeClient | None = None


def _get_primary() -> DeepSeekClient:
    """主模型单例（配置全部来自 settings）。"""
    global _primary
    if _primary is None:
        _primary = DeepSeekClient()
    return _primary


def _get_fallback() -> ClaudeClient:
    """备选模型单例（配置全部来自 settings）。"""
    global _fallback
    if _fallback is None:
        _fallback = ClaudeClient()
    return _fallback


def chat_completion(
    messages: list[dict[str, str]],
    *,
    temperature: float = 0.3,
    max_tokens: int = 2048,
    json_mode: bool = False,
    primary: DeepSeekClient | None = None,  # 测试可注入假 client
    fallback: ClaudeClient | None = None,   # 测试可注入假 client
) -> tuple[str | None, int | None]:
    """主备降级调用（Agent 层唯一入口，主备切换无感）。

    返回 (content, error_code)：
    - 主或备任一成功 → (content, None)
    - 备选超时 → (None, 2002)；备选其他失败 → (None, 2001)
    """
    primary = primary or _get_primary()
    fallback = fallback or _get_fallback()
    kwargs = dict(temperature=temperature, max_tokens=max_tokens, json_mode=json_mode)

    # 主模型：超时/失败 → 记日志并切备选（SDD 13.3：内部切换，不算错误）
    start = time.monotonic()
    try:
        content = primary.chat_completion(messages, **kwargs)
    except LLMError as e:
        log_llm_call(
            primary.model,
            int((time.monotonic() - start) * 1000),
            success=False,
            error_code=e.code,
            error_msg=str(e),
        )
        logger.warning("主模型 %s 调用失败（%s），自动切换备选模型", primary.model, e)
    else:
        log_llm_call(primary.model, int((time.monotonic() - start) * 1000), success=True)
        return content, None

    # 备选模型：成功即返回；也失败才对外返回错误码
    start = time.monotonic()
    try:
        content = fallback.chat_completion(messages, **kwargs)
    except LLMTimeoutError as e:
        log_llm_call(
            fallback.model,
            int((time.monotonic() - start) * 1000),
            success=False,
            error_code=e.code,
            error_msg=str(e),
        )
        log_error(CODE_LLM_TIMEOUT, f"备选模型 {fallback.model} 也超时: {e}")
        return None, CODE_LLM_TIMEOUT
    except LLMError as e:
        log_llm_call(
            fallback.model,
            int((time.monotonic() - start) * 1000),
            success=False,
            error_code=e.code,
            error_msg=str(e),
        )
        log_error(CODE_LLM_ERROR, f"备选模型 {fallback.model} 调用失败: {e}")
        return None, CODE_LLM_ERROR

    log_llm_call(fallback.model, int((time.monotonic() - start) * 1000), success=True)
    return content, None
