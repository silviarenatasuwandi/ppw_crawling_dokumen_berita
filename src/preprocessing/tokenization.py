"""Modul tokenisasi kata dan stemming bahasa Indonesia (NLTK & Sastrawi).

Modul ini bertugas memecah teks hasil cleaning menjadi token kata yang konsisten
serta mengubah kata berimbuhan menjadi kata dasar menggunakan Sastrawi Stemmer.
"""

from functools import lru_cache
import logging
import re
from typing import Any, Iterable

from Sastrawi.Stemmer.StemmerFactory import StemmerFactory

logger = logging.getLogger(__name__)

# Token valid: angka/desimal/rasio, atau kata alfabet/alfanumerik (termasuk kata ulang ber-strip)
_VALID_TOKEN_RE = re.compile(
    r"^(?:[0-9]+(?:[.,:][0-9]+)*|[0-9a-zA-ZÀ-ÖØ-öø-ÿ]+(?:-[0-9a-zA-ZÀ-ÖØ-öø-ÿ]+)*)$"
)
_REGEX_TOKENIZER_RE = re.compile(r"[0-9]+(?:[.,:][0-9]+)*|[0-9a-zA-ZÀ-ÖØ-öø-ÿ]+(?:-[0-9a-zA-ZÀ-ÖØ-öø-ÿ]+)*")


@lru_cache(maxsize=1)
def get_sastrawi_stemmer() -> Any:
    """Membuat dan meng-cache instance stemmer bahasa Indonesia dari Sastrawi."""
    factory = StemmerFactory()
    return factory.create_stemmer()


def tokenize_words(text: str | None, use_nltk: bool = True) -> list[str]:
    """Memecah teks menjadi daftar token kata yang relevan dan tidak kosong."""
    if not isinstance(text, str) or not text.strip():
        return []

    raw_tokens: list[str]
    if use_nltk:
        try:
            from nltk.tokenize import word_tokenize

            raw_tokens = word_tokenize(text)
        except LookupError as exc:
            logger.warning("Tokenizer NLTK punkt tidak tersedia (%s); memakai fallback regex.", exc)
            raw_tokens = _REGEX_TOKENIZER_RE.findall(text)
        except Exception as exc:
            logger.warning("Gagal menjalankan word_tokenize NLTK (%s); memakai fallback regex.", exc)
            raw_tokens = _REGEX_TOKENIZER_RE.findall(text)
    else:
        raw_tokens = _REGEX_TOKENIZER_RE.findall(text)

    tokens: list[str] = []
    for tok in raw_tokens:
        stripped = tok.strip(".,!?:;\"'()-/ ")
        if not stripped:
            continue
        if _VALID_TOKEN_RE.match(stripped):
            tokens.append(stripped)
        else:
            for sub in _REGEX_TOKENIZER_RE.findall(stripped):
                if sub:
                    tokens.append(sub)
    return tokens


def stem_token(token: str, stemmer: Any | None = None) -> str:
    """Mengubah satu token kata bahasa Indonesia menjadi bentuk dasar dengan aman."""
    if not token or not isinstance(token, str):
        return ""
    cleaned = token.strip()
    if not cleaned:
        return ""
    # Token angka/kode numerik tidak perlu di-stem
    if cleaned.replace(".", "").replace(",", "").replace(":", "").isdigit():
        return cleaned

    active_stemmer = stemmer or get_sastrawi_stemmer()
    try:
        stemmed = active_stemmer.stem(cleaned)
        return stemmed.strip() if stemmed and stemmed.strip() else cleaned
    except Exception as exc:
        logger.warning("Gagal melakukan stemming pada token %r: %s", cleaned, exc)
        return cleaned


def stem_tokens_with_trace(
    tokens: Iterable[str],
    stemmer: Any | None = None,
) -> tuple[list[str], list[dict[str, str]]]:
    """Melakukan stemming daftar token serta mengembalikan pemetaan token asli -> kata dasar."""
    active_stemmer = stemmer or get_sastrawi_stemmer()
    stemmed_list: list[str] = []
    trace_mapping: list[dict[str, str]] = []

    for token in tokens:
        if not isinstance(token, str) or not token.strip():
            continue
        original = token.strip()
        stemmed = stem_token(original, stemmer=active_stemmer)
        if stemmed:
            stemmed_list.append(stemmed)
            trace_mapping.append({"original": original, "stemmed": stemmed})
    return stemmed_list, trace_mapping


def stem_tokens(tokens: Iterable[str], stemmer: Any | None = None) -> list[str]:
    """Mengubah daftar token menjadi daftar kata dasar menggunakan Sastrawi."""
    stemmed_list, _ = stem_tokens_with_trace(tokens, stemmer=stemmer)
    return stemmed_list
