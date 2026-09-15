"""
DeepSeek 主模型客户端（M3-5）

走 OpenAI 兼容接口（openai SDK）；模型名 / base_url / key / 超时全部读 settings，
不写死。与 ClaudeClient 实现同一套 chat_completion 接口（见 base.py），
降级切换由 src/llm/__init__.py 的 chat_completion 统一编排。

对应文档：SDD 1.3.2（主模型 DeepSeek）/ SDD 13.3（主超时 → 切备选）
"""
import openai

from src.config.settings import settings
from src.llm.base import BaseLLMClient, LLMAPIError, LLMTimeoutError


class DeepSeekClient(BaseLLMClient):
    """DeepSeek 客户端（OpenAI 兼容接口，openai SDK）。"""

    def __init__(
        self,
        api_key: str = settings.deepseek_api_key,
        base_url: str = settings.deepseek_base_url,
        model: str = settings.deepseek_model,
        timeout: int = settings.llm_timeout,
    ) -> None:
        super().__init__(api_key=api_key, model=model, timeout=timeout)
        self.base_url = base_url
        self._client: openai.OpenAI | None = None  # 懒初始化，无 key 时也可 import

    def _get_client(self) -> openai.OpenAI:
        if self._client is None:
            self._client = openai.OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=self.timeout,
            )
        return self._client

    def chat_completion(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
        max_tokens: int = 2048,
        json_mode: bool = False,
    ) -> str:
        """单轮对话补全（成功返回文本；超时抛 LLMTimeoutError；失败抛 LLMAPIError）。

        json_mode=True 时传 response_format={"type": "json_object"}（意图识别用，
        已确认 claude-read.md 问题 14）；DeepSeek 要求 prompt 中出现「json」字样，
        意图识别提示词（PROMPT_INTENT_*）里已包含，调用方需保证。
        """
        if not self.api_key:
            raise LLMAPIError("DEEPSEEK_API_KEY 未配置，请在 .env 中设置")

        kwargs: dict = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        try:
            resp = self._get_client().chat.completions.create(**kwargs)
        except openai.APITimeoutError as e:  # 先于 APIError 捕获（其子类）
            raise LLMTimeoutError(
                f"DeepSeek 调用超时（>{self.timeout}s）: {e}"
            ) from e
        except openai.APIError as e:  # 限流 / 鉴权 / 服务端错误等
            raise LLMAPIError(f"DeepSeek 调用失败: {e}") from e

        # 调用耗时由 src/llm/__init__.py 的降级入口统一记日志（log_llm_call），此处不重复记
        content = resp.choices[0].message.content or ""
        return content
