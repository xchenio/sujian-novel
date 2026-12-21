import hashlib
import html
import re
import nh3

ALLOWED_TAGS = {
    "p", "br", "strong", "b", "em", "i", "u", "s", "del",
    "blockquote", "h2", "h3", "hr", "ul", "ol", "li", "a", "img",
}

ALLOWED_ATTRIBUTES: dict[str, set[str]] = {
    "a": {"href", "title"},
    "img": {"src", "alt", "title"},
}

URL_SCHEMES = {"http", "https"}

_TAG_RE = re.compile(r"<[^>]+>")
_BLOCK_BREAK_RE = re.compile(r"</(?:p|div|h[1-6]|li|blockquote)>|<br\s*/?>", re.IGNORECASE)
_WHITESPACE_RE = re.compile(r"\s+")
_CJK_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
_LATIN_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['-][A-Za-z0-9]+)*")
_SLUG_SAFE_RE = re.compile(r"[^a-z0-9]+")


def sanitize_html(raw_html: str) -> str:
    if not raw_html:
        return ""
    cleaned = nh3.clean(
        raw_html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        url_schemes=URL_SCHEMES,
        link_rel="noopener noreferrer nofollow",
    )
    return cleaned.strip()


def sanitize_plain_text(raw_text: str) -> str:
    if not raw_text:
        return ""
    # Remove any HTML tags and normalize excess blank lines
    cleaned = nh3.clean(raw_text, tags=set())
    return cleaned.strip()


def count_words(html_content: str) -> int:
    if not html_content:
        return 0
    plain = html.unescape(_TAG_RE.sub(" ", html_content))
    cjk_count = len(_CJK_RE.findall(plain))
    latin_count = len(_LATIN_WORD_RE.findall(plain))
    return cjk_count + latin_count


def extract_excerpt(html_content: str, max_chars: int = 240) -> str:
    if not html_content:
        return ""
    spaced = _BLOCK_BREAK_RE.sub(" ", html_content)
    plain = html.unescape(_TAG_RE.sub("", spaced))
    normalized = _WHITESPACE_RE.sub(" ", plain).strip()
    if len(normalized) <= max_chars:
        return normalized
    return normalized[:max_chars].rstrip() + "…"


def sanitize_safe_url(raw_url: str | None, *, allow_relative: bool = True, max_len: int = 500) -> str | None:
    """Allow only safe relative paths (/uploads/...) or http(s) URLs; reject javascript:/data:/control chars."""
    if not raw_url:
        return None
    cleaned = raw_url.strip()[:max_len]
    if not cleaned or any(ord(ch) < 32 for ch in cleaned):
        return None
    lower = cleaned.lower()
    if allow_relative and cleaned.startswith("/") and not cleaned.startswith("//"):
        return cleaned
    if lower.startswith("https://") or lower.startswith("http://"):
        return cleaned
    return None


def make_slug(text: str, prefix: str = "item") -> str:
    base = _SLUG_SAFE_RE.sub("-", text.strip().lower()).strip("-")
    if len(base) >= 2:
        return base[:60]
    digest = hashlib.sha1(text.strip().encode("utf-8")).hexdigest()[:8]
    return f"{prefix}-{digest}"
