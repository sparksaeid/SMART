"""Every Risk Guard reason has a fa/en message and safe formatting."""

from __future__ import annotations

from smart_risk.limits import RiskReason
from smart_risk.reasons import MESSAGES, risk_message


def test_every_reason_has_both_languages() -> None:
    for reason in RiskReason:
        assert reason in MESSAGES
        assert set(MESSAGES[reason]) == {"en", "fa"}
        assert MESSAGES[reason]["en"].strip()
        assert MESSAGES[reason]["fa"].strip()


def test_messages_format_context_values() -> None:
    for reason in RiskReason:
        for language in ("en", "fa"):
            message = risk_message(
                reason,
                language,
                symbol="EURUSD",
                limit="5",
            )
            assert "{" not in message
            assert message.strip()
