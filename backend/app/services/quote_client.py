import asyncio
import ipaddress
import socket
import time
from urllib.parse import urlparse
import httpx

_QUOTE_CACHE: dict | None = None


def get_cached_quote(ttl_seconds: int) -> dict | None:
    if not _QUOTE_CACHE:
        return None
    if time.time() - float(_QUOTE_CACHE.get("fetched_at", 0)) < ttl_seconds:
        return dict(_QUOTE_CACHE)
    return None


def set_cached_quote(payload: dict) -> dict:
    global _QUOTE_CACHE
    entry = dict(payload)
    entry["fetched_at"] = time.time()
    _QUOTE_CACHE = entry
    return dict(entry)


def clear_quote_cache() -> None:
    global _QUOTE_CACHE
    _QUOTE_CACHE = None


DEFAULT_HITOKOTO_SOURCES = [
    {
        "id": "hitokoto-cn",
        "name": "一言官方（文学/诗词/哲学）",
        "url": "https://v1.hitokoto.cn/?c=d&c=i&c=k&encode=json",
        "enabled": True,
        "timeout_ms": 2200,
    },
    {
        "id": "jinrishici",
        "name": "今日诗词（古诗名句）",
        "url": "https://v1.jinrishici.com/all.json",
        "enabled": True,
        "timeout_ms": 2200,
    },
    {
        "id": "hitokoto-intl",
        "name": "一言国际节点（备用）",
        "url": "https://international.v1.hitokoto.cn/?c=d&c=i&c=k&encode=json",
        "enabled": False,
        "timeout_ms": 2500,
    },
]


def _validate_public_http_url(raw_url: str) -> str | None:
    """Reject non-HTTP schemes and private/loopback hosts to prevent SSRF."""
    url = (raw_url or "").strip()
    if not url:
        return "接口地址不能为空"
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return "仅支持 http:// 或 https:// 协议"
    host = (parsed.hostname or "").strip().lower()
    if not host:
        return "无效的域名"
    if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1") or host.endswith(".local"):
        return "禁止访问本地或内网地址"
    try:
        ip_obj = ipaddress.ip_address(host)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
            return "禁止访问私网 IP 地址"
    except ValueError:
        # Hostname: best-effort DNS check for private IP
        try:
            infos = socket.getaddrinfo(host, None)
            for info in infos:
                addr = info[4][0]
                ip_obj = ipaddress.ip_address(addr)
                if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local:
                    return "域名解析指向内网地址，已拦截"
        except Exception:
            pass
    return None


def _extract_quote_from_payload(data: object) -> tuple[str, str]:
    """Smartly parse Hitokoto, Jinrishici, common JSON quote APIs, or plain strings."""
    if isinstance(data, dict):
        # Unwrap nested `data` dict if needed
        target = data.get("data") if isinstance(data.get("data"), dict) and not data.get("hitokoto") and not data.get("content") else data
        if not isinstance(target, dict):
            target = data

        text = ""
        for k in ("hitokoto", "content", "quote", "text", "sentence", "saying", "msg"):
            val = target.get(k)
            if isinstance(val, str) and val.strip():
                text = val.strip()
                break

        who = ""
        for k in ("from_who", "author", "creator"):
            val = target.get(k)
            if isinstance(val, str) and val.strip():
                who = val.strip()
                break

        origin = ""
        for k in ("from", "origin", "source", "book"):
            val = target.get(k)
            if isinstance(val, str) and val.strip():
                origin = val.strip()
                break

        source = who or origin
        if who and origin and who != origin:
            source = f"{who}《{origin}》"
        return text[:200], source[:80]

    if isinstance(data, str):
        return data.strip()[:200], ""
    return "", ""


