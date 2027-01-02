"""halo_harness.providers.chatgpt_jwt -- checking the ID token of a ChatGPT sign-in (Halo 3.6.0.51).

OpenAI's sign-in page for open-source apps ("Validate the ID token and ChatGPT plan permission", read 2027-01-01)
REQUIRES the signature check: "Verify its signature against OpenAI's published JWKS. Check the issuer, audience
against the issued client ID, expiration, and the nonce saved for this attempt." So this module verifies, with the
standard library only: RS256 is RSASSA-PKCS1-v1_5 with SHA-256, a public-key operation (one modular exponentiation)
and an exact comparison of the encoded block. It never signs, never holds a private key, and takes the key only
from the JWKS Halo fetched itself (never a URL the token names: no `jku`, no `x5u`).

    verify(id_token, jwks, *, issuer, client_id, nonce, now=None) -> claims   or raises BadToken (one plain line)

Only the checked `sub` leaves this module for the account record; nothing of the token is logged or kept.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Optional

LEEWAY_S = 5  # the docs' own examples allow five seconds of clock difference
MIN_BITS = 2048
# DER of DigestInfo for SHA-256 (RFC 8017 section 9.2, note 1): the bytes that come before the 32-byte hash.
_SHA256_INFO = bytes((0x30, 0x31, 0x30, 0x0D, 0x06, 0x09, 0x60, 0x86, 0x48, 0x01, 0x65, 0x03, 0x04, 0x02, 0x01,
                      0x05, 0x00, 0x04, 0x20))


class BadToken(Exception):
    pass


def b64url(part: str) -> bytes:
    if not isinstance(part, str):
        raise BadToken("not text")
    try:
        return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))
    except (ValueError, TypeError) as e:
        raise BadToken("not base64url") from e


def _json(part: str) -> dict:
    try:
        data = json.loads(b64url(part).decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as e:
        raise BadToken("not JSON") from e
    if not isinstance(data, dict):
        raise BadToken("not an object")
    return data


def _key(jwks, kid: str) -> "tuple[int, int]":
    keys = jwks.get("keys") if isinstance(jwks, dict) else None
    found = [k for k in keys or [] if isinstance(k, dict) and k.get("kid") == kid]
    if len(found) != 1:
        raise BadToken("the signing key is not in OpenAI's key set")
    k = found[0]
    ops = k.get("key_ops")  # OpenAI's examples: a key that names its operations must name "verify"
    if (k.get("kty") != "RSA" or k.get("alg") not in (None, "RS256") or k.get("use") not in (None, "sig")
            or (ops is not None and (not isinstance(ops, list) or "verify" not in ops))):
        raise BadToken("the signing key is not an RS256 signing key")
    n = int.from_bytes(b64url(k.get("n")), "big")
    e_raw = b64url(k.get("e"))
    e = int.from_bytes(e_raw, "big")
    if n.bit_length() < MIN_BITS or not e_raw or len(e_raw) > 4 or e < 3 or e % 2 == 0:
        raise BadToken("the signing key is too weak")
    return n, e


def rs256_ok(signing_input: bytes, signature: bytes, n: int, e: int) -> bool:
    """RSASSA-PKCS1-v1_5 verification with SHA-256: s^e mod n, then the whole block compared exactly."""
    k = (n.bit_length() + 7) // 8
    if len(signature) != k:
        return False
    s = int.from_bytes(signature, "big")
    if s >= n:
        return False
    block = pow(s, e, n).to_bytes(k, "big")
    tail = _SHA256_INFO + hashlib.sha256(signing_input).digest()
    if k < len(tail) + 11:
        return False
    want = b"\x00\x01" + b"\xff" * (k - len(tail) - 3) + b"\x00" + tail
    return hmac.compare_digest(block, want)


def verify(id_token: str, jwks, *, issuer: str, client_id: str, nonce: str, now: Optional[float] = None) -> dict:
    """The ID token's claims once its signature, issuer, audience, expiry, issue time, nonce and subject check out."""
    parts = id_token.split(".") if isinstance(id_token, str) else []
    if len(parts) != 3:
        raise BadToken("not a signed token")
    head, claims = _json(parts[0]), _json(parts[1])
    kid = head.get("kid")
    if head.get("alg") != "RS256" or not isinstance(kid, str) or not kid.strip():
        raise BadToken("not signed with RS256 and a key id")
    n, e = _key(jwks, kid)
    if not rs256_ok(f"{parts[0]}.{parts[1]}".encode("ascii"), b64url(parts[2]), n, e):
        raise BadToken("the signature does not match OpenAI's key")
    t = time.time() if now is None else now
    if claims.get("iss") != issuer:
        raise BadToken("the issuer is not OpenAI's sign-in")
    aud = claims.get("aud")
    if not (aud == client_id or (isinstance(aud, list) and client_id in aud)):
        raise BadToken("the audience is not this sign-in's client")
    for name in ("exp", "iat"):
        if not isinstance(claims.get(name), (int, float)) or isinstance(claims.get(name), bool):
            raise BadToken(f"no {name} claim")
    if claims["exp"] + LEEWAY_S < t:
        raise BadToken("the token has expired")
    if isinstance(claims.get("nbf"), (int, float)) and claims["nbf"] - LEEWAY_S > t:
        raise BadToken("the token is not valid yet")
    got = claims.get("nonce")
    if not nonce or not isinstance(got, str) or not hmac.compare_digest(got.encode("utf-8"), nonce.encode("utf-8")):
        raise BadToken("the nonce is not this sign-in's")
    if not isinstance(claims.get("sub"), str) or not claims["sub"].strip():
        raise BadToken("no subject")
    if "sid" in claims and (not isinstance(claims["sid"], str) or not claims["sid"].strip()):
        raise BadToken("a bad session id")
    return claims
