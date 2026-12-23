-- ============================================================
-- TextRank Summarization - Liputan6 Kesehatan
-- Database: textrank_db
-- DBMS: MySQL 8.0+
-- Import this file using MySQL Workbench or the mysql client.
-- ============================================================

CREATE DATABASE IF NOT EXISTS textrank_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE textrank_db;

-- 1. Artikel hasil crawling dan ekstraksi
CREATE TABLE IF NOT EXISTS articles (
    article_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(500) NOT NULL,
    url VARCHAR(2048) NOT NULL,
    category VARCHAR(150) NULL,
    author VARCHAR(255) NULL,
    published_date DATETIME NULL,
    content LONGTEXT NULL,
    crawled_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status ENUM('discovered', 'crawled', 'extracted', 'processed', 'failed')
        NOT NULL DEFAULT 'discovered',
    error_message TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_articles_url (url(768)),
    KEY idx_articles_status (status),
    KEY idx_articles_published_date (published_date)
) ENGINE=InnoDB;

-- 2. Riwayat setiap eksekusi pipeline pada sebuah artikel
CREATE TABLE IF NOT EXISTS processing_runs (
    run_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    article_id BIGINT UNSIGNED NOT NULL,
    similarity_threshold DECIMAL(8,6) NOT NULL DEFAULT 0.200000,
    damping_factor DECIMAL(8,6) NOT NULL DEFAULT 0.850000,
    max_iterations INT UNSIGNED NOT NULL DEFAULT 100,
    tolerance DECIMAL(12,10) NOT NULL DEFAULT 0.0000010000,
    summary_ratio DECIMAL(8,6) NOT NULL DEFAULT 0.300000,
    status ENUM('pending', 'running', 'completed', 'failed')
        NOT NULL DEFAULT 'pending',
    error_message TEXT NULL,
    started_at DATETIME NULL,
    completed_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_processing_runs_article
        FOREIGN KEY (article_id) REFERENCES articles(article_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    KEY idx_processing_runs_article (article_id),
    KEY idx_processing_runs_status (status)
) ENGINE=InnoDB;

-- 3. Kalimat hasil segmentasi, disertai teks asli dan teks preprocessing
CREATE TABLE IF NOT EXISTS article_sentences (
    sentence_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    run_id BIGINT UNSIGNED NOT NULL,
    article_id BIGINT UNSIGNED NOT NULL,
    sentence_order INT UNSIGNED NOT NULL,
    original_sentence TEXT NOT NULL,
    cleaned_sentence TEXT NULL,
    tokens JSON NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_sentences_run
        FOREIGN KEY (run_id) REFERENCES processing_runs(run_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_sentences_article
        FOREIGN KEY (article_id) REFERENCES articles(article_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    UNIQUE KEY uq_sentence_order_per_run (run_id, sentence_order),
    KEY idx_sentences_article_run (article_id, run_id)
) ENGINE=InnoDB;

-- 4. Representasi TF-IDF untuk setiap kalimat
CREATE TABLE IF NOT EXISTS sentence_vectors (
    vector_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    run_id BIGINT UNSIGNED NOT NULL,
    sentence_id BIGINT UNSIGNED NOT NULL,
    vocabulary JSON NOT NULL,
    tfidf_values JSON NOT NULL,
    vector_norm DOUBLE NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_vectors_run
        FOREIGN KEY (run_id) REFERENCES processing_runs(run_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_vectors_sentence
        FOREIGN KEY (sentence_id) REFERENCES article_sentences(sentence_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    UNIQUE KEY uq_vector_per_sentence_run (run_id, sentence_id)
) ENGINE=InnoDB;

-- 5. Skor cosine similarity untuk pasangan kalimat unik
CREATE TABLE IF NOT EXISTS similarity_scores (
    similarity_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    run_id BIGINT UNSIGNED NOT NULL,
    sentence_a_id BIGINT UNSIGNED NOT NULL,
    sentence_b_id BIGINT UNSIGNED NOT NULL,
    cosine_similarity DOUBLE NOT NULL,
    is_retained BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_similarity_run
        FOREIGN KEY (run_id) REFERENCES processing_runs(run_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_similarity_sentence_a
        FOREIGN KEY (sentence_a_id) REFERENCES article_sentences(sentence_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_similarity_sentence_b
        FOREIGN KEY (sentence_b_id) REFERENCES article_sentences(sentence_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT chk_similarity_pair CHECK (sentence_a_id < sentence_b_id),
    CONSTRAINT chk_cosine_range CHECK (cosine_similarity >= -1 AND cosine_similarity <= 1),
    UNIQUE KEY uq_similarity_pair (run_id, sentence_a_id, sentence_b_id),
    KEY idx_similarity_retained (run_id, is_retained)
) ENGINE=InnoDB;

-- 6. Node graph: satu node untuk setiap kalimat pada processing run
CREATE TABLE IF NOT EXISTS graph_nodes (
    node_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    run_id BIGINT UNSIGNED NOT NULL,
    sentence_id BIGINT UNSIGNED NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_graph_nodes_run
        FOREIGN KEY (run_id) REFERENCES processing_runs(run_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_graph_nodes_sentence
        FOREIGN KEY (sentence_id) REFERENCES article_sentences(sentence_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    UNIQUE KEY uq_graph_node_sentence (run_id, sentence_id)
) ENGINE=InnoDB;

-- 7. Edge graph yang lolos threshold; node terisolasi tetap disimpan di graph_nodes
CREATE TABLE IF NOT EXISTS graph_edges (
    edge_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    run_id BIGINT UNSIGNED NOT NULL,
    source_node_id BIGINT UNSIGNED NOT NULL,
    target_node_id BIGINT UNSIGNED NOT NULL,
    weight DOUBLE NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_graph_edges_run
        FOREIGN KEY (run_id) REFERENCES processing_runs(run_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_graph_edges_source
        FOREIGN KEY (source_node_id) REFERENCES graph_nodes(node_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_graph_edges_target
        FOREIGN KEY (target_node_id) REFERENCES graph_nodes(node_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT chk_graph_edge_order CHECK (source_node_id < target_node_id),
    CONSTRAINT chk_graph_edge_weight CHECK (weight >= 0 AND weight <= 1),
    UNIQUE KEY uq_graph_edge (run_id, source_node_id, target_node_id)
) ENGINE=InnoDB;

-- 8. Skor PageRank/TextRank setiap node
CREATE TABLE IF NOT EXISTS pagerank_scores (
    pagerank_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    run_id BIGINT UNSIGNED NOT NULL,
    node_id BIGINT UNSIGNED NOT NULL,
    sentence_id BIGINT UNSIGNED NOT NULL,
    pagerank_score DOUBLE NOT NULL,
    rank_position INT UNSIGNED NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_pagerank_run
        FOREIGN KEY (run_id) REFERENCES processing_runs(run_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_pagerank_node
        FOREIGN KEY (node_id) REFERENCES graph_nodes(node_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_pagerank_sentence
        FOREIGN KEY (sentence_id) REFERENCES article_sentences(sentence_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    UNIQUE KEY uq_pagerank_node_run (run_id, node_id),
    UNIQUE KEY uq_pagerank_rank_run (run_id, rank_position)
) ENGINE=InnoDB;

-- 9. Ringkasan ekstraktif per processing run
CREATE TABLE IF NOT EXISTS summaries (
    summary_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    run_id BIGINT UNSIGNED NOT NULL,
    article_id BIGINT UNSIGNED NOT NULL,
    summary_text LONGTEXT NOT NULL,
    selected_sentence_ids JSON NOT NULL,
    original_sentence_count INT UNSIGNED NOT NULL DEFAULT 0,
    summary_sentence_count INT UNSIGNED NOT NULL DEFAULT 0,
    compression_ratio DECIMAL(10,6) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_summaries_run
        FOREIGN KEY (run_id) REFERENCES processing_runs(run_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_summaries_article
        FOREIGN KEY (article_id) REFERENCES articles(article_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    UNIQUE KEY uq_summary_per_run (run_id),
    KEY idx_summaries_article (article_id)
) ENGINE=InnoDB;

-- View: hasil PageRank lengkap dengan teks kalimat dan urutannya
CREATE OR REPLACE VIEW vw_pagerank_results AS
SELECT
    pr.run_id,
    ar.article_id,
    ar.title AS article_title,
    pr.rank_position,
    pr.pagerank_score,
    s.sentence_id,
    s.sentence_order,
    s.original_sentence
FROM pagerank_scores pr
JOIN graph_nodes gn ON gn.node_id = pr.node_id
JOIN article_sentences s ON s.sentence_id = pr.sentence_id
JOIN processing_runs r ON r.run_id = pr.run_id
JOIN articles ar ON ar.article_id = r.article_id;

-- View: ringkasan beserta metadata artikel
CREATE OR REPLACE VIEW vw_article_summaries AS
SELECT
    sm.summary_id,
    sm.run_id,
    ar.article_id,
    ar.title,
    ar.url,
    ar.category,
    ar.author,
    ar.published_date,
    sm.summary_text,
    sm.original_sentence_count,
    sm.summary_sentence_count,
    sm.compression_ratio,
    sm.created_at
FROM summaries sm
JOIN articles ar ON ar.article_id = sm.article_id;

-- Verifikasi objek database setelah import
SHOW TABLES;

SELECT
    TABLE_NAME,
    TABLE_TYPE
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = DATABASE()
ORDER BY TABLE_TYPE, TABLE_NAME;
