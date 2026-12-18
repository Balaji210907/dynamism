"""URL ingestion with a real local HTTP server and the test-only private-address flag."""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from dynamism.errors import DynamismError, ErrorCode

ARTICLE = b"""<!doctype html>
<html><head>
<title>River quality report</title>
<meta name="author" content="A. Writer">
<meta name="description" content="A short public report about river quality.">
<link rel="canonical" href="/canonical-report">
</head><body>
<nav>Home | Products | Cookie banner</nav>
<article>
<h1>River quality improved</h1>
<p>River quality improved by twelve percent after the new treatment works opened.</p>
<h2>Methodology</h2>
<p>Samples were collected every week for six months by the local authority.</p>
<table><tr><th>Site</th><th>Score</th></tr><tr><td>North</td><td>92</td></tr></table>
<p><a href="/other">Related page</a></p>
</article>
<footer>Repeated footer text and cookie settings</footer>
<script>alert("must not run")</script>
</body></html>"""


def _server(pdf_bytes: bytes):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - http.server API
            host = self.headers.get("Host", "127.0.0.1")
            if self.path == "/article":
                body = ARTICLE.replace(b'href="/canonical-report"', f'href="http://{host}/canonical-report"'.encode())
                self._send(200, "text/html; charset=utf-8", body)
            elif self.path == "/canonical-report":
                self._send(200, "text/html; charset=utf-8", ARTICLE)
            elif self.path == "/redirect":
                self.send_response(302)
                self.send_header("Location", "/article")
                self.end_headers()
            elif self.path == "/doc.pdf":
                self._send(200, "application/pdf", pdf_bytes)
            elif self.path == "/declared-large":
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(200 * 1024 * 1024))
                self.end_headers()
            else:
                self._send(404, "text/plain", b"not found")

        def _send(self, status: int, content_type: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args) -> None:  # silence test server logs
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


@pytest.fixture()
def web_server(file_builders):
    server = _server(file_builders.pdf("River quality improved twelve percent."))
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        yield base
    finally:
        server.shutdown()
        server.server_close()


def _project(client) -> str:
    return client.post("/api/v1/projects", json={"name": "URLs"}).json()["id"]


