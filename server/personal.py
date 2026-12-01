"""What may go out: numbers shaped like someone's personal data, which a problem written out from the whole screen can
bring in from another window. The pipeline holds such a problem back (server/pipeline.py), and the local model's web
search sends no such words out (server/analyzer.py). A module of its own, which both import: in either one, the other
had to import it inside a function."""
from __future__ import annotations

import re

# Numbers shaped like someone's personal data: a resident registration number, a mobile or landline
# number, a card number (a card network's first digits and the Luhn check, its groups split by dashes or
# not at all) and a bank account (three or four groups of digits split by dashes, 10 to 14 in all, one
# of them at least 4 long, not a date). The problem written out from the whole screen can bring them in
# from another window, such as a messenger beside the problem. ASCII classes, so a Korean particle written
# onto a number ("010-1234-5678" with a particle attached) still ends it; digits after a decimal point are a fraction.
_DASH = "-\u2010-\u2015\u2212\uff0d"          # the hyphen, the Unicode dashes, the minus sign, the full-width hyphen
_START = rf"(?<![{_DASH}\w])(?<!\d[.,])"
_END = rf"(?![{_DASH}\w])(?![.,]\d)"
_SEP = rf"(?:[ \t]?[{_DASH}.][ \t]?|[ \t])"     # a dash or a dot, spaces around it or not, or a space
_RRN = re.compile(rf"{_START}\d{{6}}[ \t]?[{_DASH}][ \t]?[1-8]\d{{6}}{_END}", re.ASCII)
_RRN_SPACED = re.compile(rf"{_START}\d\d(\d\d)(\d\d)[ \t][1-8]\d{{6}}{_END}", re.ASCII)   # a birth date first
_MOBILE = re.compile(rf"{_START}(?:\+82{_SEP}?(?:\(0\))?|\(?0)1[016-9]\)?{_SEP}?\d{{3,4}}{_SEP}?\d{{4}}{_END}", re.ASCII)
_LANDLINE = re.compile(rf"{_START}\(?0(?:2|[3-6][1-5])(?:\)[ \t]?|{_SEP})\d{{3,4}}{_SEP}\d{{4}}{_END}", re.ASCII)
_CARD = re.compile(rf"{_START}(?:2[2-7]\d\d|[3-69]\d{{3}})([{_DASH}]?)\d{{4}}\1\d{{4}}\1\d{{4}}{_END}", re.ASCII)
_AMEX = re.compile(rf"{_START}3[47]\d\d([{_DASH}]?)\d{{6}}\1\d{{5}}{_END}", re.ASCII)
_ACCOUNT = re.compile(rf"{_START}\d{{2,6}}(?:[{_DASH}]\d{{2,7}}){{2,3}}{_END}", re.ASCII)
_DATE = re.compile(rf"(?:19|20)\d\d[{_DASH}](?:0[1-9]|1[0-2])[{_DASH}](?:0[1-9]|[12]\d|3[01])(?!\d)", re.ASCII)


def _luhn(digits: str) -> bool:
    total = 0
    for i, c in enumerate(reversed(digits)):
        d = int(c) * (2 if i % 2 else 1)
        total += d - 9 if d > 9 else d
    return total % 10 == 0


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def personal_data(text: str) -> bool:
    """`text` holds a number shaped like someone's personal data (see above). A phone number made of
    0s and 1s only is a bit string; a problem about phone numbers is held back too."""
    if _RRN.search(text) or _LANDLINE.search(text):
        return True
    if any(set(_digits(m.group())) - {"0", "1"} for m in _MOBILE.finditer(text)):
        return True
    if any(1 <= int(m.group(1)) <= 12 and 1 <= int(m.group(2)) <= 31 for m in _RRN_SPACED.finditer(text)):
        return True
    if any(_luhn(_digits(m.group())) for p in (_CARD, _AMEX) for m in p.finditer(text)):
        return True
    for m in _ACCOUNT.finditer(text):
        groups = re.split(f"[{_DASH}]", m.group())
        if 10 <= sum(map(len, groups)) <= 14 and max(map(len, groups)) >= 4 and not _DATE.match(m.group()):
            return True
    return False
