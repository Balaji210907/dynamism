"""Safe public URL retrieval.

The host is resolved once per hop, every address must be global, and the socket is
opened to the validated address. The Host header and TLS SNI still use the hostname,
so a second DNS answer cannot redirect the connection into local infrastructure.
Redirects are followed manually, with the same checks on every hop.
"""

from __future__ import annotations

import contextlib
import http.client
import ipaddress
import socket
import ssl
from dataclasses import dataclass, field
from datetime import UTC, datetime
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

from ...config import Settings
from ...errors import DynamismError, ErrorCode

BLOCKED_HOST_SUFFIXES = (
    ".localhost",
    ".local",
    ".internal",
    ".lan",
    ".home",
    ".corp",
    ".intranet",
    ".test",
    ".example",
)
ALLOWED_CONTENT_TYPES = {
    "text/html",
    "application/xhtml+xml",
    "text/plain",
    "text/markdown",
    "text/csv",
    "text/tab-separated-values",
    "application/json",
    "application/xml",
    "text/xml",
    "application/yaml",
    "text/yaml",
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "application/vnd.oasis.opendocument.text",
}
TEXT_CONTENT_TYPES = {
    "text/html",
    "application/xhtml+xml",
    "text/plain",
    "text/markdown",
    "text/csv",
    "text/tab-separated-values",
    "application/json",
    "application/xml",
    "text/xml",
    "application/yaml",
    "text/yaml",
}
USER_AGENT = "DYNAMISM/0.3 (local ingestion; +https://dynamism.local)"


@dataclass
class ParsedUrl:
    url: str
    scheme: str
    host: str
    port: int
    path: str
    query: str


@dataclass
class FetchResult:
    submitted_url: str
    final_url: str
    status: int
    content_type: str
    content_length: int
    body: bytes
    redirects: list[dict[str, object]] = field(default_factory=list)
    filename: str | None = None
    retrieved_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    charset: str | None = None


def _invalid(detail: str, *, retryable: bool = False, status: int = 422) -> DynamismError:
    return DynamismError(ErrorCode.URL_INVALID, status, "URL rejected", detail)


def _blocked(detail: str) -> DynamismError:
    return DynamismError(
        ErrorCode.URL_BLOCKED_BY_SECURITY_POLICY,
        403,
        "URL blocked by security policy",
        detail,
    )


def parse_url(raw: str, *, allow_private: bool = False) -> ParsedUrl:
    value = (raw or "").strip()
    if not value or len(value) > 2048:
        raise _invalid("The URL is empty or longer than 2048 characters.")
    try:
        parts = urlsplit(value)
    except ValueError as exc:
        raise _invalid("The URL is malformed.") from exc
    scheme = parts.scheme.lower()
    if scheme not in {"http", "https"}:
        raise _invalid("Only http:// and https:// URLs are accepted.")
    if parts.username or parts.password:
        raise _invalid("URLs with a username or password are not accepted.")
    host = (parts.hostname or "").strip().lower()
    if not host:
        raise _invalid("The URL has no hostname.")
    if len(host) > 253:
        raise _invalid("The hostname is too long.")
    try:
        ascii_host = host.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise _invalid("The hostname is not valid international text.") from exc
    if ascii_host.endswith(BLOCKED_HOST_SUFFIXES) or ascii_host in {"localhost", "localhost.localdomain"}:
        raise _blocked("Local host names are not reachable from URL ingestion.")
    if "." not in ascii_host:
        try:
            ipaddress.ip_address(ascii_host)
        except ValueError as exc:
            raise _blocked("Single-label host names are treated as internal and blocked.") from exc
    try:
        literal = ipaddress.ip_address(ascii_host)
    except ValueError:
        literal = None
    if literal is not None and not literal.is_global and not allow_private:
        raise _blocked(f"The address {literal} is not a public internet address.")
    try:
        port = parts.port or (443 if scheme == "https" else 80)
    except ValueError as exc:
        raise _invalid("The URL port is not valid.") from exc
    if not (1 <= port <= 65535):
        raise _invalid("The URL port is outside 1-65535.")
    path = parts.path or "/"
    default_port = 443 if scheme == "https" else 80
    netloc = f"[{ascii_host}]" if ":" in ascii_host else ascii_host
    if port != default_port:
        netloc = f"{netloc}:{port}"
    return ParsedUrl(
        url=urlunsplit((scheme, netloc, path, parts.query, "")),
        scheme=scheme,
        host=ascii_host,
        port=port,
        path=path,
        query=parts.query,
    )


