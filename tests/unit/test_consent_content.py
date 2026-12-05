"""Unit tests for versioned risk-disclosure content."""

from __future__ import annotations

from hashlib import sha256

from smart_api.content.risk_disclosure import (
    DISCLOSURE_VERSION,
    DISCLOSURES,
    get_disclosure,
)


def test_disclosures_are_versioned_and_hashed() -> None:
    assert set(DISCLOSURES) == {"fa", "en"}
    for language, disclosure in DISCLOSURES.items():
        assert disclosure.version == DISCLOSURE_VERSION
        assert disclosure.language == language
        assert disclosure.text_hash == sha256(disclosure.text.encode("utf-8")).hexdigest()
        assert len(disclosure.text) > 200


def test_unknown_language_falls_back_to_english() -> None:
    assert get_disclosure("de").language == "en"
    assert get_disclosure("fa-IR").language == "fa"
