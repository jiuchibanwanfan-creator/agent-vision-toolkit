import base64
from pathlib import Path
import subprocess

import pytest

import vision_backends


PNG_A = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\nA").decode()
PNG_B = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\nB").decode()


def _codex_env(monkeypatch, tmp_path):
    monkeypatch.setenv("CODEX_VISION_MODEL", "fixture-vision")
    monkeypatch.setenv("CODEX_VISION_PROVIDER", "openai")
    monkeypatch.setenv("CODEX_VISION_HOME", str(tmp_path / "codex-home"))
    monkeypatch.setenv("CODEX_VISION_BIN", "codex-fixture")


def test_codex_backend_requires_model(monkeypatch):
    monkeypatch.delenv("CODEX_VISION_MODEL", raising=False)
    monkeypatch.setenv("CODEX_VISION_PROVIDER", "openai")
    with pytest.raises(vision_backends.VisionBackendError, match="CODEX_VISION_MODEL"):
        vision_backends.CodexCliBackend.from_env()


def test_codex_backend_requires_isolation_control(monkeypatch):
    monkeypatch.setenv("CODEX_VISION_MODEL", "fixture-vision")
    monkeypatch.delenv("CODEX_VISION_PROVIDER", raising=False)
    monkeypatch.delenv("CODEX_VISION_HOME", raising=False)
    monkeypatch.delenv("CODEX_VISION_ALLOW_SHARED_CONFIG", raising=False)
    with pytest.raises(vision_backends.VisionBackendError, match="recursion"):
        vision_backends.CodexCliBackend.from_env()


def test_codex_backend_attaches_all_images_and_cleans_up(monkeypatch, tmp_path):
    _codex_env(monkeypatch, tmp_path)
    captured = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        captured["kwargs"] = kwargs
        image_paths = [Path(command[index + 1]) for index, value in enumerate(command) if value == "--image"]
        assert len(image_paths) == 2
        assert all(path.is_file() for path in image_paths)
        captured["image_paths"] = image_paths
        output_path = Path(command[command.index("--output-last-message") + 1])
        output_path.write_text(
            '<DEEPSEEK_VISION_PACKET version="1">\nobserved:\n- fixture\n'
            '</DEEPSEEK_VISION_PACKET>\n',
            encoding="utf-8",
        )
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    monkeypatch.setattr(vision_backends.subprocess, "run", fake_run)
    backend = vision_backends.CodexCliBackend.from_env()
    result = backend.describe([PNG_A, PNG_B], "compare the images", max_tokens=2048)

    command = captured["command"]
    assert command[:2] == ["codex-fixture", "exec"]
    assert command.count("--image") == 2
    assert command[command.index("--model") + 1] == "fixture-vision"
    assert 'model_provider="openai"' in command
    assert command[-2:] == ["--", "compare the images"]
    assert captured["kwargs"]["shell"] is False
    assert captured["kwargs"]["env"]["CODEX_HOME"] == str(tmp_path / "codex-home")
    assert result.startswith("<DEEPSEEK_VISION_PACKET")
    assert all(not path.exists() for path in captured["image_paths"])


def test_codex_backend_redacts_stderr_and_cleans_up_on_failure(monkeypatch, tmp_path):
    _codex_env(monkeypatch, tmp_path)
    seen_paths = []

    def fake_run(command, **_kwargs):
        seen_paths.extend(Path(command[index + 1]) for index, value in enumerate(command) if value == "--image")
        raise subprocess.CalledProcessError(
            2,
            command,
            stderr="Authorization: Bearer secret-token\nfailed",
        )

    monkeypatch.setattr(vision_backends.subprocess, "run", fake_run)
    backend = vision_backends.CodexCliBackend.from_env()
    with pytest.raises(vision_backends.VisionBackendError) as captured:
        backend.describe([PNG_A], "inspect", max_tokens=1024)
    assert "secret-token" not in str(captured.value)
    assert all(not path.exists() for path in seen_paths)


def test_select_backend_defaults_to_openai_compatible(monkeypatch):
    monkeypatch.delenv("VISION_BACKEND", raising=False)
    assert vision_backends.selected_backend_name() == "openai-compatible"
