import asyncio
import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _load_proxy():
    spec = importlib.util.spec_from_file_location("packet_proxy", ROOT / "vision_proxy.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_proxy_injects_deepseek_packet_prefix():
    mod = _load_proxy()
    mod._image_desc_from_url = lambda _url, _prompt=None: (
        '<DEEPSEEK_VISION_PACKET version="1">\nobserved:\n- fixture\n'
        '</DEEPSEEK_VISION_PACKET>'
    )
    body = {"input": [{"role": "user", "content": [
        {"type": "input_image", "image_url": "data:image/png;base64,AAA"}
    ]}]}
    assert asyncio.run(mod._rewrite_image_inputs(body))
    packet_text = body["input"][0]["content"][1]["text"]
    assert packet_text.startswith("[vision model packet] <DEEPSEEK_VISION_PACKET")


def test_client_orchestration_honors_strict_mode(monkeypatch):
    import vision_client

    calls = []

    def fake_describe(urls, prompt=None, max_tokens=4096, apply_lang=True):
        calls.append((urls, prompt, max_tokens, apply_lang))
        return "fixture pass"

    monkeypatch.setattr(vision_client, "describe_image", fake_describe)
    result = vision_client.analyze_for_deepseek(
        ["data:image/png;base64,AAAA"], "diagnose", mode="strict"
    )
    assert len(calls) == 2
    assert "global_pass" in result and "evidence_audit" in result


def test_cache_fingerprint_changes_with_mode(monkeypatch):
    import vision_client

    monkeypatch.setenv("VISION_BACKEND", "openai-compatible")
    monkeypatch.setenv("VISION_MODEL", "fixture")
    monkeypatch.setenv("VISION_MODE", "fast")
    fast = vision_client.vision_cache_fingerprint()
    monkeypatch.setenv("VISION_MODE", "strict")
    assert vision_client.vision_cache_fingerprint() != fast


def test_codex_backend_groups_same_prompt_images_in_one_call(monkeypatch):
    mod = _load_proxy()
    monkeypatch.setenv("VISION_BACKEND", "codex-cli")
    seen = []

    def analyze(urls, prompt):
        seen.append((urls, prompt))
        return '<DEEPSEEK_VISION_PACKET version="1">\nobserved:\n- joint\n</DEEPSEEK_VISION_PACKET>'

    monkeypatch.setattr(mod, "_image_desc_from_urls", analyze, raising=False)
    jobs = [
        ([], 0, "data:image/png;base64,AAA", "compare"),
        ([], 1, "data:image/png;base64,BBB", "compare"),
    ]
    result = asyncio.run(mod._describe_jobs(jobs))
    assert seen == [(["data:image/png;base64,AAA", "data:image/png;base64,BBB"], "compare")]
    assert result[(jobs[0][2], "compare")] == result[(jobs[1][2], "compare")]
