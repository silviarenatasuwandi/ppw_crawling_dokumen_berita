"""Pengujian integrasi aplikasi web Flask menggunakan Flask test client."""

import hashlib
import json
from pathlib import Path
import shutil

import pytest

from app import create_app


@pytest.fixture()
def client():
    app = create_app(base_dir=".", testing=True)
    with app.test_client() as test_client:
        yield test_client


@pytest.fixture()
def isolated_client(tmp_path):
    """Membuat app Flask dengan salinan artefak di tmp_path untuk uji mutasi POST."""
    for sub in ("data/extracted", "data/processed", "data/output", "data/reference", "reports/figures"):
        (tmp_path / sub).mkdir(parents=True, exist_ok=True)

    for src_file in Path("data").rglob("*.json"):
        rel = src_file.relative_to(".")
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, tmp_path / rel)
    for src_csv in Path("data/output").glob("*.csv"):
        shutil.copy2(src_csv, tmp_path / "data/output" / src_csv.name)
    for src_png in Path("reports/figures").glob("*.png"):
        shutil.copy2(src_png, tmp_path / "reports/figures" / src_png.name)

    app = create_app(base_dir=tmp_path, testing=True)
    with app.test_client() as test_client:
        yield test_client, tmp_path


def test_all_read_routes_render_actual_data(client):
    routes = [
        ("/", "Dashboard Penelitian"),
        ("/crawling", "Crawling Berita"),
        ("/articles", "DetikSport"),
        ("/articles/1", "Asa PBSI Genjot Ubed Demi Tembus ke Olimpiade 2028"),
        ("/preprocessing?article_id=1", "Preprocessing"),
        ("/tfidf?article_id=1", "TF-IDF"),
        ("/similarity?article_id=1", "Heatmap Matriks Cosine Similarity"),
        ("/graph?article_id=1", "Node Terisolasi yang Tetap Dipertahankan"),
        ("/pagerank?article_id=1", "PageRank"),
        ("/summarization?article_id=1", "Ringkasan Otomatis TextRank"),
        ("/references?article_id=1", "Daftar Human Reference Summary"),
        ("/evaluation", "PROVISIONAL"),
        ("/visualizations", "Filter Kategori Visualisasi"),
    ]
    for url, expected_text in routes:
        resp = client.get(url)
        assert resp.status_code == 200, f"Route {url} gagal dengan status {resp.status_code}"
        html = resp.get_data(as_text=True)
        assert expected_text in html, f"Konten {expected_text!r} tidak ditemukan pada {url}"


def test_serve_figure_and_404_handling(client):
    resp_ok = client.get("/figures/01_pipeline_textrank.png")
    assert resp_ok.status_code == 200
    assert resp_ok.mimetype == "image/png"
    assert len(resp_ok.data) > 10_000

    resp_missing = client.get("/figures/tidak_ada.png")
    assert resp_missing.status_code == 404

    resp_invalid = client.get("/figures/../config.py")
    assert resp_invalid.status_code == 404

    resp_article_404 = client.get("/articles/99999999")
    assert resp_article_404.status_code == 404


def test_missing_artifact_handled_gracefully(tmp_path):
    app = create_app(base_dir=tmp_path, testing=True)
    with app.test_client() as empty_client:
        for url in ("/", "/articles", "/preprocessing", "/tfidf", "/similarity", "/graph", "/pagerank", "/summarization", "/references", "/evaluation"):
            resp = empty_client.get(url)
            assert resp.status_code == 200
            body = resp.get_data(as_text=True)
            assert "tidak ditemukan" in body.lower() or "belum lengkap" in body.lower()


