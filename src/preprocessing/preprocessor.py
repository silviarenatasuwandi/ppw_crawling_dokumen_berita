"""Pipeline preprocessing teks bahasa Indonesia untuk proyek TextRank Summarization.

Menggabungkan tahapan secara berurutan:
1. Cleaning dan case folding (cleaning.py)
2. Tokenisasi kata (tokenization.py)
3. Stopword removal (stopwords.py)
4. Stemming bahasa Indonesia dengan Sastrawi (tokenization.py)
"""

from datetime import datetime
import json
import logging
from pathlib import Path
import re
from typing import Any

from config import EXTRACTED_DATA_DIR, PROCESSED_DATA_DIR
from src.preprocessing.cleaning import clean_text
from src.preprocessing.stopwords import get_indonesian_stopwords, remove_stopwords
from src.preprocessing.tokenization import stem_tokens_with_trace, tokenize_words

logger = logging.getLogger(__name__)

_URL_READ_ID_RE = re.compile(r"/read/(\d+)/")


class TextPreprocessor:
    """Pipeline preprocessing teks artikel berita kesehatan berbahasa Indonesia."""

    def __init__(
        self,
        stopwords: set[str] | frozenset[str] | None = None,
        processed_dir: str | Path = PROCESSED_DATA_DIR,
        use_nltk_tokenizer: bool = True,
    ) -> None:
        self.stopwords = stopwords if stopwords is not None else get_indonesian_stopwords()
        self.processed_dir = Path(processed_dir)
        self.use_nltk_tokenizer = use_nltk_tokenizer

    @staticmethod
    def _resolve_article_id(article: dict[str, Any]) -> Any:
        if article.get("article_id") is not None:
            return article["article_id"]
        url = str(article.get("url") or "")
        match = _URL_READ_ID_RE.search(url)
        if match:
            return match.group(1)
        return url or None

    def preprocess_text(self, text: str | None) -> dict[str, Any]:
        """Menjalankan seluruh tahapan preprocessing pada satu teks."""
        original = text if isinstance(text, str) else ""
        if not original.strip():
            return {
                "original_content": original,
                "cleaned_content": "",
                "tokens": [],
                "filtered_tokens": [],
                "stemmed_tokens": [],
                "token_mapping": [],
                "processed_text": "",
                "word_count_before": 0,
                "word_count_after": 0,
            }

        # 1. Cleaning dan case folding (tanda baca kalimat tetap dipertahankan)
        cleaned_content = clean_text(original, lowercase=True)
        # 2. Tokenisasi kata
        tokens = tokenize_words(cleaned_content, use_nltk=self.use_nltk_tokenizer)
        # 3. Penghapusan stopword bahasa Indonesia
        filtered_tokens = remove_stopwords(tokens, stopwords=self.stopwords)
        # 4. Stemming bahasa Indonesia setelah stopword removal
        stemmed_tokens, token_mapping = stem_tokens_with_trace(filtered_tokens)

        return {
            "original_content": original,
            "cleaned_content": cleaned_content,
            "tokens": tokens,
            "filtered_tokens": filtered_tokens,
            "stemmed_tokens": stemmed_tokens,
            "token_mapping": token_mapping,
            "processed_text": " ".join(stemmed_tokens),
            "word_count_before": len(tokens),
            "word_count_after": len(stemmed_tokens),
        }

    def preprocess_article(self, article: dict[str, Any]) -> dict[str, Any]:
        """Memproses satu kamus artikel hasil ekstraksi tanpa mengubah kamus aslinya."""
        raw_content = article.get("content")
        result = self.preprocess_text(raw_content)
        status = "processed" if result["cleaned_content"] else "empty_content"

        return {
            "article_id": self._resolve_article_id(article),
            "url": article.get("url"),
            "title": article.get("title"),
            **result,
            "status": status,
            "processed_at": datetime.now().isoformat(),
        }

    def preprocess_batch(self, articles: list[dict[str, Any]]) -> dict[str, Any]:
        """Memproses daftar artikel secara deterministik dengan pencegahan duplikasi URL."""
        processed_items: list[dict[str, Any]] = []
        seen_keys: set[str] = set()
        duplicate_skipped = 0
        empty_count = 0

        for article in articles:
            if not isinstance(article, dict):
                continue
            dedup_key = str(article.get("url") or article.get("article_id") or "").strip()
            if dedup_key:
                if dedup_key in seen_keys:
                    duplicate_skipped += 1
                    continue
                seen_keys.add(dedup_key)

            processed = self.preprocess_article(article)
            if processed["status"] == "empty_content":
                empty_count += 1
            processed_items.append(processed)

        return {
            "articles": processed_items,
            "processed_count": len(processed_items),
            "empty_count": empty_count,
            "duplicate_skipped": duplicate_skipped,
            "total_words_before": sum(item["word_count_before"] for item in processed_items),
            "total_words_after": sum(item["word_count_after"] for item in processed_items),
        }

    def save_processed_to_json(
        self,
        processed_articles: list[dict[str, Any]],
        output_path: str | Path | None = None,
    ) -> Path:
        """Menyimpan hasil preprocessing ke JSON sambil mempertahankan data lama (tanpa duplikasi)."""
        target_path = (
            Path(output_path)
            if output_path
            else self.processed_dir / "processed_articles.json"
        )
        target_path.parent.mkdir(parents=True, exist_ok=True)

        merged: dict[str, dict[str, Any]] = {}
        ordered_fallback: list[dict[str, Any]] = []

        if target_path.exists():
            try:
                existing = json.loads(target_path.read_text(encoding="utf-8"))
                if isinstance(existing, list):
                    for item in existing:
                        if not isinstance(item, dict):
                            continue
                        key = str(item.get("url") or item.get("article_id") or "").strip()
                        if key:
                            merged[key] = item
                        else:
                            ordered_fallback.append(item)
            except (OSError, json.JSONDecodeError) as exc:
                logger.warning("Gagal membaca hasil preprocessing sebelumnya (%s): %s", target_path, exc)

        for item in processed_articles:
            key = str(item.get("url") or item.get("article_id") or "").strip()
            if key:
                merged[key] = item
            else:
                ordered_fallback.append(item)

        payload = list(merged.values()) + ordered_fallback
        target_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info("Berhasil menyimpan %s artikel hasil preprocessing ke %s.", len(payload), target_path)
        return target_path

    def process_extracted_file(
        self,
        input_path: str | Path | None = None,
        output_path: str | Path | None = None,
    ) -> dict[str, Any]:
        """Membaca artikel aktual dari data/extracted/, memproses, dan menyimpan ke data/processed/."""
        source_path = (
            Path(input_path)
            if input_path
            else Path(EXTRACTED_DATA_DIR) / "extracted_articles.json"
        )
        if not source_path.exists():
            raise FileNotFoundError(f"Berkas artikel hasil ekstraksi tidak ditemukan: {source_path}")

        raw_data = json.loads(source_path.read_text(encoding="utf-8"))
        if not isinstance(raw_data, list):
            raise ValueError(f"Format JSON artikel tidak valid (harus list): {source_path}")

        batch_summary = self.preprocess_batch(raw_data)
        saved_path = self.save_processed_to_json(
            batch_summary["articles"],
            output_path=output_path,
        )
        batch_summary["output_file"] = str(saved_path)
        return batch_summary
