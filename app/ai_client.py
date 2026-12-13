"""DeepSeek API 客户端：只用标准库，统一错误处理，便于界面上给出明确提示。"""
from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request


class AIError(Exception):
    """AI 调用失败的统一异常，带面向用户的提示语。"""

    def __init__(self, message: str, kind: str = "unknown", detail: str = ""):
        super().__init__(message)
        self.kind = kind
        self.detail = detail


class AIClient:
    def __init__(self, api_key: str, base_url: str = "https://api.deepseek.com",
                 model: str = "deepseek-chat", timeout: int = 90):
        self.api_key = (api_key or "").strip()
        self.base_url = (base_url or "https://api.deepseek.com").rstrip("/")
        self.model = model or "deepseek-chat"
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def chat(self, messages: list[dict], tools: list[dict] | None = None,
             temperature: float = 0.2, max_tokens: int = 2000) -> dict:
        """调用 chat/completions，返回 assistant message 字典。"""
        if not self.configured:
            raise AIError("还没有配置 API Key，请先到「设置」里填写。", kind="no_key")

        payload: dict = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raw = ""
            try:
                raw = exc.read().decode("utf-8", "replace")
            except Exception:  # noqa: BLE001
                pass
            raise self._http_error(exc.code, raw) from exc
        except urllib.error.URLError as exc:
            reason = getattr(exc, "reason", exc)
            if isinstance(reason, socket.timeout):
                raise AIError("连接超时了，请检查网络后重试。", kind="timeout") from exc
            raise AIError("网络连接失败，请检查网络后重试。", kind="network",
                          detail=str(reason)) from exc
        except socket.timeout as exc:
            raise AIError("连接超时了，请检查网络后重试。", kind="timeout") from exc
        except json.JSONDecodeError as exc:
            raise AIError("服务器返回了无法解析的内容，请稍后重试。", kind="bad_response") from exc

        try:
            return body["choices"][0]["message"]
        except (KeyError, IndexError) as exc:
            raise AIError("服务器返回的数据格式不符，请稍后重试。",
                          kind="bad_response", detail=json.dumps(body)[:300]) from exc

    @staticmethod
    def _http_error(code: int, raw: str) -> AIError:
        detail = raw[:300]
        if code == 401:
            return AIError("API Key 无效或已过期，请到「设置」里检查。", kind="auth", detail=detail)
        if code == 402:
            return AIError("账户余额不足，请到 DeepSeek 平台充值后再试。", kind="quota", detail=detail)
        if code == 429:
            return AIError("请求太频繁了，请等几秒再试。", kind="rate_limit", detail=detail)
        if code >= 500:
            return AIError("AI 服务暂时不可用，请稍后重试。", kind="server", detail=detail)
        return AIError(f"AI 请求失败（HTTP {code}），请稍后重试。", kind="http", detail=detail)
