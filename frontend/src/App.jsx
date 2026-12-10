import { useEffect, useState } from "react";

export default function App() {
  const [health, setHealth] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    fetch("/api/health")
      .then(async (res) => {
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        return res.json();
      })
      .then((data) => {
        if (active) {
          setHealth(data);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err.message || "Unable to reach /api/health");
        }
      });

    return () => {
      active = false;
    };
  }, []);

  return (
    <main className="page">
      <header className="header">
        <h1>Evidence Desk</h1>
        <p className="subtitle">
          Traceable document question answering with verified inline citations.
        </p>
      </header>

      <section className="card">
        <div className="status-row">
          <strong>Backend Connection</strong>
          {error ? (
            <span className="badge badge-err">Unavailable</span>
          ) : health ? (
            <span className="badge badge-ok">Connected</span>
          ) : (
            <span className="badge">Checking...</span>
          )}
        </div>

        {error && (
          <p className="error-text">
            Could not reach <code>/api/health</code>: {error}
          </p>
        )}

        {health?.config && (
          <div className="meta-grid">
            <div className="meta-item">
              <span className="meta-label">Pinecone Index</span>
              <code>
                {health.config.index} ({health.config.namespace})
              </code>
            </div>
            <div className="meta-item">
              <span className="meta-label">Embedding</span>
              <code>
                {health.config.embedding_model} ({health.config.embedding_dimensions}d)
              </code>
            </div>
            <div className="meta-item">
              <span className="meta-label">Reranker</span>
              <code>
                {health.config.rerank_model} (top {health.config.rerank_top_n})
              </code>
            </div>
            <div className="meta-item">
              <span className="meta-label">LLM</span>
              <code>{health.config.llm_model}</code>
            </div>
          </div>
        )}
      </section>
    </main>
  );
}