def test_crawling_input_validation_and_duplicate_prevention(isolated_client):
    tclient, _ = isolated_client

    # Aksi tidak dikenal -> ditolak
    resp_bad_action = tclient.post("/crawling", data={"action": "unknown_action"}, follow_redirects=True)
    assert resp_bad_action.status_code == 200
    assert "tidak dikenali" in resp_bad_action.get_data(as_text=True).lower()

    # Dataset sudah 10/10 -> start_crawl dilewati tanpa mengubah dataset
    resp_skip = tclient.post("/crawling", data={"action": "start_crawl"}, follow_redirects=True)
    assert resp_skip.status_code == 200
    assert "tidak dijalankan" in resp_skip.get_data(as_text=True).lower()


def test_reference_update_and_explicit_approval_workflow(isolated_client):
    tclient, tmp_root = isolated_client
    ref_file = tmp_root / "data/reference/reference_summaries_template.json"

    # Upaya mengubah status ke approved melalui form update biasa harus ditolak
    resp_blocked = tclient.post(
        "/references",
        data={
            "action": "update",
            "article_id": "1",
            "reference_summary": "Kalimat satu. Kalimat dua.",
            "annotator": "Peneliti A",
            "annotation_status": "approved",
        },
        follow_redirects=True,
    )
    assert "Persetujuan Eksplisit" in resp_blocked.get_data(as_text=True)

    # Pembaruan menjadi 'reviewed' diperbolehkan
    resp_rev = tclient.post(
        "/references",
        data={
            "action": "update",
            "article_id": "1",
            "reference_summary": "Kalimat satu. Kalimat dua.",
            "annotator": "Peneliti A",
            "annotation_status": "reviewed",
            "notes": "Ditinjau via UI",
        },
        follow_redirects=True,
    )
    assert resp_rev.status_code == 200
    assert "reviewed" in resp_rev.get_data(as_text=True).lower()

    # Approval tanpa centang kotak konfirmasi eksplisit -> ditolak
    resp_no_confirm = tclient.post(
        "/references",
        data={"action": "approve", "article_id": "1", "annotator": "Peneliti A"},
        follow_redirects=True,
    )
    assert "Persetujuan ditolak" in resp_no_confirm.get_data(as_text=True)

    # Approval dengan centang konfirmasi eksplisit -> berhasil menjadi approved
    resp_approve = tclient.post(
        "/references",
        data={
            "action": "approve",
            "article_id": "1",
            "annotator": "Peneliti A",
            "confirm_approve": "yes",
        },
        follow_redirects=True,
    )
    assert "approved" in resp_approve.get_data(as_text=True).lower()
    updated_payload = json.loads(ref_file.read_text(encoding="utf-8"))
    target = next(r for r in updated_payload["references"] if r["article_id"] == "1")
    assert target["annotation_status"] == "approved"


def test_final_rouge_evaluation_blocked_while_references_pending(isolated_client):
    tclient, tmp_root = isolated_client

    # Masih ada 5 artikel pending -> mode=final wajib ditolak
    resp_final_blocked = tclient.post("/evaluation", data={"mode": "final"}, follow_redirects=True)
    assert resp_final_blocked.status_code == 200
    assert "Evaluasi FINAL ditolak" in resp_final_blocked.get_data(as_text=True)

    # Mode provisional dapat dijalankan dan tetap berstatus provisional
    resp_prov = tclient.post("/evaluation", data={"mode": "provisional"}, follow_redirects=True)
    assert resp_prov.status_code == 200
    assert "PROVISIONAL" in resp_prov.get_data(as_text=True)

    eval_payload = json.loads((tmp_root / "data/output/rouge_evaluation.json").read_text(encoding="utf-8"))
    assert eval_payload["evaluation_status"] == "provisional"
    assert eval_payload["is_final"] is False


def test_read_routes_do_not_modify_actual_research_artifacts(client):
    tracked = [
        Path("data/output/summaries.json"),
        Path("data/reference/reference_summaries_template.json"),
        Path("data/output/rouge_evaluation.json"),
        Path("data/processed/pagerank_scores.json"),
    ]
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in tracked}

    for url in ("/", "/articles", "/preprocessing", "/tfidf", "/similarity", "/graph", "/pagerank", "/summarization", "/references", "/evaluation", "/visualizations"):
        assert client.get(url).status_code == 200

    for p, h in before.items():
        assert hashlib.sha256(p.read_bytes()).hexdigest() == h


