"""
LLM 客户端公共基类与异常（M3-5 / M3-6；2026-09-18 增加流式接口）

设计约定：
- DeepSeekClient 与 ClaudeClient 实现同一套 chat_completion / chat_completion_stream
  签名（本文件抽象方法定义），Agent 层只依赖这一套接口，主备切换无感
- 异常统一携带错误码（constants.py，SDD 5.3）：
    LLMTimeoutError → CODE_LLM_TIMEOUT（2002，超时）
    LLMAPIError     → CODE_LLM_ERROR（2001，调用失败）
- 降级语义（SDD 13.3）：主模型超时/失败在 src/llm/__init__.py 的
  chat_completion / chat_completion_stream 里内部切换备选；
  同步版只有备选也失败才对外返回错误码；流式版「已吐 token 不切换」（见 __init__.py）
"""
from abc import ABC, abstractmethod
from typing import AsyncIterator

from src.config.constants import CODE_LLM_ERROR, CODE_LLM_TIMEOUT


class LLMError(Exception):
    """LLM 调用异常基类，携带全局错误码（SDD 5.3）。"""

    code: int = CODE_LLM_ERROR


class LLMTimeoutError(LLMError):
    """调用超时。"""

    code = CODE_LLM_TIMEOUT


class LLMAPIError(LLMError):
    """调用失败（网络 / 限流 / 鉴权 / 返回解析失败等非超时错误）。"""

    code = CODE_LLM_ERROR


class BaseLLMClient(ABC):
    """两个客户端的公共接口（Agent 层与降级入口只依赖这一套签名）。

    子类必须实现：
        async chat_completion(messages, *, temperature=0.3, max_tokens=2048, json_mode=False) -> str
    成功返回生成文本；超时抛 LLMTimeoutError；其他失败抛 LLMAPIError。
    """

    def __init__(self, api_key: str, model: str, timeout: int) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    @abstractmethod
    async def chat_completion(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
        max_tokens: int = 2048,
        json_mode: bool = False,
    ) -> str:
        """单轮对话补全（异步）。messages 为 [{"role": ..., "content": ...}, ...]。"""
        raise NotImplementedError

    @abstractmethod
    async def chat_completion_stream(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ) -> AsyncIterator[str]:
        """流式对话补全（逐 token yield 文本增量，供最终答案生成用）。

        与 chat_completion 的差异：
        - **不支持 json_mode**：意图识别需要完整 JSON 才能解析，不走流式，
          所以本签名没有 json_mode 参数
        - 超时 / 失败抛 LLMTimeoutError / LLMAPIError（与同步版一致）
        """
        raise NotImplementedError
