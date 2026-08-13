# DeepSeek Codex Vision Bridge Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Route Claude Code image inputs through Codex CLI and deliver a structured, evidence-oriented vision packet to text-only DeepSeek models.

**Architecture:** Extend the existing proxy/client boundary with a selectable Codex CLI backend and a packet contract. Keep the existing OpenAI-compatible backend as the default, reuse the proxy's intent hinting, and isolate Codex configuration to avoid recursive routing through DeepSeek.

**Tech Stack:** Python 3.11+, standard library, pytest, Codex CLI, Claude Code Anthropic proxy.

## Global Constraints

- Preserve all existing backend behavior unless `VISION_BACKEND=codex-cli` is selected.
- Use subprocess argument arrays with `shell=False`.
- Require `CODEX_VISION_MODEL` and an isolation control for Codex mode.
- Limit each materialized image to 20 MiB and always remove temporary files.
- Keep the upstream MIT license and attribution.
- Add no runtime third-party Python dependencies.

---

### Task 1: Codex CLI backend

**Files:**
- Create: `vision_backends.py`
- Create: `tests/test_codex_backend.py`
- Modify: `vision_client.py`

**Interfaces:**
- Produces: `describe_with_backend(image_urls, prompt, max_tokens, mode) -> str`
- Produces: `CodexCliBackend.describe(image_urls, prompt, max_tokens) -> str`
- Preserves: `vision_client.describe_image(...) -> str`

- [ ] **Step 1: Write failing tests for backend selection, required isolation, command arguments, multiple images, error redaction, and cleanup.**

```python
def test_codex_backend_attaches_all_images(fake_codex, monkeypatch):
    monkeypatch.setenv("VISION_BACKEND", "codex-cli")
    monkeypatch.setenv("CODEX_VISION_MODEL", "fixture-vision")
    monkeypatch.setenv("CODEX_VISION_PROVIDER", "openai")
    result = vision_client.describe_image([PNG_A, PNG_B], "compare")
    assert result.startswith("<DEEPSEEK_VISION_PACKET")
    assert fake_codex.image_count == 2
```

- [ ] **Step 2: Run `python -m pytest tests/test_codex_backend.py -q` and confirm failure because the backend module does not exist.**
- [ ] **Step 3: Implement the minimal backend and compatibility delegation.**
- [ ] **Step 4: Run the new tests and `python -m pytest tests/test_vision_client.py -q`.**
- [ ] **Step 5: Commit with `feat: add isolated Codex vision backend`.**

### Task 2: DeepSeek Vision Packet and analysis modes

**Files:**
- Create: `vision_packet.py`
- Create: `vision_orchestrator.py`
- Create: `tests/test_vision_packet.py`
- Create: `tests/test_vision_orchestrator.py`
- Modify: `vision_client.py`

**Interfaces:**
- Produces: `build_vision_prompt(task_hint, mode, image_count) -> str`
- Produces: `normalize_packet(text, mode, passes) -> str`
- Produces: `analyze_images(image_urls, task_hint, max_tokens, mode) -> str`

- [ ] **Step 1: Write failing packet tests for valid envelopes, prose fallback, injection text, and strict-mode conflicts.**
- [ ] **Step 2: Run the two new test files and verify failures are caused by missing modules.**
- [ ] **Step 3: Implement packet parsing/rendering and mode-specific orchestration.**
- [ ] **Step 4: Run packet, orchestrator, and backend tests.**
- [ ] **Step 5: Commit with `feat: add DeepSeek vision packets and analysis modes`.**

### Task 3: Proxy and skill integration

**Files:**
- Modify: `vision_proxy.py`
- Modify: `tests/test_anthropic_rewrite.py`
- Modify: `tests/test_image_rewrite_shapes.py`
- Modify: `skills/vision-tools/SKILL.md`
- Create: `skills/vision-tools/references/deepseek-codex-bridge.md`

**Interfaces:**
- Proxy injects `[vision model packet] <DEEPSEEK_VISION_PACKET ...>`.
- Skill chooses `fast`, `standard`, or `strict` from observable task requirements.

- [ ] **Step 1: Add failing proxy assertions for packet prefixes and mode-aware prompts.**
- [ ] **Step 2: Run the focused proxy tests and confirm the old description prefix fails.**
- [ ] **Step 3: Update proxy injection and write concise skill guidance plus one complete example.**
- [ ] **Step 4: Run focused proxy tests and the skill baseline scenario with the updated skill.**
- [ ] **Step 5: Commit with `feat: integrate Codex packets with Claude Code skill`.**

### Task 4: Installation, validation, and regression suite

**Files:**
- Modify: `.env.example`
- Modify: `AGENT_INSTALL.md`
- Modify: `README.md`
- Modify: `README_CN.md`
- Modify: `CHANGELOG.md`
- Modify: `docs/superpowers/specs/2026-08-13-deepseek-codex-vision-design.md`

**Interfaces:**
- Documents Windows Claude Code installation and Codex isolation configuration.

- [ ] **Step 1: Add documentation checks that assert required configuration names and install paths are present.**
- [ ] **Step 2: Run the documentation checks and confirm they fail before documentation changes.**
- [ ] **Step 3: Update configuration examples, installation instructions, architecture notes, and attribution.**
- [ ] **Step 4: Run `python -m pytest -q`, `python -m py_compile vision_client.py vision_backends.py vision_packet.py vision_orchestrator.py vision_proxy.py`, and the skill validator.**
- [ ] **Step 5: Commit with `docs: document DeepSeek Codex vision bridge`.**

### Task 5: Publish the public fork

**Files:**
- Verify: complete repository diff and Git history.

**Interfaces:**
- Produces: a public GitHub fork, pushed feature branch, and draft pull request URL.

- [ ] **Step 1: Run fresh full verification and inspect `git status -sb` plus `git diff --check`.**
- [ ] **Step 2: Create or locate the authenticated user's public fork and configure `upstream`/`origin` remotes safely.**
- [ ] **Step 3: Push `agent/deepseek-codex-vision` with tracking.**
- [ ] **Step 4: Open a draft pull request against the fork's default branch with changes, rationale, impact, and checks.**
- [ ] **Step 5: Report the public repository, branch, commit, PR, and any live Codex smoke-test limitation.**
