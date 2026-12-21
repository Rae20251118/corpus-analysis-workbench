"""User-supplied Chat Completions connections. No global credential store."""

from dataclasses import dataclass, field
from http.client import HTTPException
from ipaddress import ip_address
import json
import re
from typing import Protocol
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class AssistantError(ValueError):
    """Safe to show in the UI. Never include credentials or response bodies."""


class ChatModel(Protocol):
    def complete(self, messages: list[dict[str, str]]) -> str: ...


DEEPSEEK = "https://api.deepseek.com"
DASHSCOPE = "https://dashscope.aliyuncs.com/compatible-mode/v1"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def endpoint(base: str, local: bool) -> str:
    base = base.strip().rstrip("/")
    invalid = AssistantError("请填写完整的 Base URL，勿在地址中加入密钥、参数或锚点。")
    if not base.isascii() or re.search(r"[\s\\?#@]", base) or not base.isprintable():
        raise invalid
    try:
        url = urlsplit(base)
        port = url.port
    except ValueError:
        raise invalid from None
    if not url.hostname or port == 0 or not re.fullmatch(r"[/a-zA-Z0-9._~-]*", url.path):
        raise invalid
    if local:
        if url.hostname not in LOCAL_HOSTS or url.scheme not in ("http", "https"):
            raise AssistantError("本机服务仅接受 localhost、127.0.0.1 或 [::1] 地址。")
    else:
        if url.scheme != "https" or url.hostname.rstrip(".") in LOCAL_HOSTS:
            raise AssistantError("远程接口必须使用 HTTPS。本机服务请选本机模型。")
        try:
            ip = ip_address(url.hostname)
        except ValueError:
            if not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", url.hostname):
                raise invalid
        else:
            if not ip.is_global:
                raise AssistantError("远程地址不能使用私有或保留 IP。")
    return base if base.endswith("/chat/completions") else base + "/chat/completions"


class _NoRedirect(HTTPRedirectHandler):
    # Never forward the user's Authorization header to a redirect destination.
    def redirect_request(self, *args, **kwargs):
        return None


@dataclass(frozen=True)
class ChatCompletions:
    base: str
    model: str
    key: str = field(default="", repr=False)
    local: bool = False
    json_mode: bool = True
    token_budget: int = 1600
    temperature: float = 0.0

    def __post_init__(self):
        endpoint(self.base, self.local)
        if not self.model.strip() or not self.model.isprintable() or len(self.model) > 150:
            raise AssistantError("请填写服务商提供的模型 ID。")
        if self.key and self.key in (self.model, self.base):
            raise AssistantError("请将模型 ID、请求地址和 API Key 分开填写。")
        if (not self.local and not self.key) or (self.key and not re.fullmatch(r"[!-~]+", self.key)):
            raise AssistantError("请填写当前服务对应的有效 API Key。")

    def complete(self, messages, *, max_tokens=None):
        url = endpoint(self.base, self.local)
        body = {
            "model": self.model, "messages": messages, "stream": False,
            "max_tokens": max_tokens or self.token_budget,
            "temperature": self.temperature,
        }
        if self.json_mode:
            body["response_format"] = {"type": "json_object"}
        if urlsplit(url).hostname == "api.deepseek.com":
            body["thinking"] = {"type": "disabled"}
        elif urlsplit(url).hostname == "dashscope.aliyuncs.com":
            body["enable_thinking"] = False
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = "Bearer " + self.key
        request = Request(url, data=json.dumps(body, ensure_ascii=False).encode(), headers=headers)
        handlers = [_NoRedirect()]
        if self.local:
            handlers.append(ProxyHandler({}))
        try:
            with build_opener(*handlers).open(request, timeout=90 if self.local else 45) as response:
                result = json.loads(response.read(512_000))
            choice = result["choices"][0]
            if choice.get("finish_reason") != "stop" or not isinstance(choice["message"]["content"], str):
                raise AssistantError("模型回复不完整。请检查模型与输出限制。")
            return choice["message"]["content"]
        except AssistantError:
            raise
        except HTTPError as exc:
            message = {
                400: "服务拒绝了参数，请核对模型 ID、JSON 模式与接口协议。",
                401: "密钥无效，请检查密钥和服务商是否匹配。", 402: "账户余额不足。",
                403: "当前密钥没有调用权限。", 404: "未找到接口或模型，请检查地址及模型 ID。",
                429: "超过限额或请求过于频繁，请稍后重试。",
            }.get(exc.code, f"模型服务返回 HTTP {exc.code}。")
            raise AssistantError(message) from None
        except (OSError, ValueError, IndexError, KeyError, TypeError, AttributeError, HTTPException):
            raise AssistantError("未能获取完整模型响应，请检查服务地址、网络与接口协议。") from None

    def test_connection(self):
        content = self.complete(
            [{"role": "user", "content": 'Return only this JSON object: {"ok":true}'}],
            max_tokens=128,
        )
        try:
            result = json.loads(content)
        except ValueError:
            result = None
        if not isinstance(result, dict) or result.get("ok") is not True:
            raise AssistantError("模型可达，但未按要求返回 JSON。请检查模型或切换 JSON 模式。")
