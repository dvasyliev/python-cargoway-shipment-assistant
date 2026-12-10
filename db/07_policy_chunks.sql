-- The client's policy documents, cut into pieces with a vector for searching by meaning.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS policy_chunks (
    id          SERIAL PRIMARY KEY,
    source      TEXT NOT NULL,          -- the file the text came from
    chunk_index INTEGER NOT NULL,
    content     TEXT NOT NULL,
    embedding   vector(1536) NOT NULL,
    UNIQUE (source, chunk_index)
);

-- Finds the nearest pieces by cosine distance without reading every row.
CREATE INDEX IF NOT EXISTS policy_chunks_embedding_idx
    ON policy_chunks USING hnsw (embedding vector_cosine_ops);
