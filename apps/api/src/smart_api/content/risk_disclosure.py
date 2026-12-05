# ruff: noqa: E501, RUF001 - user-facing legal text is intentionally long and Persian.
"""Versioned risk-disclosure content (fa/en) and its content hash."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256

DISCLOSURE_KIND = "risk_disclosure"
DISCLOSURE_VERSION = "1.0.0"
SUPPORTED_LANGUAGES = ("fa", "en")

_TEXTS = {
    "en": """# Risk Disclosure

Trading leveraged products such as forex and CFDs carries a high level of risk and can result in the loss of all your capital. Do not trade money you cannot afford to lose.

Past performance and backtest results are not a guarantee of future results. Performance shown in Smart is historical or simulated research, not financial advice.

Smart is not a licensed financial advisor or broker. You are responsible for your trading decisions, for reviewing the broker's terms, and for complying with the laws of your jurisdiction.

By continuing, you confirm that you understand these risks and accept full responsibility for your trading activity.
""",
    "fa": """# افشای ریسک

معامله‌ی محصولات اهرمی مانند فارکس و CFD ریسک بالایی دارد و می‌تواند به از دست رفتن کل سرمایه‌ی شما منجر شود. با پولی معامله نکنید که توان از دست دادنش را ندارید.

عملکرد گذشته و نتایج بک‌تست تضمینی برای نتایج آینده نیست. عملکردی که در Smart نمایش داده می‌شود، پژوهش تاریخی یا شبیه‌سازی‌شده است و توصیه‌ی مالی محسوب نمی‌شود.

Smart مشاور مالی یا کارگزار دارای مجوز نیست. مسئولیت تصمیم‌های معاملاتی، بررسی شرایط کارگزار و رعایت قوانین حوزه‌ی قضایی شما بر عهده‌ی خودتان است.

با ادامه، تأیید می‌کنید که این ریسک‌ها را درک کرده‌اید و مسئولیت کامل فعالیت معاملاتی خود را می‌پذیرید.
""",
}


@dataclass(frozen=True, slots=True)
class Disclosure:
    kind: str
    version: str
    language: str
    text: str
    text_hash: str


def _build(language: str) -> Disclosure:
    text = _TEXTS[language]
    return Disclosure(
        kind=DISCLOSURE_KIND,
        version=DISCLOSURE_VERSION,
        language=language,
        text=text,
        text_hash=sha256(text.encode("utf-8")).hexdigest(),
    )


DISCLOSURES = {language: _build(language) for language in SUPPORTED_LANGUAGES}


def get_disclosure(language: str) -> Disclosure:
    normalized = language.lower().split("-", 1)[0]
    return DISCLOSURES.get(normalized, DISCLOSURES["en"])
