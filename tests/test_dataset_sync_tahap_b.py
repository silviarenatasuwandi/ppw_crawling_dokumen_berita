"""Pengujian Tahap B — Sinkronisasi Dataset dan Portabilitas Path."""

import csv
import json
from pathlib import Path
import tempfile
import unittest

import main as main_module
from src.crawler.url_collector import URLCollector


class TestDatasetSyncTahapB(unittest.TestCase):
    def test_default_dataset_path_is_portable_relative_to_project_root(self) -> None:
        expected = main_module.PROJECT_ROOT / "data" / "source" / "detiksport_10_artikel.csv"
        self.assertEqual(main_module.DEFAULT_DATASET_PATH, expected)
        self.assertNotIn("TextRank_DetikSport_10", str(main_module.DEFAULT_DATASET_PATH))

    def test_extracted_articles_json_integrity(self) -> None:
        json_path = main_module.PROJECT_ROOT / "data" / "extracted" / "extracted_articles.json"
        self.assertTrue(json_path.is_file(), "extracted_articles.json harus tersedia.")
        data = json.loads(json_path.read_text(encoding="utf-8"))
        self.assertEqual(len(data), 10)

        ids = [str(item.get("article_id", "")).strip() for item in data]
        urls = [URLCollector.normalize_url(str(item.get("url", ""))) for item in data]
        self.assertEqual(len(set(ids)), 10, "Terdapat article_id duplikat pada JSON.")
        self.assertEqual(len(set(urls)), 10, "Terdapat URL duplikat pada JSON.")

        for item in data:
            self.assertTrue(str(item.get("title", "")).strip(), "Judul artikel kosong.")
            self.assertTrue(str(item.get("content", "")).strip(), "Konten artikel kosong.")
            self.assertTrue(
                URLCollector.is_valid_article_url(str(item.get("url", ""))),
                f"URL bukan DetikSport valid: {item.get('url')}",
            )

    def test_load_detiksport_csv_in_temp_dir(self) -> None:
        json_path = main_module.PROJECT_ROOT / "data" / "extracted" / "extracted_articles.json"
        articles = json.loads(json_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as tmpdir:
            csv_path = Path(tmpdir) / "detiksport_10_artikel.csv"
            with csv_path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(
                    handle,
                    fieldnames=list(main_module.REQUIRED_DATASET_COLUMNS),
                )
                writer.writeheader()
                for art in articles:
                    writer.writerow(
                        {
                            "id": art["article_id"],
                            "judul": art["title"],
                            "url": art["url"],
                            "tanggal": art["published_date"],
                            "kategori": art["category"],
                            "isi_berita": art["content"],
                        }
                    )

            loaded = main_module.load_detikspor_dataset(csv_path)
            self.assertEqual(len(loaded), 10)
            self.assertEqual([a["article_id"] for a in loaded], [a["article_id"] for a in articles])
            self.assertEqual([a["url"] for a in loaded], [a["url"] for a in articles])

    def test_load_detiksport_csv_rejects_duplicate_and_over_limit(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            dup_csv = Path(tmpdir) / "dup.csv"
            with dup_csv.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(main_module.REQUIRED_DATASET_COLUMNS))
                writer.writeheader()
                for _ in range(2):
                    writer.writerow(
                        {
                            "id": "1",
                            "judul": "Judul",
                            "url": "https://sport.detik.com/raket/d-8792399/test",
                            "tanggal": "2026-12-10 19:10:50",
                            "kategori": "Raket",
                            "isi_berita": "Isi artikel.",
                        }
                    )
            with self.assertRaises(ValueError):
                main_module.load_detikspor_dataset(dup_csv)


if __name__ == "__main__":
    unittest.main()
