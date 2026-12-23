"""Arabic text helpers: normalisation for comparison only (never for display)."""
import re
import unicodedata

HARAKAT = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u08D3-\u08FF]")
TATWEEL = "\u0640"
NON_LETTER = re.compile(r"[^\u0621-\u064A\u0671\s]")
ALEF = re.compile(r"[\u0622\u0623\u0625\u0671\u0672\u0673]")
ARABIC_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def normalize(text: str) -> str:
    """Strip diacritics, Quranic marks, punctuation and spelling variants so two
    sources of the same words compare equal. Used ONLY to verify; the rendered
    text is always the exact verified string with its diacritics."""
    t = unicodedata.normalize("NFC", text)
    t = HARAKAT.sub("", t).replace(TATWEEL, "")
    t = ALEF.sub("ا", t)
    t = t.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    t = NON_LETTER.sub(" ", t)
    # common Uthmani/imlai spelling differences
    t = re.sub(r"\bالسموات\b", "السماوات", t)
    return re.sub(r"\s+", " ", t).strip()


def words(text: str):
    return normalize(text).split()


def word_count(text: str) -> int:
    return len(text.split())


def to_arabic_digits(n) -> str:
    return str(n).translate(ARABIC_DIGITS)


def has_diacritics(text: str) -> bool:
    return bool(HARAKAT.search(text))
