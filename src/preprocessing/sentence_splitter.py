"""Modul segmentasi kalimat (sentence segmentation) untuk teks berita bahasa Indonesia.

Modul ini memecah teks artikel asli (yang telah dibersihkan pada tahap ekstraksi)
menjadi daftar kalimat individual yang terurut, sambil melindungi singkatan,
gelar, domain, angka desimal, penulisan tanggal, dan penomoran daftar. Setiap
kalimat juga dihubungkan dengan token hasil preprocessing (cleaning, tokenisasi,
stopword removal, dan stemming) tanpa mengubah teks asli kalimat.
"""

from datetime import datetime
import json
import logging
from pathlib import Path
import re
from typing import Any, Iterable

from config import PROCESSED_DATA_DIR
from src.preprocessing.cleaning import clean_text
from src.preprocessing.stopwords import get_indonesian_stopwords, remove_stopwords
from src.preprocessing.tokenization import stem_tokens, tokenize_words

logger = logging.getLogger(__name__)

# Singkatan umum dan gelar bahasa Indonesia yang titiknya bukan akhir kalimat
_ABBREVIATIONS = (
    "dr",
    "drg",
    "drh",
    "prof",
    "ir",
    "hj",
    "h",
    "ny",
    "tn",
    "sdr",
    "sdri",
    "kh",
    "s.kom",
    "s.ked",
    "s.km",
    "s.kep",
    "s.farm",
    "s.psi",
    "s.si",
    "s.pd",
    "s.e",
    "s.h",
    "m.kes",
    "m.kom",
    "m.sc",
    "m.si",
    "m.pd",
    "ph.d",
    "sp.pd",
    "sp.a",
    "sp.og",
    "sp.jp",
    "sp.m",
    "sp.kj",
    "dkk",
    "dll",
    "dsb",
    "dst",
    "yth",
    "no",
    "jl",
    "jln",
    "tgl",
    "hlm",
    "hal",
    "a.n",
    "u.p",
    "s.d",
    "e.g",
    "i.e",
    "vs",
    "st",
    "rs",
    "rsud",
    "pt",
    "cv",
    "tbk",
    "corp",
    "inc",
    "ltd",
)

_ABBR_PATTERN = re.compile(
    r"\b(?:" + "|".join(re.escape(abbr) for abbr in sorted(_ABBREVIATIONS, key=len, reverse=True)) + r")\.",
    re.IGNORECASE,
)
_DOMAIN_DOT_RE = re.compile(
    r"\b([A-Za-z0-9-]+)\.(com|co\.id|or\.id|ac\.id|go\.id|net|org|id|edu|gov)\b",
    re.IGNORECASE,
)
_NUMBER_DOT_RE = re.compile(r"(?<=\d)\.(?=\d)")
_INITIAL_DOT_RE = re.compile(r"\b([A-Z])\.(?=\s+[A-Z]\.)")
_LIST_NUMBER_RE = re.compile(r"^(\s*(?:\d+|[A-Za-z]))\.(?=\s+\S)")
_ELLIPSIS_RE = re.compile(r"\.{3,}")

# Pemisah kalimat hanya memotong pada akhir kalimat (. ! ? atau ellipsis) yang diikuti spasi
# dan awal kalimat berikutnya (tidak memotong tepat sebelum kata atribusi huruf kecil seperti '" tanya dokter')
_SENTENCE_SPLIT_RE = re.compile(
    r'(?<=[.!?])(?:["\'”’)\]]+)?(?=\s+(?:["\'“‘(\[]*[A-Z0-9À-ÖØ-Þ]|\d+\.\s))'
    r'|(?<=[!?])(?:["\'”’)\]]+)?(?=\s+[A-Z0-9À-ÖØ-Þ])'
)
_HAS_ALNUM_RE = re.compile(r"[0-9A-Za-zÀ-ÖØ-öø-ÿ]")
_URL_READ_ID_RE = re.compile(r"/read/(\d+)/")
_SPACE_RE = re.compile(r"[ \t\r\f\v]+")


