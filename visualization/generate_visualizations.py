"""Orkestrator utama untuk menghasilkan seluruh gambar visualisasi penelitian."""

import logging
from pathlib import Path
from typing import Any

from visualization.graph_visualization import generate_graph_visualizations
from visualization.pagerank_visualization import generate_pagerank_visualizations
from visualization.pipeline_visualizer import plot_pipeline_diagram
from visualization.rouge_visualizer import generate_rouge_visualizations
from visualization.similarity_visualizer import generate_similarity_heatmaps
from visualization.summary_visualizer import generate_summary_visualizations
from visualization.tfidf_visualizer import generate_tfidf_visualizations

logger = logging.getLogger(__name__)


def generate_all_visualizations(
    output_dir: str | Path = "reports/figures",
    extracted_dir: str | Path = "data/extracted",
    processed_dir: str | Path = "data/processed",
    output_data_dir: str | Path = "data/output",
) -> dict[str, Any]:
    """Menjalankan seluruh modul visualisasi dan mengembalikan daftar path gambar PNG."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    proc = Path(processed_dir)
    out_data = Path(output_data_dir)

    pipeline_fig = plot_pipeline_diagram(
        output_dir=out_dir,
        processed_dir=proc,
        output_data_dir=out_data,
        extracted_dir=extracted_dir,
    )
    tfidf_figs = generate_tfidf_visualizations(
        vectors_path=proc / "sentence_vectors.json",
        output_dir=out_dir,
    )
    similarity_figs = generate_similarity_heatmaps(
        similarity_path=proc / "similarity_scores.json",
        output_dir=out_dir,
    )
    graph_figs = generate_graph_visualizations(
        graph_path=proc / "graph_data.json",
        pagerank_path=proc / "pagerank_scores.json",
        output_dir=out_dir,
    )
    pagerank_figs = generate_pagerank_visualizations(
        pagerank_path=proc / "pagerank_scores.json",
        output_dir=out_dir,
    )
    summary_figs = generate_summary_visualizations(
        summaries_path=out_data / "summaries.json",
        processed_path=proc / "processed_articles.json",
        output_dir=out_dir,
    )
    rouge_figs = generate_rouge_visualizations(
        rouge_path=out_data / "rouge_evaluation.json",
        output_dir=out_dir,
    )

    all_paths = [
        pipeline_fig,
        *tfidf_figs,
        *similarity_figs,
        *graph_figs,
        *pagerank_figs,
        *summary_figs,
        *rouge_figs,
    ]
    return {
        "output_dir": str(out_dir),
        "total_figures": len(all_paths),
        "figures_by_category": {
            "pipeline": [str(pipeline_fig)],
            "tfidf": [str(p) for p in tfidf_figs],
            "similarity": [str(p) for p in similarity_figs],
            "graph": [str(p) for p in graph_figs],
            "pagerank": [str(p) for p in pagerank_figs],
            "summarization": [str(p) for p in summary_figs],
            "rouge": [str(p) for p in rouge_figs],
        },
        "all_files": [str(p) for p in all_paths],
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    manifest = generate_all_visualizations()
    print(f"Generated {manifest['total_figures']} figures in {manifest['output_dir']}")
    for file_path in manifest["all_files"]:
        print(" -", file_path)
