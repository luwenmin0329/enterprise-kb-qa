"""
Claude 备选模型客户端（M3-6）

直连 Anthropic Messages API（httpx 手写最小调用）。原因：requirements.txt 未引入
anthropic SDK，而 requirements.txt 是共享文件（改动必须先协调），Demo 阶段先用
httpx 实现，后续如需 SDK 再统一升级。

与 DeepSeekClient 实现同一套 chat_completion 接口（见 base.py），Agent 层无感切换。
超时抛 LLMTimeoutError；HTTP 非 200 / 返回解析失败抛 LLMAPIError。

对应文档：SDD 13.3（主超时 → 切备选；备选也超时 → 2002「系统繁忙」）
"""
import httpx

from src.config.settings import settings
from src.llm.base import BaseLLMClient, LLMAPIError, LLMTimeoutError

CLAUDE_API_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"

# 备选模型名。settings 尚无 claude_model 配置项（.env 冻结由 A 负责，第 2 轮结束），
# 待 settings 补充该字段后，默认值改为从 settings 读取。
DEFAULT_CLAUDE_MODEL = "claude-sonnet-5"


class ClaudeClient(BaseLLMClient):
    """Claude 客户端（Anthropic Messages API，httpx 直连）。"""

    def __init__(
        self,
        api_key: str = settings.claude_api_key,
        model: str = DEFAULT_CLAUDE_MODEL,
        timeout: int = settings.llm_timeout,
    ) -> None:
        super().__init__(api_key=api_key, model=model, timeout=timeout)

    def chat_completion(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
        max_tokens: int = 2048,
        json_mode: bool = False,
    ) -> str:
        """单轮对话补全（成功返回文本；超时抛 LLMTimeoutError；失败抛 LLMAPIError）。

        Anthropic 的 system 是顶层参数，不与 messages 混在一起，这里做拆分。
        json_mode：Anthropic 无 response_format 等价物，采用尽力而为方案——
        在 system 里追加「只输出 JSON」指令；DeepSeek 主路径才走强约束的 JSON mode。
        """
        if not self.api_key:
            raise LLMAPIError("CLAUDE_API_KEY 未配置，请在 .env 中设置")

        system_parts = [m["content"] for m in messages if m.get("role") == "system"]
        system = "\n".join(system_parts)
        user_messages = [m for m in messages if m.get("role") != "system"]
        if json_mode:
            system = (system + "\n" if system else "") + "请只输出合法的 JSON，不要包含任何解释文字。"

        payload: dict = {
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": user_messages,
        }
        if system:
            payload["system"] = system

        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": ANTHROPIC_VERSION,
            "content-type": "application/json",
        }
        try:
            resp = httpx.post(CLAUDE_API_URL, json=payload, headers=headers, timeout=self.timeout)
        except httpx.TimeoutException as e:
            raise LLMTimeoutError(f"Claude 调用超时（>{self.timeout}s）: {e}") from e
        except httpx.HTTPError as e:  # 网络层其他错误
            raise LLMAPIError(f"Claude 网络请求失败: {e}") from e

        if resp.status_code != 200:
            raise LLMAPIError(f"Claude 调用失败 HTTP {resp.status_code}: {resp.text[:200]}")

        try:
            data = resp.json()
            text = "".join(
                block.get("text", "")
                for block in data.get("content", [])
                if block.get("type") == "text"
            )
        except (ValueError, AttributeError) as e:  # 返回不是合法 JSON 结构
            raise LLMAPIError(f"Claude 返回解析失败: {e}") from e
        return text