def _task(client, project_id: str, urls: list[str]) -> str:
    response = client.post(
        "/api/v1/tasks",
        json={
            "project_id": project_id,
            "title": "URL task",
            "inputs": [{"kind": "url", "url": url} for url in urls],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _drain(limit: int = 10) -> None:
    from dynamism.worker import run_once

    for _ in range(limit):
        if not run_once("url-test-worker"):
            break


def test_url_fetch_extract_and_provenance(url_client, web_server) -> None:
    project_id = _project(url_client)
    check = url_client.post("/api/v1/urls/check", json={"url": f"{web_server}/article"})
    assert check.status_code == 200, check.text
    assert check.json()["ok"] is True

    task_id = _task(url_client, project_id, [f"{web_server}/article", f"{web_server}/redirect", f"{web_server}/doc.pdf"])
    assert url_client.post(f"/api/v1/tasks/{task_id}/start").status_code == 202
    _drain()

    payload = url_client.get(f"/api/v1/tasks/{task_id}/sources").json()
    assert url_client.get(f"/api/v1/tasks/{task_id}").json()["status"] == "PLANNED", [
        (item["source_name"], item["ingestion_status"], item["error_code"], item["error_detail"])
        for item in payload["items"]
    ]
    assert payload["summary"]["sources"]["completed"] == 3
    article = next(item for item in payload["items"] if item["submitted_url"].endswith("/article"))
    assert article["resolved_url"], [
        (item["submitted_url"], item["resolved_url"], item["ingestion_status"]) for item in payload["items"]
    ]
    assert article["resolved_url"].endswith("/article")
    assert article["http_status"] == 200
    assert article["retrieved_at"]
    assert article["canonical_url"].endswith("/canonical-report")
    assert article["metadata"]["author"] == "A. Writer"
    assert article["metadata"]["title"] == "River quality report"
    assert article["security_status"] == "PASSED"

    content = url_client.get(f"/api/v1/sources/{article['id']}/content").json()
    assert "River quality improved by twelve percent" in content["text"]
    assert "Methodology" in content["text"]
    assert "Cookie banner" not in content["text"]
    assert "Repeated footer" not in content["text"]
    assert "alert(" not in content["text"]
    links = article["metadata"].get("links", [])
    assert any(
        (link.get("url") or link.get("href") or "").endswith("/other")
        for link in links
        if isinstance(link, dict)
    )

    redirected = next(item for item in payload["items"] if item["submitted_url"].endswith("/redirect"))
    assert redirected["resolved_url"].endswith("/article")
    assert len(redirected["redirects"]) == 1
    assert redirected["redirects"][0]["status"] == 302

    pdf = next(item for item in payload["items"] if item["submitted_url"].endswith("/doc.pdf"))
    assert pdf["detected_format"] == "pdf"
    pdf_content = url_client.get(f"/api/v1/sources/{pdf['id']}/content").json()
    assert "River quality improved" in pdf_content["text"]


def test_local_and_metadata_urls_are_blocked_by_default(client) -> None:
    project_id = _project(client)
    response = client.post(
        "/api/v1/tasks",
        json={
            "project_id": project_id,
            "title": "SSRF",
            "inputs": [{"kind": "url", "url": "http://127.0.0.1:8000/api/v1/health"}],
        },
    )
    assert response.status_code == 403
    assert response.json()["code"] == "URL_BLOCKED_BY_SECURITY_POLICY"

    check = client.post("/api/v1/urls/check", json={"url": "http://169.254.169.254/latest/meta-data/"})
    assert check.status_code == 200
    assert check.json()["ok"] is False
    assert check.json()["code"] == "URL_BLOCKED_BY_SECURITY_POLICY"


def test_declared_oversized_url_response_is_rejected(url_client, web_server) -> None:
    project_id = _project(url_client)
    task_id = _task(url_client, project_id, [f"{web_server}/declared-large"])
    url_client.post(f"/api/v1/tasks/{task_id}/start")
    _drain()
    payload = url_client.get(f"/api/v1/tasks/{task_id}/sources").json()
    source = payload["items"][0]
    assert source["ingestion_status"] == "FAILED"
    assert source["error_code"] == "URL_RESPONSE_TOO_LARGE"
    assert url_client.get(f"/api/v1/tasks/{task_id}").json()["status"] == "FAILED"


def test_parse_url_blocks_non_public_targets() -> None:
    from dynamism.services.ingestion.fetch import parse_url

    assert parse_url("https://example.com/report?q=1").host == "example.com"
    for raw in (
        "http://localhost/admin",
        "http://127.0.0.1/",
        "http://10.0.0.5/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "http://0.0.0.0/",
        "file:///etc/passwd",
        "ftp://example.com/file",
        "http://user:secret@example.com/",
    ):
        with pytest.raises(DynamismError) as exc:
            parse_url(raw)
        assert exc.value.code in {ErrorCode.URL_INVALID, ErrorCode.URL_BLOCKED_BY_SECURITY_POLICY}


def test_dns_answer_to_private_address_is_blocked(settings, monkeypatch) -> None:
    import socket

    from dynamism.services.ingestion.fetch import check_url

    def fake_getaddrinfo(host, port, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.168.1.10", port))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    with pytest.raises(DynamismError) as exc:
        check_url("https://looks-public.example.org/report", settings)
    assert exc.value.code == ErrorCode.URL_BLOCKED_BY_SECURITY_POLICY


def test_redirect_to_private_address_is_blocked(settings, monkeypatch) -> None:
    """Every hop is parsed again, so a public host cannot redirect inward."""
    from email.message import Message

    from dynamism.services.ingestion import fetch

    calls: list[str] = []

    def fake_fetch(parsed, current_settings):
        calls.append(parsed.host)
        headers = Message()
        headers["Location"] = "http://127.0.0.1/admin"
        headers["Content-Type"] = "text/html"
        return 302, headers, b"", ""

    monkeypatch.setattr(fetch, "_fetch_once", fake_fetch)
    with pytest.raises(DynamismError) as exc:
        fetch.safe_fetch("http://public.example.org/start", settings)
    assert exc.value.code == ErrorCode.URL_BLOCKED_BY_SECURITY_POLICY
    assert calls == ["public.example.org"]