def test_graph_route_displays_edge_weights_and_all_articles(client):
    graph_data = json.loads(Path("data/processed/graph_data.json").read_text(encoding="utf-8"))
    assert len(graph_data["articles"]) == 10

    for article in graph_data["articles"]:
        aid = article["article_id"]
        resp = client.get(f"/graph?article_id={aid}")
        assert resp.status_code == 200
        html = resp.get_data(as_text=True)
        assert "0.2" in html
        assert "Cosine Similarity" in html
        assert f"05_graph_similarity_{aid}.png" in html
        assert "Node Terisolasi yang Tetap Dipertahankan" in html

        for edge in article["edges"][:5]:
            assert f"{float(edge['weight']):.3f}" in html

        fig_resp = client.get(f"/figures/05_graph_similarity_{aid}.png")
        assert fig_resp.status_code == 200
        assert fig_resp.mimetype == "image/png"
        assert len(fig_resp.data) > 10_000


def test_graph_threshold_filter_across_all_articles_and_reset(client):
    graph_data = json.loads(Path("data/processed/graph_data.json").read_text(encoding="utf-8"))

    for article in graph_data["articles"]:
        aid = article["article_id"]
        edges = article["edges"]
        expected_020 = [e for e in edges if float(e["weight"]) >= 0.20]
        expected_030 = [e for e in edges if float(e["weight"]) >= 0.30]
        expected_040 = [e for e in edges if float(e["weight"]) >= 0.40]

        # Threshold 0.20, 0.30, 0.40
        for th, expected in ((0.20, expected_020), (0.30, expected_030), (0.40, expected_040)):
            resp = client.get(f"/graph?article_id={aid}&min_similarity={th:.2f}")
            assert resp.status_code == 200
            html = resp.get_data(as_text=True)
            assert f"05_graph_similarity_{aid}.png?min_similarity={th:.2f}" in html
            assert "Minimum Cosine Similarity" in html
            assert "Terapkan Filter" in html
            assert "Reset" in html

            # Edge di atas threshold muncul; sampel edge di bawah threshold tidak muncul di tabel
            for e in expected[:3]:
                assert f"{float(e['weight']):.3f}" in html
            hidden = [e for e in edges if float(e["weight"]) < th]
            for e in hidden[:3]:
                pair_tag = f"S{e['source_index']} ({e['source']})"
                # Cek bahwa pasangan persis source-target yang tersembunyi tidak berada pada HTML tabel
                row_sig = f"<td><code>{pair_tag}</code></td>\n              <td><code>S{e['target_index']} ({e['target']})</code></td>"
                assert row_sig not in html

            dyn_fig = client.get(f"/graph/figure/05_graph_similarity_{aid}.png?min_similarity={th:.2f}")
            assert dyn_fig.status_code == 200
            assert dyn_fig.mimetype == "image/png"
            assert dyn_fig.data.startswith(b"\x89PNG")
            assert len(dyn_fig.data) > 10_000

        # Reset kembali ke 0.20
        reset_resp = client.get(f"/graph?article_id={aid}&min_similarity=0.20")
        assert reset_resp.status_code == 200
        reset_html = reset_resp.get_data(as_text=True)
        assert f"05_graph_similarity_{aid}.png?min_similarity=0.20" in reset_html

    # Validasi input tidak valid fallback ke 0.20 + pesan peringatan
    bad_resp = client.get("/graph?article_id=1&min_similarity=1.50")
    assert bad_resp.status_code == 200
    bad_html = bad_resp.get_data(as_text=True)
    assert "0.20" in bad_html
    assert "dikembalikan ke default 0.20" in bad_html
