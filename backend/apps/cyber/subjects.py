"""Explicit project entity aliases, never fuzzy matching unrelated companies."""
ALIASES = (('中房物业', '中房物业公司', '中房集团成都物业有限公司'),)


def aliases(subject):
    return next((group for group in ALIASES if subject in group or any(name in subject for name in group)), (subject,))


def matches(subject, text):
    return any(alias in text for alias in aliases(subject))