async def _validate_public_http_url_async(raw_url: str, dns_timeout_sec: float = 1.2) -> str | None:
    """Async non-blocking SSRF guard so concurrent probes never stall the event loop."""
    url = (raw_url or "").strip()
    if not url:
        return "接口地址不能为空"
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return "仅支持 http:// 或 https:// 协议"
    host = (parsed.hostname or "").strip().lower()
    if not host:
        return "无效的域名"
    if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1") or host.endswith(".local"):
        return "禁止访问本地或内网地址"
    try:
        ip_obj = ipaddress.ip_address(host)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
            return "禁止访问私网 IP 地址"
    except ValueError:
        try:
            infos = await asyncio.wait_for(
                asyncio.to_thread(socket.getaddrinfo, host, None),
                timeout=dns_timeout_sec,
            )
            for info in infos:
                addr = info[4][0]
                ip_obj = ipaddress.ip_address(addr)
                if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local:
                    return "域名解析指向内网地址，已拦截"
        except Exception:
            pass
    return None


async def probe_quote_source(source: dict) -> dict:
    """Fetch a single quote source and measure latency + validity with strict total timeout."""
    sid = str(source.get("id") or "")
    name = str(source.get("name") or "未命名接口")
    url = str(source.get("url") or "").strip()
    timeout_ms = max(500, min(8000, int(source.get("timeout_ms") or 2200)))
    timeout_sec = timeout_ms / 1000.0

    start = time.perf_counter()
    err = await _validate_public_http_url_async(url, dns_timeout_sec=min(1.2, timeout_sec * 0.5))
    if err:
        return {
            "id": sid,
            "name": name,
            "url": url,
            "ok": False,
            "status_code": None,
            "latency_ms": 0,
            "text": "",
            "source": "",
            "error": err,
        }

    remaining_sec = max(0.3, timeout_sec - (time.perf_counter() - start))
    try:
        async with httpx.AsyncClient(timeout=remaining_sec, follow_redirects=True) as client:
            resp = await asyncio.wait_for(
                client.get(
                    url,
                    headers={"User-Agent": "SujianLiterarySite/1.0", "Accept": "application/json, text/plain"},
                ),
                timeout=remaining_sec,
            )
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        if resp.status_code != 200:
            return {
                "id": sid,
                "name": name,
                "url": url,
                "ok": False,
                "status_code": resp.status_code,
                "latency_ms": elapsed_ms,
                "text": "",
                "source": "",
                "error": f"HTTP {resp.status_code}",
            }

        text, src_label = "", ""
        ct = (resp.headers.get("content-type") or "").lower()
        if "json" in ct or resp.text.lstrip().startswith("{"):
            try:
                text, src_label = _extract_quote_from_payload(resp.json())
            except Exception:
                text, src_label = _extract_quote_from_payload(resp.text)
        else:
            text, src_label = _extract_quote_from_payload(resp.text)

        if not text:
            return {
                "id": sid,
                "name": name,
                "url": url,
                "ok": False,
                "status_code": resp.status_code,
                "latency_ms": elapsed_ms,
                "text": "",
                "source": "",
                "error": "响应成功但未解析到有效句子字段",
            }

        return {
            "id": sid,
            "name": name,
            "url": url,
            "ok": True,
            "status_code": resp.status_code,
            "latency_ms": elapsed_ms,
            "text": text,
            "source": src_label,
            "error": None,
        }
    except (httpx.TimeoutException, asyncio.TimeoutError, TimeoutError):
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return {
            "id": sid,
            "name": name,
            "url": url,
            "ok": False,
            "status_code": None,
            "latency_ms": elapsed_ms,
            "text": "",
            "source": "",
            "error": f"请求超时（>{timeout_ms}ms）",
        }
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return {
            "id": sid,
            "name": name,
            "url": url,
            "ok": False,
            "status_code": None,
            "latency_ms": elapsed_ms,
            "text": "",
            "source": "",
            "error": f"连接异常：{type(exc).__name__}",
        }


async def probe_many_sources(sources: list[dict]) -> list[dict]:
    if not sources:
        return []
    return list(await asyncio.gather(*(probe_quote_source(s) for s in sources[:12])))