def _resolve(parsed: ParsedUrl, settings: Settings) -> list[str]:
    try:
        infos = socket.getaddrinfo(parsed.host, parsed.port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise _invalid("The hostname did not resolve to any address.", retryable=True) from exc
    addresses: list[str] = []
    for info in infos:
        address = info[4][0]
        if address not in addresses:
            addresses.append(address)
    if not addresses:
        raise _invalid("The hostname did not resolve to any address.", retryable=True)
    if settings.url_allow_private_addresses:
        return addresses
    for address in addresses:
        try:
            ip = ipaddress.ip_address(address)
        except ValueError as exc:
            raise _blocked(f"The resolved address {address!r} is not valid.") from exc
        mapped = getattr(ip, "ipv4_mapped", None)
        if mapped is not None:
            ip = mapped
        if (
            not ip.is_global
            or ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            raise _blocked(f"The hostname resolves to a non-public address ({ip}).")
        if str(ip) == "169.254.169.254":
            raise _blocked("Cloud metadata endpoints are blocked.")
    return addresses


def check_url(raw: str, settings: Settings) -> dict[str, object]:
    """Validate syntax and DNS policy without fetching any content."""
    parsed = parse_url(raw, allow_private=settings.url_allow_private_addresses)
    addresses = _resolve(parsed, settings)
    return {
        "ok": True,
        "submitted_url": raw,
        "normalized_url": parsed.url,
        "host": parsed.host,
        "resolved_ips": addresses,
        "note": "Public address check passed. Content retrieval happens when the source is ingested.",
    }


def _request_bytes(parsed: ParsedUrl) -> bytes:
    target = quote(parsed.path, safe="/%:@!$&'()*+,;=-._~")
    if parsed.query:
        target += "?" + quote(parsed.query, safe="=&?/:;+,%@")
    display_host = f"[{parsed.host}]" if ":" in parsed.host else parsed.host
    host_header = display_host
    default_port = 443 if parsed.scheme == "https" else 80
    if parsed.port != default_port:
        host_header = f"{display_host}:{parsed.port}"
    lines = [
        f"GET {target} HTTP/1.1",
        f"Host: {host_header}",
        f"User-Agent: {USER_AGENT}",
        "Accept: text/html,application/xhtml+xml,application/pdf,text/plain,application/json,application/xml;q=0.9,*/*;q=0.5",
        "Accept-Encoding: identity",
        "Connection: close",
        "",
        "",
    ]
    return "\r\n".join(lines).encode("ascii", errors="replace")


def _filename_from_disposition(value: str | None) -> str | None:
    if not value:
        return None
    parts = [part.strip() for part in value.split(";")]
    for part in parts:
        if part.lower().startswith("filename*="):
            raw = part.split("=", 1)[1].strip().strip('"')
            if "''" in raw:
                return raw.split("''", 1)[1][:255] or None
        if part.lower().startswith("filename="):
            return part.split("=", 1)[1].strip().strip('"')[:255] or None
    return None


def _fetch_once(parsed: ParsedUrl, settings: Settings) -> tuple[int, http.client.HTTPMessage, bytes, str]:
    addresses = _resolve(parsed, settings)
    last_error: Exception | None = None
    sock: socket.socket | None = None
    for address in addresses:
        try:
            sock = socket.create_connection((address, parsed.port), timeout=settings.url_timeout_seconds)
            break
        except OSError as exc:
            last_error = exc
    if sock is None:
        raise _invalid(
            f"Could not connect to the host: {type(last_error).__name__}.",
            retryable=True,
        )
    try:
        sock.settimeout(settings.url_timeout_seconds)
        if parsed.scheme == "https":
            context = ssl.create_default_context()
            try:
                sock = context.wrap_socket(sock, server_hostname=parsed.host)
            except ssl.SSLCertVerificationError as exc:
                raise _invalid("The TLS certificate does not match the hostname or is not trusted.") from exc
        sock.sendall(_request_bytes(parsed))
        response = http.client.HTTPResponse(sock, method="GET")
        response.begin()
        status = response.status
        headers = response.headers
        chunks: list[bytes] = []
        total = 0
        declared = headers.get("Content-Length")
        if declared and declared.isdigit() and int(declared) > settings.max_url_bytes:
            raise DynamismError(
                ErrorCode.URL_RESPONSE_TOO_LARGE,
                413,
                "URL response too large",
                f"The response declares {int(declared)} bytes; the limit is {settings.max_url_bytes}.",
            )
        while True:
            chunk = response.read(256 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > settings.max_url_bytes:
                raise DynamismError(
                    ErrorCode.URL_RESPONSE_TOO_LARGE,
                    413,
                    "URL response too large",
                    f"The response exceeds the {settings.max_url_bytes // (1024 * 1024)} MB limit.",
                )
            chunks.append(chunk)
        charset = None
        try:
            charset = headers.get_content_charset()
        except Exception:  # noqa: BLE001
            charset = None
        return status, headers, b"".join(chunks), charset or ""
    except TimeoutError as exc:
        raise DynamismError(
            ErrorCode.URL_FETCH_TIMEOUT,
            504,
            "URL fetch timed out",
            f"The host did not respond within {settings.url_timeout_seconds} s.",
        ) from exc
    except (OSError, http.client.HTTPException) as exc:
        raise _invalid(f"The response could not be read: {type(exc).__name__}.", retryable=True) from exc
    finally:
        with contextlib.suppress(OSError):
            sock.close()


def safe_fetch(raw_url: str, settings: Settings) -> FetchResult:
    """Fetch a public URL with strict redirect, size and content-type checks."""
    submitted = (raw_url or "").strip()
    current = parse_url(submitted, allow_private=settings.url_allow_private_addresses)
    redirects: list[dict[str, object]] = []

    for _hop in range(settings.url_max_redirects + 1):
        status, headers, body, charset = _fetch_once(current, settings)
        if status in {301, 302, 303, 307, 308}:
            location = headers.get("Location")
            if not location:
                raise _invalid(f"The host returned HTTP {status} without a Location header.")
            if len(redirects) >= settings.url_max_redirects:
                raise _invalid("The URL exceeded the redirect limit.")
            next_url = urljoin(current.url, location)
            redirects.append({"url": current.url, "status": status, "location": next_url})
            current = parse_url(next_url, allow_private=settings.url_allow_private_addresses)
            continue
        if status >= 400:
            retryable = status in {408, 425, 429, 500, 502, 503, 504}
            raise _invalid(f"The host returned HTTP {status}.", retryable=retryable, status=502)
        if status < 200 or status >= 300:
            raise _invalid(f"The host returned an unsupported HTTP status {status}.", status=502)

        encoding = (headers.get("Content-Encoding") or "identity").lower()
        if encoding not in {"identity", ""}:
            raise DynamismError(
                ErrorCode.UNSUPPORTED_URL_CONTENT,
                415,
                "Compressed response rejected",
                f"The response uses {encoding} encoding. Compressed responses are not accepted.",
            )
        content_type = (headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        suffix = ""
        path = urlsplit(current.url).path
        if "." in path.rsplit("/", 1)[-1]:
            suffix = "." + path.rsplit(".", 1)[-1].lower()
        from .registry import BY_EXTENSION

        if content_type in {"", "application/octet-stream"} and suffix in BY_EXTENSION:
            content_type = BY_EXTENSION[suffix].primary_mime
        if content_type not in ALLOWED_CONTENT_TYPES:
            raise DynamismError(
                ErrorCode.UNSUPPORTED_URL_CONTENT,
                415,
                "Unsupported response type",
                f"The response content type {content_type or '(missing)'} is not supported.",
            )
        filename = _filename_from_disposition(headers.get("Content-Disposition"))
        if not filename:
            filename = path.rsplit("/", 1)[-1] or None
        return FetchResult(
            submitted_url=submitted,
            final_url=current.url,
            status=status,
            content_type=content_type,
            content_length=len(body),
            body=body,
            redirects=redirects,
            filename=filename,
            charset=charset or None,
        )
    raise _invalid("The URL exceeded the redirect limit.")
