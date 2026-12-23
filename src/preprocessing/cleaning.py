"""Modul pembersihan teks (text cleaning) untuk artikel berita bahasa Indonesia.

Modul ini membersihkan entitas/tag HTML tersisa, URL, karakter nonrelevan,
menormalisasi spasi dan baris kosong, serta melakukan case folding sambil tetap
mempertahankan huruf, angka, dan tanda baca yang diperlukan untuk segmentasi kalimat.
"""

import html
import re

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_URL_RE = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
# Pertahankan huruf, angka, spasi/newline, serta tanda baca kalimat umum
_IRRELEVANT_CHAR_RE = re.compile(r"[^0-9A-Za-zÀ-ÖØ-öø-ÿ\s.,!?:;\-\"'()/%]")
_HORIZONTAL_SPACE_RE = re.compile(r"[ \t\r\f\v]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")

_CHAR_REPLACEMENTS = str.maketrans(
    {
        "\xa0": " ",
        "\u200b": "",
        "\ufeff": "",
        "\u201c": '"',
        "\u201d": '"',
        "\u2018": "'",
        "\u2019": "'",
        "\u2013": "-",
        "\u2014": "-",
    }
)


def remove_html_and_entities(text: str) -> str:
    """Mendekode entitas HTML dan menghapus tag HTML yang masih tersisa."""
    if not text:
        return ""
    unescaped = html.unescape(text)
    return _HTML_TAG_RE.sub(" ", unescaped)


def remove_urls(text: str) -> str:
    """Menghapus URL (http/https/www) dan alamat email yang masih tersisa di teks."""
    if not text:
        return ""
    cleaned = _URL_RE.sub(" ", text)
    return _EMAIL_RE.sub(" ", cleaned)


def remove_irrelevant_characters(text: str) -> str:
    """Menghapus karakter tidak relevan sambil mempertahankan huruf, angka, dan tanda baca kalimat."""
    if not text:
        return ""
    normalized = text.translate(_CHAR_REPLACEMENTS)
    return _IRRELEVANT_CHAR_RE.sub(" ", normalized)


def normalize_whitespace(text: str) -> str:
    """Merapikan spasi berlebih dan baris kosong tanpa menghilangkan batas paragraf."""
    if not text:
        return ""
    lines = [_HORIZONTAL_SPACE_RE.sub(" ", line).strip() for line in text.splitlines()]
    joined = "\n".join(lines)
    return _MULTI_NEWLINE_RE.sub("\n\n", joined).strip()


def clean_text(text: str | None, lowercase: bool = True) -> str:
    """Menjalankan tahapan pembersihan teks lengkap termasuk case folding.

    Urutan:
    1. Dekode entitas & hapus tag HTML tersisa.
    2. Hapus URL dan email.
    3. Hapus karakter tidak relevan (tetap jaga tanda baca pemisah kalimat).
    4. Rapikan spasi dan baris kosong.
    5. Ubah ke huruf kecil (case folding) bila lowercase=True.
    """
    if not isinstance(text, str) or not text.strip():
        return ""

    step1 = remove_html_and_entities(text)
    step2 = remove_urls(step1)
    step3 = remove_irrelevant_characters(step2)
    step4 = normalize_whitespace(step3)
    return step4.lower() if lowercase else step4
