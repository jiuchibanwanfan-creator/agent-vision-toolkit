#!/usr/bin/env python3
"""Mode-aware orchestration for DeepSeek vision packets."""

from __future__ import annotations

import os
from typing import Callable

from vision_packet import (
    build_audit_prompt,
    build_vision_prompt,
    merge_strict_packets,
    normalize_packet,
    validate_mode,
)


DescribeCallable = Callable[[list[str], str, int], str]


def analyze_images(
    image_urls: list[str],
    task_hint: str,
    describe_once: DescribeCallable,
    max_tokens: int = 4096,
    mode: str | None = None,
) -> str:
    """Analyze images in one pass, or two independent passes in strict mode."""
    selected_mode = validate_mode(mode or os.environ.get("VISION_MODE", "standard"))
    global_prompt = build_vision_prompt(task_hint, selected_mode, len(image_urls))
    global_result = describe_once(image_urls, global_prompt, max_tokens)
    if selected_mode != "strict":
        return normalize_packet(global_result, selected_mode, ["global"])
    audit_prompt = build_audit_prompt(task_hint, len(image_urls))
    audit_result = describe_once(image_urls, audit_prompt, max_tokens)
    return merge_strict_packets(global_result, audit_result)
