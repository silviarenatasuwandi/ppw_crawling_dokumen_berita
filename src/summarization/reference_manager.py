"""Modul pengelolaan template dan validasi Human Reference Summary.

Modul ini menyiapkan template JSON dan Markdown berbasis artikel asli hasil
ekstraksi (tanpa menyalin ringkasan TextRank), menyediakan validasi ketat untuk
anotasi manusia, serta mengelola pembaruan anotasi secara aman sebelum tahap
evaluasi ROUGE dijalankan.
"""

from datetime import datetime
import json
import logging
from pathlib import Path
import re
from typing import Any, Sequence

from config import EXTRACTED_DATA_DIR, REFERENCE_DATA_DIR
from src.preprocessing.sentence_splitter import split_sentences

logger = logging.getLogger(__name__)

VALID_ANNOTATION_STATUSES = ("pending", "reviewed", "approved")
_URL_READ_ID_RE = re.compile(r"/read/(\d+)/")


class ReferenceSummaryManager:
    """Pengelola template, pembaruan anotasi, dan validasi Human Reference Summary."""

    def __init__(
        self,
        extracted_dir: str | Path = EXTRACTED_DATA_DIR,
        reference_dir: str | Path = REFERENCE_DATA_DIR,
    ) -> None:
        self.extracted_dir = Path(extracted_dir)
        self.reference_dir = Path(reference_dir)

    @staticmethod
    def resolve_article_id(article: dict[str, Any]) -> str:
        """Menentukan article_id konsisten dari field article_id atau path URL Liputan6."""
        if article.get("article_id") is not None and str(article["article_id"]).strip():
            return str(article["article_id"]).strip()
        url = str(article.get("url") or article.get("source_url") or "")
        match = _URL_READ_ID_RE.search(url)
        if match:
            return match.group(1)
        raise ValueError(f"article_id tidak dapat ditentukan untuk artikel dengan URL: {url!r}")

    @staticmethod
    def count_sentences(text: str | None) -> int:
        """Menghitung jumlah kalimat pada teks reference summary."""
        if not isinstance(text, str) or not text.strip():
            return 0
        return len(split_sentences(text))

    def load_source_articles(self, input_path: str | Path | None = None) -> list[dict[str, Any]]:
        """Memuat artikel asli hasil ekstraksi (bukan dari ringkasan TextRank)."""
        source_path = (
            Path(input_path)
            if input_path
            else self.extracted_dir / "extracted_articles.json"
        )
        if not source_path.exists():
            raise FileNotFoundError(f"Berkas artikel sumber tidak ditemukan: {source_path}")

        data = json.loads(source_path.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise ValueError(f"Format JSON artikel sumber tidak valid: {source_path}")
        return data

    def create_template_payload(
        self,
        source_articles: Sequence[dict[str, Any]],
    ) -> dict[str, Any]:
        """Membangun struktur template kosong (status 'pending') untuk anotasi manusia."""
        entries: list[dict[str, Any]] = []
        seen_ids: set[str] = set()

        for article in source_articles:
            aid = self.resolve_article_id(article)
            if aid in seen_ids:
                raise ValueError(f"Duplikasi article_id pada data sumber: {aid}")
            seen_ids.add(aid)

            source_url = str(article.get("url") or article.get("source_url") or "").strip()
            if not source_url:
                raise ValueError(f"source_url kosong untuk article_id={aid}")

            entries.append(
                {
                    "article_id": aid,
                    "title": str(article.get("title") or "").strip(),
                    "source_url": source_url,
                    "reference_summary": "",
                    "reference_sentence_count": 0,
                    "annotator": "",
                    "annotation_status": "pending",
                    "notes": "",
                }
            )

        return {
            "generated_at": datetime.now().isoformat(),
            "source_file": str(self.extracted_dir / "extracted_articles.json"),
            "annotation_guidelines": [
                "Baca artikel asli secara keseluruhan sebelum menulis ringkasan.",
                "Identifikasi topik utama, fakta inti, informasi pendukung relevan, dan kesimpulan artikel.",
                "Susun kembali ringkasan dengan bahasa sendiri tanpa menyalin hasil TextRank.",
                "Jangan menambahkan fakta atau opini di luar isi artikel asli.",
                "Pastikan ringkasan dapat dipahami secara mandiri tanpa membaca artikel penuh.",
            ],
            "status_counts": {
                "total": len(entries),
                "pending": len(entries),
                "reviewed": 0,
                "approved": 0,
            },
            "references": entries,
        }

    def save_template(
        self,
        payload: dict[str, Any],
        output_path: str | Path | None = None,
    ) -> Path:
        """Menyimpan payload reference summary ke berkas JSON."""
        target_path = (
            Path(output_path)
            if output_path
            else self.reference_dir / "reference_summaries_template.json"
        )
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )
        logger.info("Menyimpan template reference summary ke %s.", target_path)
        return target_path

    def validate_references(
        self,
        payload: dict[str, Any],
        source_articles: Sequence[dict[str, Any]] | None = None,
        expected_count: int = 5,
        require_non_empty: bool = False,
    ) -> dict[str, Any]:
        """Memvalidasi seluruh aturan kelengkapan dan konsistensi reference summary."""
        references = payload.get("references")
        if not isinstance(references, list):
            raise ValueError("Field 'references' harus berupa list.")

        if expected_count is not None and len(references) != expected_count:
            raise ValueError(
                f"Jumlah artikel reference ({len(references)}) harus tepat {expected_count}."
            )

        expected_ids: set[str] | None = None
        if source_articles is not None:
            expected_ids = {self.resolve_article_id(art) for art in source_articles}

        seen_ids: set[str] = set()
        status_counts = {status: 0 for status in VALID_ANNOTATION_STATUSES}
        approved_ids: list[str] = []

        for entry in references:
            aid = str(entry.get("article_id") or "").strip()
            if not aid:
                raise ValueError("Ditemukan entri tanpa article_id.")
            if aid in seen_ids:
                raise ValueError(f"Duplikasi article_id terdeteksi: {aid}")
            seen_ids.add(aid)

            if expected_ids is not None and aid not in expected_ids:
                raise ValueError(f"article_id {aid} tidak ditemukan pada artikel sumber.")

            source_url = str(entry.get("source_url") or "").strip()
            if not source_url:
                raise ValueError(f"source_url kosong untuk article_id={aid}.")

            status = str(entry.get("annotation_status") or "").strip()
            if status not in VALID_ANNOTATION_STATUSES:
                raise ValueError(
                    f"annotation_status tidak valid untuk article_id={aid}: {status!r}. "
                    f"Pilihan: {VALID_ANNOTATION_STATUSES}"
                )
            status_counts[status] += 1

            summary_text = str(entry.get("reference_summary") or "")
            declared_count = int(entry.get("reference_sentence_count", 0))
            actual_count = self.count_sentences(summary_text)

            if (require_non_empty or status in ("reviewed", "approved")) and not summary_text.strip():
                raise ValueError(
                    f"article_id={aid} berstatus {status!r} tetapi reference_summary masih kosong."
                )
            if declared_count > 0 and not summary_text.strip():
                raise ValueError(
                    f"article_id={aid} memiliki reference_sentence_count={declared_count} tetapi reference_summary kosong."
                )
            if declared_count != actual_count:
                raise ValueError(
                    f"Jumlah kalimat tidak sesuai untuk article_id={aid}: "
                    f"tercatat={declared_count}, aktual={actual_count}."
                )

            if status == "approved":
                approved_ids.append(aid)

        if expected_ids is not None and seen_ids != expected_ids:
            missing = sorted(expected_ids - seen_ids)
            raise ValueError(f"Artikel sumber belum tercakup pada reference: {missing}")

        return {
            "total_articles": len(references),
            "filled_count": sum(
                1 for entry in references if str(entry.get("reference_summary") or "").strip()
            ),
            "status_counts": status_counts,
            "approved_count": len(approved_ids),
            "ready_for_rouge": len(approved_ids) == len(references) and len(references) > 0,
            "all_ids_valid": True,
            "no_duplicates": True,
        }

    def update_annotation(
        self,
        template_path: str | Path,
        article_id: str,
        reference_summary: str,
        annotator: str,
        annotation_status: str = "reviewed",
        notes: str = "",
        sentence_count: int | None = None,
    ) -> dict[str, Any]:
        """Memperbarui anotasi satu artikel pada file JSON tanpa menghapus artikel lain."""
        target_path = Path(template_path)
        if not target_path.exists():
            raise FileNotFoundError(f"Berkas template reference tidak ditemukan: {target_path}")

        if annotation_status not in VALID_ANNOTATION_STATUSES:
            raise ValueError(
                f"annotation_status tidak valid: {annotation_status!r}. "
                f"Pilihan: {VALID_ANNOTATION_STATUSES}"
            )

        clean_summary = (reference_summary or "").strip()
        if annotation_status in ("reviewed", "approved") and not clean_summary:
            raise ValueError("reference_summary tidak boleh kosong untuk status 'reviewed' atau 'approved'.")

        actual_count = self.count_sentences(clean_summary)
        if sentence_count is not None and int(sentence_count) != actual_count:
            raise ValueError(
                f"sentence_count ({sentence_count}) tidak sesuai dengan jumlah kalimat aktual ({actual_count})."
            )

        payload = json.loads(target_path.read_text(encoding="utf-8"))
        references = payload.get("references") or []
        target_id = str(article_id).strip()

        updated_entry = None
        for entry in references:
            if str(entry.get("article_id")) == target_id:
                entry["reference_summary"] = clean_summary
                entry["reference_sentence_count"] = actual_count
                entry["annotator"] = (annotator or "").strip()
                entry["annotation_status"] = annotation_status
                entry["notes"] = (notes or "").strip()
                updated_entry = entry
                break

        if updated_entry is None:
            raise KeyError(f"article_id={target_id} tidak ditemukan pada {target_path}.")

        validation = self.validate_references(
            payload,
            expected_count=len(references),
        )
        payload["status_counts"] = {
            "total": validation["total_articles"],
            **validation["status_counts"],
        }
        payload["updated_at"] = datetime.now().isoformat()

        self.save_template(payload, output_path=target_path)
        return updated_entry

    @staticmethod
    def get_approved_references(payload: dict[str, Any], require_all: bool = True) -> list[dict[str, Any]]:
        """Mengembalikan hanya entri berstatus 'approved' sebagai gold reference evaluasi."""
        references = list(payload.get("references") or [])
        approved = [
            entry
            for entry in references
            if entry.get("annotation_status") == "approved" and str(entry.get("reference_summary") or "").strip()
        ]
        if require_all and len(approved) != len(references):
            pending_ids = [
                str(entry.get("article_id"))
                for entry in references
                if entry.get("annotation_status") != "approved"
            ]
            raise ValueError(
                f"Reference summary belum disetujui sepenuhnya. Artikel belum 'approved': {pending_ids}"
            )
        return approved

    def build_markdown_template(self, source_articles: Sequence[dict[str, Any]]) -> str:
        """Menyusun dokumen TEMPLATE_REFERENCE_SUMMARY.md beserta pedoman dan teks lengkap artikel."""
        lines: list[str] = [
            "# Template Anotasi Human Reference Summary",
            "",
            "Dokumen ini digunakan oleh anotator manusia untuk menyusun **Human Reference Summary** secara manual terhadap 5 artikel aktual Liputan6 Kesehatan sebagai pembanding objektif pada tahap evaluasi ROUGE.",
            "",
            "## Pedoman Penulisan Reference Summary",
            "",
            "1. Baca isi artikel asli secara keseluruhan sebelum menulis ringkasan.",
            "2. Identifikasi **topik utama**, **fakta atau informasi paling penting**, **informasi pendukung yang relevan**, serta **kesimpulan atau pesan utama** artikel.",
            "3. Susun kembali ringkasan menggunakan bahasa sendiri yang jelas dan ringkas (bukan menyalin hasil TextRank).",
            "4. Jangan menambahkan informasi, asumsi, atau fakta dari luar teks artikel.",
            "5. Hindari detail kecil yang tidak relevan dengan topik utama.",
            "6. Pastikan ringkasan dapat dipahami secara utuh tanpa harus membaca artikel asli.",
            "7. Usahakan panjang ringkasan relatif sebanding dengan ringkasan sistem (~20% jumlah kalimat), namun utamakan kualitas dan kelengkapan makna daripada memaksakan jumlah kalimat yang sama.",
            "8. Periksa kembali fakta, konteks, dan jumlah kalimat sebelum mengubah status menjadi `reviewed` atau `approved` pada berkas [data/reference/reference_summaries_template.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/reference/reference_summaries_template.json).",
            "",
            "---",
            "",
        ]

        for idx, article in enumerate(source_articles, start=1):
            aid = self.resolve_article_id(article)
            title = str(article.get("title") or "").strip()
            url = str(article.get("url") or "").strip()
            category = str(article.get("category") or "-")
            author = str(article.get("author") or "-")
            published_date = str(article.get("published_date") or "-")
            content = str(article.get("content") or "").strip()

            lines.extend(
                [
                    f"## Artikel {idx} — `{aid}`",
                    "",
                    f"- **ID Artikel**: `{aid}`",
                    f"- **Judul Artikel**: {title}",
                    f"- **URL Sumber**: {url}",
                    f"- **Kategori**: `{category}` | **Penulis**: {author} | **Tanggal Terbit**: {published_date}",
                    "- **Status Anotasi**: `pending`",
                    "- **Anotator**: *(isi nama anotator)*",
                    "",
                    "### Isi Artikel Asli Lengkap",
                    "",
                    content,
                    "",
                    "### Kolom Reference Summary (Diisi Manusia)",
                    "",
                    "- **Reference Summary**:",
                    "  > *(Tulis ringkasan acuan dengan bahasa sendiri di sini berdasarkan topik utama, fakta inti, informasi pendukung relevan, dan kesimpulan artikel.)*",
                    "- **Jumlah Kalimat (`reference_sentence_count`)**: `0`",
                    "- **Catatan Anotasi (`notes`)**: *(Opsional: catat poin utama atau pertimbangan anotasi)*",
                    "",
                    "---",
                    "",
                ]
            )

        return "\n".join(lines).rstrip() + "\n"

    def generate_templates_from_extracted(
        self,
        extracted_path: str | Path | None = None,
        json_output_path: str | Path | None = None,
        markdown_output_path: str | Path | None = None,
    ) -> dict[str, Any]:
        """Membuat template JSON dan Markdown dari artikel aktual hasil ekstraksi."""
        source_articles = self.load_source_articles(input_path=extracted_path)
        payload = self.create_template_payload(source_articles)
        validation = self.validate_references(
            payload,
            source_articles=source_articles,
            expected_count=len(source_articles),
        )

        saved_json = self.save_template(payload, output_path=json_output_path)

        md_target = (
            Path(markdown_output_path)
            if markdown_output_path
            else Path("reports") / "TEMPLATE_REFERENCE_SUMMARY.md"
        )
        md_target.parent.mkdir(parents=True, exist_ok=True)
        md_target.write_text(
            self.build_markdown_template(source_articles),
            encoding="utf-8",
        )
        logger.info("Menyimpan template Markdown reference summary ke %s.", md_target)

        return {
            "json_file": str(saved_json),
            "markdown_file": str(md_target),
            "validation": validation,
            "payload": payload,
        }
