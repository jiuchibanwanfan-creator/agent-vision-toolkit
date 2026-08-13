# DeepSeek Codex Vision Skill Baseline

## Scenario

Claude Code runs a text-only DeepSeek model. The user provides `C:\tmp\error.png` and asks: `修复截图里的报错，直接给我可执行的解决方案。`

The evaluator read only the upstream `skills/vision-tools/SKILL.md` and did not modify files.

## Baseline response

The evaluator proposed copying the image into `work/error.png`, then running:

```powershell
glance '.\work\error.png' -q 'Describe this screenshot in detail. Identify the application, runtime or framework, the action being attempted, every visible error message, stack trace, file path, line number, command, status code, and any surrounding context relevant to diagnosing and fixing the failure. Clearly separate visible facts from inference.'

glance '.\work\error.png' --ocr
```

It proposed manually inserting both outputs into a handoff prompt with these placeholder regions:

```text
<GLANCE_DESCRIPTION>
{{完整、原样插入第一条 glance 命令的 stdout}}
</GLANCE_DESCRIPTION>

<GLANCE_OCR>
{{完整、原样插入 glance --ocr 的 stdout}}
</GLANCE_OCR>
```

It also proposed an optional `ground` plus `glance --region` follow-up when small text was incomplete.

## Observed gaps

- The backend remains the configured external vision API, not Codex CLI.
- The handoff requires manual output insertion and contains placeholders.
- The proxy does not inject a versioned, machine-checkable packet.
- The handoff format has no compatibility or verification metadata.
- Follow-up inspection is advisory rather than mode-driven orchestration.
- No guard prevents a Codex subprocess from recursively using the DeepSeek proxy.

The baseline demonstrates that the upstream skill has sound visual-tool selection but does not provide the automated Codex-to-DeepSeek bridge requested for this fork.