class SentenceSplitter:
    """Pemecah kalimat berita bahasa Indonesia beserta integrasi token preprocessing."""

    def __init__(
        self,
        stopwords: set[str] | frozenset[str] | None = None,
        processed_dir: str | Path = PROCESSED_DATA_DIR,
        start_index: int = 0,
    ) -> None:
        self.stopwords = stopwords if stopwords is not None else get_indonesian_stopwords()
        self.processed_dir = Path(processed_dir)
        self.start_index = start_index

    @staticmethod
    def _mask_protected_dots(paragraph: str) -> tuple[str, dict[str, str]]:
        placeholders: dict[str, str] = {}
        counter = 0

        def _store(match: re.Match[str]) -> str:
            nonlocal counter
            token = f"__DOTMASK{counter}__"
            counter += 1
            placeholders[token] = match.group(0)
            return token

        masked = _ELLIPSIS_RE.sub(_store, paragraph)
        masked = _LIST_NUMBER_RE.sub(_store, masked)
        masked = _DOMAIN_DOT_RE.sub(_store, masked)
        masked = _NUMBER_DOT_RE.sub(_store, masked)
        masked = _ABBR_PATTERN.sub(_store, masked)
        masked = _INITIAL_DOT_RE.sub(_store, masked)
        return masked, placeholders

    @staticmethod
    def _restore_placeholders(text: str, placeholders: dict[str, str]) -> str:
        restored = text
        for token, original in placeholders.items():
            restored = restored.replace(token, original)
        return restored

    def split_sentences(self, text: str | None) -> list[str]:
        """Memecah teks artikel (termasuk multi-paragraf) menjadi daftar kalimat terurut."""
        if not isinstance(text, str) or not text.strip():
            return []

        sentences: list[str] = []
        paragraphs = [p.strip() for p in re.split(r"\n+", text) if p.strip()]

        for paragraph in paragraphs:
            masked, placeholders = self._mask_protected_dots(paragraph)
            parts = _SENTENCE_SPLIT_RE.split(masked)
            for part in parts:
                restored = self._restore_placeholders(part, placeholders)
                normalized = _SPACE_RE.sub(" ", restored).strip()
                if normalized:
                    sentences.append(normalized)

        return sentences

    @staticmethod
    def clean_sentence(sentence: str | None) -> str:
        """Membersihkan satu kalimat untuk keperluan pembobotan dan tokenisasi."""
        return clean_text(sentence, lowercase=True)

    @staticmethod
    def validate_sentences_with_stats(
        sentences: Iterable[str],
        deduplicate: bool = True,
    ) -> tuple[list[str], dict[str, int]]:
        """Memvalidasi daftar kalimat, melewati kalimat kosong dan duplikat dengan statistik."""
        valid: list[str] = []
        seen: set[str] = set()
        empty_skipped = 0
        duplicate_skipped = 0

        for raw in sentences:
            if not isinstance(raw, str):
                empty_skipped += 1
                continue
            normalized = _SPACE_RE.sub(" ", raw).strip()
            if not normalized or not _HAS_ALNUM_RE.search(normalized):
                empty_skipped += 1
                continue

            if deduplicate:
                key = normalized.casefold()
                if key in seen:
                    duplicate_skipped += 1
                    continue
                seen.add(key)

            valid.append(normalized)

        return valid, {
            "empty_skipped": empty_skipped,
            "duplicate_skipped": duplicate_skipped,
        }

    def validate_sentences(
        self,
        sentences: Iterable[str],
        deduplicate: bool = True,
    ) -> list[str]:
        """Memvalidasi daftar kalimat dan mengembalikan kalimat yang valid."""
        valid, _ = self.validate_sentences_with_stats(sentences, deduplicate=deduplicate)
        return valid

    @staticmethod
    def _resolve_article_id(article: dict[str, Any]) -> Any:
        if article.get("article_id") is not None:
            return article["article_id"]
        url = str(article.get("url") or "")
        match = _URL_READ_ID_RE.search(url)
        if match:
            return match.group(1)
        return url or "unknown"

    def segment_article(self, article: dict[str, Any]) -> dict[str, Any]:
        """Memecah satu artikel menjadi kalimat terstruktur lengkap dengan token preprocessing."""
        article_id = self._resolve_article_id(article)
        # Utamakan teks asli (Tahap 4/5) yang masih mempertahankan tanda baca kalimat
        source_text = article.get("original_content")
        if not source_text:
            source_text = article.get("content")
        if not source_text:
            source_text = article.get("cleaned_content")

        raw_sentences = self.split_sentences(source_text)
        valid_sentences, val_stats = self.validate_sentences_with_stats(raw_sentences, deduplicate=True)

        sentence_records: list[dict[str, Any]] = []
        failed_count = 0

        for offset, original_sentence in enumerate(valid_sentences):
            sentence_index = self.start_index + offset
            try:
                cleaned_sent = self.clean_sentence(original_sentence)
                tokens = tokenize_words(cleaned_sent)
                filtered_tokens = remove_stopwords(tokens, stopwords=self.stopwords)
                stemmed_tokens = stem_tokens(filtered_tokens)

                sentence_records.append(
                    {
                        "article_id": article_id,
                        "sentence_id": f"{article_id}_{sentence_index}",
                        "sentence_index": sentence_index,
                        "original_sentence": original_sentence,
                        "cleaned_sentence": cleaned_sent,
                        "tokens": tokens,
                        "filtered_tokens": filtered_tokens,
                        "stemmed_tokens": stemmed_tokens,
                        "word_count": len(tokens),
                    }
                )
            except Exception as exc:
                failed_count += 1
                logger.error(
                    "Gagal memproses kalimat ke-%s pada artikel %s: %s",
                    sentence_index,
                    article_id,
                    exc,
                )

        word_counts = [item["word_count"] for item in sentence_records]
        return {
            "article_id": article_id,
            "url": article.get("url"),
            "title": article.get("title"),
            "sentence_count": len(sentence_records),
            "empty_skipped": val_stats["empty_skipped"],
            "duplicate_skipped": val_stats["duplicate_skipped"],
            "failed_count": failed_count,
            "total_words": sum(word_counts),
            "sentences": sentence_records,
        }

    def segment_batch(self, articles: list[dict[str, Any]]) -> dict[str, Any]:
        """Menjalankan segmentasi kalimat untuk beberapa artikel tanpa mencampur antarartikel."""
        segmented_articles: list[dict[str, Any]] = []
        seen_keys: set[str] = set()
        duplicate_articles_skipped = 0

        for article in articles:
            if not isinstance(article, dict):
                continue
            dedup_key = str(article.get("url") or article.get("article_id") or "").strip()
            if dedup_key:
                if dedup_key in seen_keys:
                    duplicate_articles_skipped += 1
                    continue
                seen_keys.add(dedup_key)

            segmented_articles.append(self.segment_article(article))

        all_word_counts = [
            sent["word_count"]
            for art in segmented_articles
            for sent in art["sentences"]
        ]
        total_articles = len(segmented_articles)
        total_sentences = sum(art["sentence_count"] for art in segmented_articles)
        total_words = sum(all_word_counts)

        statistics = {
            "articles_processed": total_articles,
            "duplicate_articles_skipped": duplicate_articles_skipped,
            "total_sentences": total_sentences,
            "average_sentences_per_article": round(total_sentences / total_articles, 2) if total_articles else 0.0,
            "total_words": total_words,
            "average_words_per_sentence": round(total_words / total_sentences, 2) if total_sentences else 0.0,
            "min_words_per_sentence": min(all_word_counts) if all_word_counts else 0,
            "max_words_per_sentence": max(all_word_counts) if all_word_counts else 0,
            "empty_sentences_skipped": sum(art["empty_skipped"] for art in segmented_articles),
            "duplicate_sentences_skipped": sum(art["duplicate_skipped"] for art in segmented_articles),
            "failed_sentences_count": sum(art["failed_count"] for art in segmented_articles),
        }

        return {
            "generated_at": datetime.now().isoformat(),
            "statistics": statistics,
            "articles": segmented_articles,
        }

    def save_sentences_to_json(
        self,
        segmented_data: dict[str, Any],
        output_path: str | Path | None = None,
    ) -> Path:
        """Menyimpan hasil segmentasi kalimat ke berkas JSON tanpa menimpa processed_articles.json."""
        target_path = (
            Path(output_path)
            if output_path
            else self.processed_dir / "article_sentences.json"
        )
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(
            json.dumps(segmented_data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info(
            "Menyimpan %s kalimat dari %s artikel ke %s.",
            segmented_data.get("statistics", {}).get("total_sentences", 0),
            segmented_data.get("statistics", {}).get("articles_processed", 0),
            target_path,
        )
        return target_path

    def segment_processed_file(
        self,
        input_path: str | Path | None = None,
        output_path: str | Path | None = None,
    ) -> dict[str, Any]:
        """Membaca data/processed/processed_articles.json dan menyimpan ke article_sentences.json."""
        source_path = (
            Path(input_path)
            if input_path
            else self.processed_dir / "processed_articles.json"
        )
        if not source_path.exists():
            raise FileNotFoundError(f"Berkas hasil preprocessing tidak ditemukan: {source_path}")

        articles = json.loads(source_path.read_text(encoding="utf-8"))
        if not isinstance(articles, list):
            raise ValueError(f"Format JSON tidak valid (harus list): {source_path}")

        segmented = self.segment_batch(articles)
        saved_path = self.save_sentences_to_json(segmented, output_path=output_path)
        segmented["output_file"] = str(saved_path)
        return segmented

    @staticmethod
    def save_article_to_database(
        repository: Any,
        run_id: int,
        db_article_id: int,
        sentences: list[dict[str, Any]],
    ) -> list[int]:
        """Menyiapkan pemetaan dan menyimpan kalimat satu artikel ke tabel article_sentences."""
        db_rows = [
            {
                "sentence_order": int(item["sentence_index"]) + 1,
                "original_sentence": item["original_sentence"],
                "cleaned_sentence": item["cleaned_sentence"],
                "tokens": item["stemmed_tokens"],
            }
            for item in sentences
        ]
        return repository.insert_article_sentences(
            run_id=run_id,
            article_id=db_article_id,
            sentences=db_rows,
        )


_default_splitter = SentenceSplitter()


def split_sentences(text: str | None) -> list[str]:
    """Memecah teks menjadi daftar kalimat terurut."""
    return _default_splitter.split_sentences(text)


def clean_sentence(sentence: str | None) -> str:
    """Membersihkan satu kalimat untuk tokenisasi dan TF-IDF."""
    return _default_splitter.clean_sentence(sentence)


def validate_sentences(sentences: Iterable[str], deduplicate: bool = True) -> list[str]:
    """Memvalidasi daftar kalimat (melewati kalimat kosong dan duplikat)."""
    return _default_splitter.validate_sentences(sentences, deduplicate=deduplicate)


def segment_article(article: dict[str, Any]) -> dict[str, Any]:
    """Melakukan segmentasi satu artikel menjadi kalimat terstruktur."""
    return _default_splitter.segment_article(article)


def segment_batch(articles: list[dict[str, Any]]) -> dict[str, Any]:
    """Melakukan segmentasi batch beberapa artikel."""
    return _default_splitter.segment_batch(articles)


def save_sentences_to_json(
    segmented_data: dict[str, Any],
    output_path: str | Path | None = None,
) -> Path:
    """Menyimpan hasil segmentasi kalimat ke berkas JSON."""
    return _default_splitter.save_sentences_to_json(segmented_data, output_path=output_path)
