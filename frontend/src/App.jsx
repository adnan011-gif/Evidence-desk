import { useEffect, useRef, useState } from "react";

const SESSION_STORAGE_KEY = "evidence_desk_session_id";
const SAMPLE_TITLE = "Operational Evidence & Records Governance Policy (NC-402)";
const SAMPLE_SOURCE = "sample_policy.md";
const MAX_INPUT_CHARS = 200000;

const SAMPLE_QUESTIONS = [
  {
    text: "What approval and time limits apply to bulk exports of Tier 3 records or any export of Tier 4 records?",
    refusalExpected: false,
  },
  {
    text: "Where must EEA and UK clearing participant records be stored, and what exception allows telemetry to be sent to us-east-1?",
    refusalExpected: false,
  },
  {
    text: "What hourly stipend or daily compensation rate does Meridian pay external arbitrators during Section 13 disputes?",
    refusalExpected: true,
  },
];

function generateUuidV4() {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (ch) => {
    const r = (Math.random() * 16) | 0;
    const v = ch === "x" ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

function getOrCreateSessionId() {
  try {
    const existing = window.localStorage.getItem(SESSION_STORAGE_KEY);
    if (
      existing &&
      /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(existing)
    ) {
      return existing;
    }
    const created = generateUuidV4();
    window.localStorage.setItem(SESSION_STORAGE_KEY, created);
    return created;
  } catch {
    return generateUuidV4();
  }
}

function classifyApiError(status, detail) {
  if (status === 429) {
    return {
      kind: "rate_limit",
      title: "Rate limit reached",
      message: detail || "A model or vector provider rate limit was hit. Please wait and retry.",
    };
  }
  if (status >= 500) {
    return {
      kind: "server_error",
      title: "Server error",
      message: detail || `Backend error (HTTP ${status}). Please try again.`,
    };
  }
  return {
    kind: "validation",
    title: "Invalid request",
    message: detail || `Request could not be processed (HTTP ${status}).`,
  };
}

function formatUsd(value) {
  if (typeof value !== "number" || Number.isNaN(value)) {
    return "N/A";
  }
  if (value === 0) {
    return "$0.00";
  }
  if (value < 0.0001) {
    return `$${value.toFixed(6)}`;
  }
  return `$${value.toFixed(5)}`;
}

function renderCitedAnswer(answerText, validCitationNumbers, onSelectCitation) {
  const validSet = new Set(validCitationNumbers);
  const segments = answerText.split(/(\[\d+\])/g);
  return segments.map((segment, index) => {
    const match = /^\[(\d+)\]$/.exec(segment);
    if (match && validSet.has(Number(match[1]))) {
      const num = Number(match[1]);
      return (
        <button
          key={`cit-${index}-${num}`}
          type="button"
          className="citation-chip"
          onClick={() => onSelectCitation(num)}
          aria-label={`Jump to source ${num}`}
        >
          [{num}]
        </button>
      );
    }
    return <span key={`txt-${index}`}>{segment}</span>;
  });
}

export default function App() {
  const [sessionId] = useState(() => getOrCreateSessionId());

  // Document panel state
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [source, setSource] = useState("pasted");
  const [isSampleLoaded, setIsSampleLoaded] = useState(false);
  const [isLoadingSample, setIsLoadingSample] = useState(false);
  const [isIngesting, setIsIngesting] = useState(false);
  const [ingestStatus, setIngestStatus] = useState(null);
  const [ingestError, setIngestError] = useState(null);
  const [indexedDocs, setIndexedDocs] = useState([]);

  // Question & answer state
  const [question, setQuestion] = useState("");
  const [isQuerying, setIsQuerying] = useState(false);
  const [queryResult, setQueryResult] = useState(null);
  const [queryError, setQueryError] = useState(null);
  const [highlightedCitation, setHighlightedCitation] = useState(null);

  const fileInputRef = useRef(null);
  const highlightTimerRef = useRef(null);

  const isBusy = isLoadingSample || isIngesting || isQuerying;
  const hasIndexedDocs = indexedDocs.length > 0;
  const showSampleExamples =
    isSampleLoaded || indexedDocs.some((doc) => doc.source === SAMPLE_SOURCE);

  useEffect(() => {
    return () => {
      if (highlightTimerRef.current) {
        clearTimeout(highlightTimerRef.current);
      }
    };
  }, []);

  async function handleLoadSample() {
    setIngestError(null);
    setIsLoadingSample(true);
    try {
      const res = await fetch("/sample_policy.md");
      if (!res.ok) {
        throw new Error(`Unable to load sample policy (HTTP ${res.status}).`);
      }
      const content = await res.text();
      setTitle(SAMPLE_TITLE);
      setText(content);
      setSource(SAMPLE_SOURCE);
      setIsSampleLoaded(true);
    } catch (err) {
      setIngestError({
        kind: "server_error",
        title: "Sample load failed",
        message: err.message || "Could not load sample policy.",
      });
    } finally {
      setIsLoadingSample(false);
    }
  }

  async function handleFilePick(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) {
      return;
    }
    setIngestError(null);
    try {
      const content = await file.text();
      const baseTitle = file.name.replace(/\.(txt|md)$/i, "");
      setTitle(baseTitle || file.name);
      setText(content);
      setSource(file.name);
      setIsSampleLoaded(false);
    } catch {
      setIngestError({
        kind: "validation",
        title: "File read error",
        message: "Could not read the selected file.",
      });
    }
  }

  async function handleIngest(event) {
    event.preventDefault();
    setIngestError(null);

    if (!text.trim()) {
      setIngestError({
        kind: "validation",
        title: "Empty document",
        message: "Paste text or load a .txt / .md file before indexing.",
      });
      return;
    }

    if (text.length > MAX_INPUT_CHARS) {
      setIngestError({
        kind: "validation",
        title: "Document too large",
        message: `Document exceeds the ${MAX_INPUT_CHARS.toLocaleString()} character limit.`,
      });
      return;
    }

    setIsIngesting(true);
    try {
      const res = await fetch("/api/ingest", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text,
          source,
          title,
          session_id: sessionId,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setIngestError(classifyApiError(res.status, data.detail));
        return;
      }

      setIngestStatus(data);
      setIndexedDocs((prev) => {
        const filtered = prev.filter((item) => item.doc_id !== data.doc_id);
        return [data, ...filtered];
      });
    } catch {
      setIngestError({
        kind: "server_error",
        title: "Network error",
        message: "Unable to reach /api/ingest. Check that the backend is running.",
      });
    } finally {
      setIsIngesting(false);
    }
  }

  async function runQuery(questionText) {
    setQueryError(null);
    setHighlightedCitation(null);

    if (!hasIndexedDocs) {
      setQueryError({
        kind: "validation",
        title: "No document indexed",
        message: "Index at least one document in this session before asking a question.",
      });
      return;
    }

    const trimmed = questionText.trim();
    if (!trimmed) {
      setQueryError({
        kind: "validation",
        title: "Empty question",
        message: "Enter a question to search your indexed documents.",
      });
      return;
    }

    setIsQuerying(true);
    try {
      const res = await fetch("/api/query", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: trimmed,
          session_id: sessionId,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setQueryError(classifyApiError(res.status, data.detail));
        return;
      }
      setQueryResult(data);
    } catch {
      setQueryError({
        kind: "server_error",
        title: "Network error",
        message: "Unable to reach /api/query. Check that the backend is running.",
      });
    } finally {
      setIsQuerying(false);
    }
  }

  function handleQuerySubmit(event) {
    event.preventDefault();
    runQuery(question);
  }

  function handleExampleClick(exampleText) {
    setQuestion(exampleText);
    if (hasIndexedDocs && !isBusy) {
      runQuery(exampleText);
    }
  }

  function handleJumpToCitation(citationNumber) {
    setHighlightedCitation(citationNumber);
    const el = document.getElementById(`source-card-${citationNumber}`);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
    if (highlightTimerRef.current) {
      clearTimeout(highlightTimerRef.current);
    }
    highlightTimerRef.current = setTimeout(() => {
      setHighlightedCitation(null);
    }, 2600);
  }

  const totalTokensUsed = queryResult?.token_usage
    ? (queryResult.token_usage.embed_query_tokens || 0) +
      (queryResult.token_usage.rerank_input_tokens || 0) +
      (queryResult.token_usage.llm_total_tokens || 0)
    : 0;

  return (
    <main className="page">
      <header className="header">
        <div>
          <h1>Evidence Desk</h1>
          <p className="subtitle">
            Traceable document question answering with verified inline citations.
          </p>
        </div>
        <span className="session-pill" title="Browser-isolated session identifier">
          Session: {sessionId.slice(0, 8)}
        </span>
      </header>

      <div className="workspace">
        <section className="panel" aria-label="Document ingestion">
          <div className="panel-header">
            <h2>1. Document</h2>
            <span className="source-tag" title={source}>
              Source: {source}
            </span>
          </div>

          <form onSubmit={handleIngest}>
            <div className="field">
              <label htmlFor="doc-title">Title</label>
              <input
                id="doc-title"
                type="text"
                className="input"
                placeholder="Optional document title"
                value={title}
                disabled={isBusy}
                onChange={(e) => setTitle(e.target.value)}
              />
            </div>

            <div className="field">
              <label htmlFor="doc-text">Document text (.txt or .md)</label>
              <textarea
                id="doc-text"
                className="textarea"
                placeholder="Paste text or markdown here, upload a .txt/.md file, or load the sample policy..."
                value={text}
                disabled={isBusy}
                onChange={(e) => {
                  const nextText = e.target.value;
                  setText(nextText);
                  if (isSampleLoaded) {
                    setIsSampleLoaded(false);
                    setSource("pasted");
                  }
                }}
              />
              <div className="field-meta">
                <span>
                  {text.length.toLocaleString()} / {MAX_INPUT_CHARS.toLocaleString()} chars
                </span>
                <span>{indexedDocs.length} doc(s) indexed in session</span>
              </div>
            </div>

            <div className="actions-row">
              <input
                ref={fileInputRef}
                id="doc-file"
                type="file"
                accept=".txt,.md,text/plain,text/markdown"
                className="file-input"
                disabled={isBusy}
                onChange={handleFilePick}
              />
              <button
                type="button"
                className="btn"
                disabled={isBusy}
                onClick={() => fileInputRef.current?.click()}
              >
                Choose .txt / .md
              </button>

              <button
                type="button"
                className="btn"
                disabled={isBusy}
                onClick={handleLoadSample}
              >
                {isLoadingSample ? "Loading sample..." : "Load sample document"}
              </button>

              <button
                type="submit"
                className="btn btn-primary"
                disabled={isBusy || !text.trim()}
              >
                {isIngesting ? "Indexing..." : "Index document"}
              </button>
            </div>
          </form>

          {ingestError && (
            <div className="banner banner-err" role="alert">
              <span className="banner-title">{ingestError.title}</span>
              {ingestError.message}
            </div>
          )}

          {ingestStatus && !ingestError && (
            <div className="banner banner-ok" role="status">
              <span className="banner-title">Indexed: {ingestStatus.title}</span>
              {ingestStatus.chunk_count} chunk(s) · {ingestStatus.token_count.toLocaleString()} tokens ·{" "}
              {Math.round(ingestStatus.timings?.total_ms || 0)} ms
            </div>
          )}
        </section>

        <div>
          <section className="panel" aria-label="Question input">
            <div className="panel-header">
              <h2>2. Question</h2>
            </div>

            {!hasIndexedDocs && (
              <div className="banner banner-warn">
                <span className="banner-title">No document indexed yet</span>
                Index a document on the left (or load the sample policy) before asking a question.
              </div>
            )}

            <form className="query-form" onSubmit={handleQuerySubmit}>
              <textarea
                id="question-input"
                rows={3}
                className="input question-textarea"
                aria-label="Ask a question about your indexed document"
                placeholder={
                  hasIndexedDocs
                    ? "Ask a specific question grounded in the document... (Enter to submit, Shift+Enter for new line)"
                    : "Index a document first..."
                }
                value={question}
                disabled={isBusy}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    if (!isBusy && hasIndexedDocs && question.trim()) {
                      runQuery(question);
                    }
                  }
                }}
              />
              <button
                type="submit"
                className="btn btn-primary"
                disabled={isBusy || !hasIndexedDocs || !question.trim()}
              >
                {isQuerying ? "Searching..." : "Ask question"}
              </button>
            </form>

            {showSampleExamples && (
              <div className="examples">
                <div className="examples-label">Sample policy questions:</div>
                <div className="examples-list">
                  {SAMPLE_QUESTIONS.map((item) => (
                    <button
                      key={item.text}
                      type="button"
                      className="example-btn"
                      disabled={isBusy}
                      onClick={() => handleExampleClick(item.text)}
                    >
                      {item.text}
                      {item.refusalExpected && (
                        <span className="example-tag">(should refuse)</span>
                      )}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </section>

          <section className="panel" aria-label="Answer and evidence">
            <div className="panel-header">
              <h2>3. Answer &amp; Evidence</h2>
            </div>

            {isQuerying && (
              <div className="banner" role="status">
                Retrieving candidates, reranking, and checking grounded evidence...
              </div>
            )}

            {queryError && (
              <div className="banner banner-err" role="alert">
                <span className="banner-title">{queryError.title}</span>
                {queryError.message}
              </div>
            )}

            {!isQuerying && !queryError && !queryResult && (
              <p className="empty-state">
                No answer yet. Index a document and submit a question to inspect retrieved snippets and citations.
              </p>
            )}

            {!isQuerying && queryResult && (
              <>
                {queryResult.answered ? (
                  <div className="answer-body">
                    {renderCitedAnswer(
                      queryResult.answer,
                      (queryResult.cited_sources || []).map((s) => s.citation_number),
                      handleJumpToCitation
                    )}
                  </div>
                ) : (
                  <div className="banner banner-warn" role="status">
                    <span className="banner-title">No answer found in your document</span>
                    {queryResult.answer}
                  </div>
                )}

                <div className="metrics-box">
                  <div className="metrics-summary-line">
                    <span>
                      Total time: <strong>{Math.round(queryResult.timings?.total_ms || 0)} ms</strong>
                    </span>
                    <span>
                      Tokens: <strong>{totalTokensUsed.toLocaleString()}</strong>
                    </span>
                    <span>
                      Est. cost (estimate):{" "}
                      <strong>{formatUsd(queryResult.estimated_cost?.total_usd)}</strong>
                    </span>
                  </div>

                  <details className="details-block">
                    <summary>Stage timings &amp; cost estimate breakdown</summary>
                    <div className="details-grid">
                      <div className="detail-kv">
                        <span>Embed query</span>
                        {queryResult.timings?.embed_ms ?? 0} ms
                      </div>
                      <div className="detail-kv">
                        <span>Pinecone fetch</span>
                        {queryResult.timings?.pinecone_ms ?? 0} ms
                      </div>
                      <div className="detail-kv">
                        <span>MMR select</span>
                        {queryResult.timings?.mmr_ms ?? 0} ms
                      </div>
                      <div className="detail-kv">
                        <span>Cohere rerank</span>
                        {queryResult.timings?.rerank_ms ?? 0} ms
                      </div>
                      <div className="detail-kv">
                        <span>Gemini LLM</span>
                        {queryResult.timings?.llm_ms ?? 0} ms
                      </div>
                      <div className="detail-kv">
                        <span>Tokens (E / R / LLM)</span>
                        {queryResult.token_usage?.embed_query_tokens ?? 0} /{" "}
                        {queryResult.token_usage?.rerank_input_tokens ?? 0} /{" "}
                        {queryResult.token_usage?.llm_total_tokens ?? 0}
                      </div>
                      <div className="detail-kv">
                        <span>LLM thoughts / out</span>
                        {queryResult.token_usage?.llm_thoughts_tokens ?? 0} /{" "}
                        {queryResult.token_usage?.llm_output_tokens ?? 0}
                      </div>
                      <div className="detail-kv">
                        <span>
                          Est. breakdown ({queryResult.estimated_cost?.pricing_verified_date || "estimate"})
                        </span>
                        {formatUsd(queryResult.estimated_cost?.embed_usd)} +{" "}
                        {formatUsd(queryResult.estimated_cost?.rerank_usd)} +{" "}
                        {formatUsd(queryResult.estimated_cost?.llm_usd)}
                      </div>
                    </div>
                  </details>
                </div>

                {queryResult.cited_sources?.length > 0 && (
                  <>
                    <h3 className="sources-heading">
                      Cited Sources ({queryResult.cited_sources.length})
                    </h3>
                    <div className="source-list">
                      {queryResult.cited_sources.map((src) => {
                        const isHighlighted = highlightedCitation === src.citation_number;
                        return (
                          <article
                            key={src.id}
                            id={`source-card-${src.citation_number}`}
                            className={`source-card${
                              isHighlighted ? " source-card--highlighted" : ""
                            }`}
                          >
                            <div className="source-meta">
                              <span className="source-num">[{src.citation_number}]</span>
                              <span>
                                <strong>{src.title}</strong>
                              </span>
                              <span>Section: {src.section}</span>
                              <span>Pos: {src.position}</span>
                              <span>Rerank score: {Number(src.rerank_score).toFixed(4)}</span>
                            </div>
                            <p className="source-text">{src.text}</p>
                          </article>
                        );
                      })}
                    </div>
                  </>
                )}

                <details className="details-block">
                  <summary>
                    How this answer was found (fetched {queryResult.candidate_order?.pinecone_fetched ?? 0} → MMR{" "}
                    {queryResult.candidate_order?.before_rerank?.length ?? 0} → reranked{" "}
                    {queryResult.candidate_order?.after_rerank?.length ?? 0})
                  </summary>
                  <div className="trace-columns">
                    <div className="trace-col">
                      <h3>Before rerank (MMR order)</h3>
                      {queryResult.candidate_order?.before_rerank?.length ? (
                        <ol className="trace-list">
                          {queryResult.candidate_order.before_rerank.map((item) => (
                            <li key={`before-${item.id}`}>
                              <strong>{item.section}</strong> (pos {item.position}, vec{" "}
                              {Number(item.vector_score).toFixed(4)})
                              <span className="trace-preview">{item.preview}</span>
                            </li>
                          ))}
                        </ol>
                      ) : (
                        <p className="empty-state">No candidates retrieved.</p>
                      )}
                    </div>

                    <div className="trace-col">
                      <h3>After rerank (Top 4)</h3>
                      {queryResult.candidate_order?.after_rerank?.length ? (
                        <ol className="trace-list">
                          {queryResult.candidate_order.after_rerank.map((item) => (
                            <li key={`after-${item.id}`}>
                              <strong>{item.section}</strong> (score{" "}
                              {Number(item.rerank_score).toFixed(4)}, MMR #{item.mmr_rank}, pos{" "}
                              {item.position})
                            </li>
                          ))}
                        </ol>
                      ) : (
                        <p className="empty-state">No reranked candidates.</p>
                      )}
                    </div>
                  </div>
                </details>
              </>
            )}
          </section>
        </div>
      </div>
    </main>
  );
}
