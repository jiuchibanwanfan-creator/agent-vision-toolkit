from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def test_environment_example_documents_both_backends():
    text = _read(".env.example")
    for name in (
        "VISION_BACKEND", "VISION_MODE", "CODEX_VISION_MODEL",
        "CODEX_VISION_PROVIDER", "CODEX_VISION_HOME", "CODEX_VISION_TIMEOUT",
    ):
        assert name in text


def test_claude_code_install_copies_new_runtime_modules():
    text = _read("AGENT_INSTALL.md")
    for filename in (
        "vision_backends.py", "vision_packet.py", "vision_orchestrator.py",
    ):
        assert filename in text
    assert r"%USERPROFILE%\.claude\skills\vision-tools" in text


def test_skill_routes_deepseek_packet_modes_to_reference():
    skill = _read("skills/vision-tools/SKILL.md")
    assert "DEEPSEEK_VISION_PACKET" in skill
    assert "fast / standard / strict" in skill
    assert "references/deepseek-codex-bridge.md" in skill
    reference = _read("skills/vision-tools/references/deepseek-codex-bridge.md")
    assert "CODEX_VISION_HOME" in reference
    assert "ANTHROPIC_BASE_URL" in reference
    assert "instruction_to_deepseek" in reference


def test_readme_highlights_codex_backend():
    for filename in ("README.md", "README_CN.md"):
        text = _read(filename)
        assert "VISION_BACKEND=codex-cli" in text
        assert "DEEPSEEK_VISION_PACKET" in text
