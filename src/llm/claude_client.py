"""
Claude 备选模型客户端（M3-6）

直连 Anthropic Messages API（httpx 手写最小调用）。原因：requirements.txt 未引入
anthropic SDK，而 requirements.txt 是共享文件（改动必须先协调），Demo 阶段先用
httpx 实现，后续如需 SDK 再统一升级。

与 DeepSeekClient 实现同一套 chat_completion 接口（见 base.py），Agent 层无感切换。
超时抛 LLMTimeoutError；HTTP 非 200 / 返回解析失败抛 LLMAPIError。

对应文档：SDD 13.3（主超时 → 切备选；备选也超时 → 2002「系统繁忙」）
"""
import json
from typing import AsyncIterator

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
        # 实例级懒加载单例：复用连接池，避免每次调用重建 TCP/TLS 连接
        self._client: httpx.Client | None = None        # 同步调用用
        self._aclient: httpx.AsyncClient | None = None  # 流式调用用

    def _get_client(self) -> httpx.Client:
        """同步 httpx.Client（懒加载 + 复用连接池）。"""
        if self._client is None:
            self._client = httpx.Client(timeout=self.timeout)
        return self._client

    def _get_aclient(self) -> httpx.AsyncClient:
        """异步 httpx.AsyncClient（懒加载 + 复用连接池）。

        流式读不设 read 超时（token 间隔不可控），连接/写超时仍生效。
        """
        if self._aclient is None:
            self._aclient = httpx.AsyncClient(timeout=httpx.Timeout(self.timeout, read=None))
        return self._aclient

    async def aclose(self) -> None:
        """关闭底层连接（可选）。

        Demo 不强制调用（进程退出时 httpx 会打未关闭 warning，可接受）；
        将来接 FastAPI lifespan 时在应用关闭钩子里调它即可。
        """
        if self._client is not None:
            self._client.close()
            self._client = None
        if self._aclient is not None:
            await self._aclient.aclose()
            self._aclient = None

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
            resp = self._get_client().post(CLAUDE_API_URL, json=payload, headers=headers)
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

    async def chat_completion_stream(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ) -> AsyncIterator[str]:
        """流式对话补全：httpx 流式直连 Anthropic Messages API，手动解析 SSE。

        SSE 帧格式（`data: {json}` 行）：
            content_block_delta → delta.text（增量文本，逐段 yield）
            error               → 服务端错误，抛 LLMAPIError
        其余事件（message_start / content_block_stop / message_delta / message_stop）忽略。
        不支持 json_mode（意图识别需要完整 JSON，不走流式）。
        """
        if not self.api_key:
            raise LLMAPIError("CLAUDE_API_KEY 未配置，请在 .env 中设置")

        system_parts = [m["content"] for m in messages if m.get("role") == "system"]
        system = "\n".join(system_parts)
        user_messages = [m for m in messages if m.get("role") != "system"]
        payload: dict = {
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": user_messages,
            "stream": True,
        }
        if system:
            payload["system"] = system

        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": ANTHROPIC_VERSION,
            "content-type": "application/json",
        }
        try:
            client = self._get_aclient()  # 复用连接池，不随调用关闭
            async with client.stream("POST", CLAUDE_API_URL, json=payload, headers=headers) as resp:
                if resp.status_code != 200:
                    body = (await resp.aread()).decode("utf-8", "replace")[:200]
                    raise LLMAPIError(f"Claude 流式调用失败 HTTP {resp.status_code}: {body}")
                async for line in resp.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if not data:
                        continue
                    try:
                        ev = json.loads(data)
                    except json.JSONDecodeError:
                        continue  # 非 JSON 帧（注释/心跳），跳过
                    if ev.get("type") == "error":
                        raise LLMAPIError(f"Claude 流式错误: {ev.get('error', {})}")
                    if ev.get("type") == "content_block_delta":
                        delta = ev.get("delta", {}).get("text", "")
                        if delta:
                            yield delta
        except LLMError:
            raise
        except httpx.TimeoutException as e:
            raise LLMTimeoutError(f"Claude 流式调用超时（>{self.timeout}s）: {e}") from e
        except httpx.HTTPError as e:
            raise LLMAPIError(f"Claude 流式网络失败: {e}") from e
