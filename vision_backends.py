#!/usr/bin/env python3
"""Pluggable backends for agent-vision-toolkit.

The Codex backend deliberately runs with an isolated configuration and a
read-only sandbox.  This prevents a Claude Code proxy request from recursively
calling the same proxy through a shared Codex provider configuration.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
import os
from pathlib import Path
import re
import subprocess
import tempfile
import urllib.error
import urllib.request


SUPPORTED_MIME = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/gif": ".gif",
    "image/webp": ".webp",
}
MAX_IMAGE_BYTES = 20 * 1024 * 1024


class VisionBackendError(RuntimeError):
    """A safe, user-facing backend failure."""


def selected_backend_name() -> str:
    """Return the normalized configured backend name."""
    value = os.environ.get("VISION_BACKEND", "openai-compatible").strip().lower()
    aliases = {
        "": "openai-compatible",
        "openai": "openai-compatible",
        "openai_compatible": "openai-compatible",
        "codex": "codex-cli",
        "codex_cli": "codex-cli",
    }
    value = aliases.get(value, value)
    if value not in {"openai-compatible", "codex-cli"}:
        raise VisionBackendError(
            "Unsupported VISION_BACKEND; use openai-compatible or codex-cli"
        )
    return value


def _positive_int(name: str, default: int) -> int:
    raw = os.environ.get(name, str(default)).strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise VisionBackendError(f"{name} must be an integer") from exc
    if value <= 0:
        raise VisionBackendError(f"{name} must be greater than zero")
    return value


def _redact(value: str) -> str:
    value = re.sub(
        r"(?i)(authorization\s*:\s*bearer\s+)[^\s]+",
        r"\1<redacted>",
        value,
    )
    value = re.sub(
        r"(?i)((?:api[_-]?key|token|secret)\s*[=:]\s*)[^\s]+",
        r"\1<redacted>",
        value,
    )
    return value.replace("\r", " ").replace("\n", " ")[:800]


def _validate_image(data: bytes, declared_mime: str | None) -> tuple[bytes, str]:
    if not data:
        raise VisionBackendError("Image payload is empty")
    if len(data) > MAX_IMAGE_BYTES:
        raise VisionBackendError("Image exceeds the 20 MiB safety limit")
    detected = None
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        detected = "image/png"
    elif data.startswith(b"\xff\xd8\xff"):
        detected = "image/jpeg"
    elif data.startswith((b"GIF87a", b"GIF89a")):
        detected = "image/gif"
    elif len(data) >= 12 and data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        detected = "image/webp"
    if detected is None:
        raise VisionBackendError("Only valid PNG, JPEG, GIF, and WebP images are supported")
    if declared_mime and declared_mime.lower() not in SUPPORTED_MIME:
        raise VisionBackendError("Unsupported image MIME type")
    if declared_mime and declared_mime.lower() != detected:
        raise VisionBackendError("Image content does not match its declared MIME type")
    return data, detected


def _read_image(url: str) -> tuple[bytes, str]:
    if url.startswith("data:"):
        header, separator, payload = url.partition(",")
        if not separator or ";base64" not in header.lower():
            raise VisionBackendError("Image data URL must use base64 encoding")
        mime = header[5:].split(";", 1)[0].strip().lower()
        try:
            data = base64.b64decode(payload, validate=True)
        except (ValueError, base64.binascii.Error) as exc:
            raise VisionBackendError("Image data URL contains invalid base64") from exc
        return _validate_image(data, mime)
    if url.startswith(("http://", "https://")):
        request = urllib.request.Request(url, headers={"User-Agent": "agent-vision-toolkit/1"})
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                declared_size = response.headers.get("Content-Length")
                if declared_size and int(declared_size) > MAX_IMAGE_BYTES:
                    raise VisionBackendError("Image exceeds the 20 MiB safety limit")
                data = response.read(MAX_IMAGE_BYTES + 1)
                mime = response.headers.get_content_type()
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            if isinstance(exc, VisionBackendError):
                raise
            raise VisionBackendError(f"Could not download image: {_redact(str(exc))}") from exc
        return _validate_image(data, mime)
    raise VisionBackendError("Only data URLs or http(s) image URLs are supported")


@dataclass(frozen=True)
class CodexCliBackend:
    executable: str
    model: str
    provider: str | None
    codex_home: str | None
    timeout: int

    @classmethod
    def from_env(cls) -> "CodexCliBackend":
        model = os.environ.get("CODEX_VISION_MODEL", "").strip()
        if not model:
            raise VisionBackendError("Missing config CODEX_VISION_MODEL")
        provider = os.environ.get("CODEX_VISION_PROVIDER", "").strip() or None
        codex_home = os.environ.get("CODEX_VISION_HOME", "").strip() or None
        allow_shared = os.environ.get("CODEX_VISION_ALLOW_SHARED_CONFIG", "").strip() == "1"
        if not provider and not codex_home and not allow_shared:
            raise VisionBackendError(
                "Codex recursion guard requires CODEX_VISION_PROVIDER or "
                "CODEX_VISION_HOME; set CODEX_VISION_ALLOW_SHARED_CONFIG=1 only "
                "after auditing the shared config"
            )
        return cls(
            executable=os.environ.get("CODEX_VISION_BIN", "codex").strip() or "codex",
            model=model,
            provider=provider,
            codex_home=codex_home,
            timeout=_positive_int("CODEX_VISION_TIMEOUT", 180),
        )

    def describe(self, image_urls: list[str], prompt: str, max_tokens: int = 4096) -> str:
        del max_tokens  # Codex CLI does not currently expose an output-token flag.
        if not image_urls:
            raise VisionBackendError("No image was provided")
        with tempfile.TemporaryDirectory(prefix="agent-vision-codex-") as temp_name:
            temp_dir = Path(temp_name)
            image_paths = []
            for index, url in enumerate(image_urls, start=1):
                data, mime = _read_image(url)
                path = temp_dir / f"image-{index}{SUPPORTED_MIME[mime]}"
                path.write_bytes(data)
                image_paths.append(path)
            output_path = temp_dir / "last-message.txt"
            command = [
                self.executable,
                "exec",
                "--skip-git-repo-check",
                "--sandbox",
                "read-only",
                "--model",
                self.model,
            ]
            if self.provider:
                command.extend(["--config", f'model_provider="{self.provider}"'])
            for path in image_paths:
                command.extend(["--image", str(path)])
            command.extend(["--output-last-message", str(output_path), "--", prompt])

            child_env = os.environ.copy()
            if self.codex_home:
                child_env["CODEX_HOME"] = self.codex_home
            # Never let proxy routing variables leak into the vision subprocess.
            child_env.pop("ANTHROPIC_BASE_URL", None)
            child_env.pop("ANTHROPIC_AUTH_TOKEN", None)
            try:
                completed = subprocess.run(
                    command,
                    cwd=str(temp_dir),
                    env=child_env,
                    capture_output=True,
                    text=True,
                    timeout=self.timeout,
                    check=True,
                    shell=False,
                )
            except subprocess.TimeoutExpired as exc:
                raise VisionBackendError(f"Codex vision timed out after {self.timeout}s") from exc
            except FileNotFoundError as exc:
                raise VisionBackendError(
                    f"Codex executable was not found: {self.executable}"
                ) from exc
            except subprocess.CalledProcessError as exc:
                detail = _redact(exc.stderr or exc.stdout or "no diagnostic output")
                raise VisionBackendError(f"Codex vision failed: {detail}") from exc

            result = output_path.read_text(encoding="utf-8").strip() if output_path.is_file() else ""
            if not result:
                result = (completed.stdout or "").strip()
            if not result:
                raise VisionBackendError("Codex vision returned an empty description")
            return result
