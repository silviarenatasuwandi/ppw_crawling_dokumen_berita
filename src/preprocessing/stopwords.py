"""Modul penyaringan kata umum (stopword removal) bahasa Indonesia.

Sumber stopword berasal dari daftar resmi Sastrawi dan korpus NLTK Indonesian,
dengan pengecualian eksplisit untuk kata bermakna klinis/kesehatan (seperti
negasi dan tingkat keparahan/frekuensi) agar konteks berita kesehatan terjaga.
"""

from functools import lru_cache
import logging
from typing import Any, Iterable

from Sastrawi.StopWordRemover.StopWordRemoverFactory import StopWordRemoverFactory

logger = logging.getLogger(__name__)

# Kata penting pada domain berita kesehatan (negasi & pengukur klinis) yang dipertahankan
HEALTH_PRESERVED_WORDS: frozenset[str] = frozenset(
    {
        "tidak",
        "bukan",
        "belum",
        "jangan",
        "tanpa",
        "tinggi",
        "rendah",
        "kurang",
        "lebih",
        "sangat",
        "sering",
        "jarang",
        "selalu",
    }
)


@lru_cache(maxsize=1)
def _load_base_stopwords() -> tuple[frozenset[str], dict[str, Any]]:
    sastrawi_words = set(StopWordRemoverFactory().get_stop_words())
    nltk_words: set[str] = set()
    sources = ["Sastrawi"]

    try:
        from nltk.corpus import stopwords as nltk_stopwords

        nltk_words = set(nltk_stopwords.words("indonesian"))
        sources.append("NLTK Indonesian")
    except LookupError as exc:
        logger.warning("Korpus stopword NLTK Indonesian tidak ditemukan (%s); menggunakan Sastrawi saja.", exc)
    except Exception as exc:
        logger.warning("Gagal memuat stopword NLTK (%s); menggunakan Sastrawi saja.", exc)

    combined = (sastrawi_words | nltk_words) - HEALTH_PRESERVED_WORDS
    metadata = {
        "sources": sources,
        "sastrawi_count": len(sastrawi_words),
        "nltk_count": len(nltk_words),
        "preserved_health_words_count": len(HEALTH_PRESERVED_WORDS),
        "total_active_stopwords": len(combined),
    }
    return frozenset(combined), metadata


def get_stopword_metadata() -> dict[str, Any]:
    """Mengembalikan informasi sumber dan jumlah stopword yang aktif."""
    _, metadata = _load_base_stopwords()
    return dict(metadata)


def get_indonesian_stopwords(
    custom_stopwords: Iterable[str] | None = None,
    preserved_words: Iterable[str] | None = None,
) -> set[str]:
    """Mengembalikan set stopword bahasa Indonesia dengan opsi penyesuaian terarah."""
    base_words, _ = _load_base_stopwords()
    active = set(base_words)
    if custom_stopwords:
        active.update(w.strip().lower() for w in custom_stopwords if w and w.strip())
    if preserved_words:
        active.difference_update(w.strip().lower() for w in preserved_words if w and w.strip())
    active.difference_update(HEALTH_PRESERVED_WORDS)
    return active


def remove_stopwords(
    tokens: Iterable[str],
    stopwords: set[str] | frozenset[str] | None = None,
) -> list[str]:
    """Menghapus stopword dari daftar token sambil mempertahankan urutan token asli."""
    stopword_set = stopwords if stopwords is not None else get_indonesian_stopwords()
    filtered: list[str] = []
    for token in tokens:
        if not isinstance(token, str):
            continue
        cleaned = token.strip()
        if not cleaned:
            continue
        if cleaned.lower() in stopword_set:
            continue
        filtered.append(cleaned)
    return filtered
