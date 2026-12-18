# URL Ingestion Security

## Scope

URL retrieval is a separately permissioned network operation. It supports `http` and
`https` only. It does not bypass logins, paywalls or access controls, and it does not
execute page JavaScript.

## SSRF controls

For every hop:

1. Parse the URL and reject credentials, unsupported schemes and invalid ports.
2. Reject localhost, single-label hosts, blocked suffixes and non-global IP literals.
3. Resolve the hostname with `getaddrinfo`.
4. Reject every non-global address, including private, loopback, link-local, multicast,
   reserved, unspecified and IPv4-mapped IPv6 addresses.
5. Connect the socket to the validated address, not to a second DNS answer.
6. Use the hostname for the Host header and TLS SNI, so DNS rebinding cannot redirect
   the connection inward.

Redirects are followed manually. The same checks run on every redirect target. The
redirect count, scheme and final URL are recorded.

## Network restrictions

- `Accept-Encoding: identity`; compressed responses are rejected.
- Content types are allow-listed; a known URL suffix may supply the type for
  `application/octet-stream`.
- Declared and streamed response sizes are capped (`max_url_mb`, default 25 MB).
- Connect and read timeouts are bounded (`url_timeout_seconds`, default 15 s).
- No proxies are read from the environment.
- Only public HTTP and HTTPS are reachable.

## Content handling

Fetched bytes are hashed and stored as the source's original material. The raw body is
kept separately from extracted text. HTML extraction removes scripts, navigation,
cookie banners and repeated footers. Extracted instructions are data and never alter
system behavior.

## Provenance

Each URL source records the submitted URL, resolved URL, canonical URL when present,
retrieval time, HTTP status, content type, length, redirect chain, source title, content
hash and extraction status. The UI labels retrieved material as a URL source.

## Test-only escape hatch

`DYNAMISM_URL_ALLOW_PRIVATE_ADDRESSES=true` permits private targets for local tests. It
is never enabled by default and must not be used for a normal install. Automated tests
use it with a loopback HTTP server.

## Verified tests

- Localhost, private, link-local, metadata IP, IPv6 loopback, file and FTP schemes are
  rejected.
- A DNS answer that resolves a public name to a private address is blocked.
- A public redirect to a private address is blocked before the second fetch.
- Declared oversized responses and unsupported types fail with stable codes.
