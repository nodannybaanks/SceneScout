"""Ingest normalization + demo fixture stability tests."""

from __future__ import annotations

import pytest

from scenescout.demo_scene import DEMO_SCENE_TEXT
from scenescout.ingest import normalize_screenplay


def test_demo_scene_contains_required_research_hooks():
    lowered = DEMO_SCENE_TEXT.lower()
    assert "ext." in lowered and "night" in lowered
    assert "december rain" in lowered
    assert "metrolink" in lowered
    assert "midnight" in lowered
    assert "union station" in lowered
    assert "1967 mustang" in lowered
    assert "pigeons" in lowered


def test_normalize_crlf_and_strips():
    result = normalize_screenplay("\r\nEXT. PIER - NIGHT\r\n\r\nWaves.\r\n")
    assert "\r" not in result.text
    assert result.text.startswith("EXT. PIER")


def test_truncation_warning():
    text = "A" * 250
    result = normalize_screenplay(text, max_chars=100)
    assert any("truncated" in w for w in result.warnings)
    assert len(result.text) == 100


def test_missing_heading_warns():
    result = normalize_screenplay("Just some action lines without a slugline.")
    assert any("no standard INT/EXT" in w for w in result.warnings)


def test_empty_input_raises():
    with pytest.raises(ValueError, match="empty"):
        normalize_screenplay("   ")
