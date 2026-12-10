"""Run the live RAG pipeline against eval/gold.json and write eval/results.md."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

from backend.config import CONFIG  # noqa: E402
from backend.ingest import ingest_document  # noqa: E402
from backend.query import query_documents  # noqa: E402


EVAL_SESSION_ID = "44444444-4444-4444-8444-444444444444"


def run_evaluation(pause_seconds: float, output_path: Path) -> None:
    gold_data = json.loads((ROOT / "eval" / "gold.json").read_text(encoding="utf-8"))
    doc_path = ROOT / gold_data["document_path"]
    doc_text = doc_path.read_text(encoding="utf-8")
    doc_title = gold_data["document_title"]

    ingest_res = ingest_document(
        text=doc_text,
        source=doc_path.name,
        title=doc_title,
        session_id=EVAL_SESSION_ID,
    )

    cases = gold_data["cases"]
    results = []
    for idx, case in enumerate(cases):
        if idx > 0 and pause_seconds > 0:
            time.sleep(pause_seconds)

        res = query_documents(question=case["question"], session_id=EVAL_SESSION_ID)
        top4 = res["candidate_order"]["after_rerank"]
        top4_positions = [c["position"] for c in top4]
        top_score = res["gate"]["top_rerank_score"]
        cited = res["cited_sources"]
        cited_positions = [s["position"] for s in cited]

        gold_pos = case["expected_position"]
        gold_hit_top4 = bool(gold_pos is not None and gold_pos in top4_positions)
        gold_cited = bool(gold_pos is not None and gold_pos in cited_positions)

        results.append(
            {
                "case": case,
                "response": res,
                "top4_positions": top4_positions,
                "top_score": top_score,
                "gold_hit_top4": gold_hit_top4,
                "gold_cited": gold_cited,
            }
        )

    answerable = [r for r in results if r["case"]["answerable"]]
    unanswerable = [r for r in results if not r["case"]["answerable"]]

    recall_at_4 = (
        sum(1 for r in answerable if r["gold_hit_top4"]) / len(answerable)
        if answerable
        else 0.0
    )
    # With 1 gold chunk per question and k=4, precision@4 = hit / 4 (theoretical ceiling 0.25).
    precision_at_4 = (
        sum((1.0 if r["gold_hit_top4"] else 0.0) / CONFIG.rerank_top_n for r in answerable)
        / len(answerable)
        if answerable
        else 0.0
    )
    answered_rate = (
        sum(1 for r in answerable if r["response"]["answered"]) / len(answerable)
        if answerable
        else 0.0
    )
    gold_cited_rate = (
        sum(1 for r in answerable if r["gold_cited"]) / len(answerable)
        if answerable
        else 0.0
    )
    refusal_rate = (
        sum(1 for r in unanswerable if not r["response"]["answered"]) / len(unanswerable)
        if unanswerable
        else 0.0
    )

    ans_top_scores = [r["top_score"] for r in answerable if r["top_score"] is not None]
    unans_top_scores = [r["top_score"] for r in unanswerable if r["top_score"] is not None]
    min_ans_score = min(ans_top_scores) if ans_top_scores else None
    max_unans_score = max(unans_top_scores) if unans_top_scores else None

    lines = [
        "# Evidence Desk — Evaluation Results",
        "",
        f"- **Run timestamp (UTC):** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
        f"- **Document:** `{gold_data['document_path']}` (`doc_id={ingest_res.doc_id[:12]}...`, `{ingest_res.chunk_count}` chunks, `{ingest_res.token_count}` tokens)",
        f"- **Eval session ID:** `{EVAL_SESSION_ID}`",
        f"- **Pipeline config:** `embed={CONFIG.embedding_model}` ({CONFIG.embedding_dimensions}d), `MMR={CONFIG.mmr_candidates_limit}->{CONFIG.mmr_top_k}` (`diversity={CONFIG.mmr_diversity}`), `rerank={CONFIG.rerank_model}` (`top_n={CONFIG.rerank_top_n}`), `MIN_SCORE={CONFIG.min_score}` (`calibrated={CONFIG.min_score_calibrated}`), `llm={CONFIG.llm_model}` (`thinking_level={CONFIG.llm_thinking_level}`)",
        f"- **Inter-query pause:** `{pause_seconds}s`",
        "",
        "## Aggregate Metrics",
        "",
        f"- **Answerable questions (`n={len(answerable)}`):**",
        f"  - `recall@4`: **{recall_at_4:.4f}** ({sum(1 for r in answerable if r['gold_hit_top4'])}/{len(answerable)})",
        f"  - `precision@4`: **{precision_at_4:.4f}** (note: with exactly 1 gold chunk per question and `k=4`, the theoretical maximum `precision@4` is `1/4 = 0.2500`)",
        f"  - Grounded answer rate: **{answered_rate:.4f}** ({sum(1 for r in answerable if r['response']['answered'])}/{len(answerable)})",
        f"  - Gold chunk cited rate: **{gold_cited_rate:.4f}** ({sum(1 for r in answerable if r['gold_cited'])}/{len(answerable)})",
        f"- **On-topic unanswerable questions (`n={len(unanswerable)}`):**",
        f"  - Refusal rate: **{refusal_rate:.4f}** ({sum(1 for r in unanswerable if not r['response']['answered'])}/{len(unanswerable)})",
        "",
        "## MIN_SCORE Review",
        "",
        f"- Configured `MIN_SCORE`: `{CONFIG.min_score}` (`calibrated={CONFIG.min_score_calibrated}`)",
        f"- Lowest top-1 rerank score among answerable cases: `{min_ans_score}`",
        f"- Highest top-1 rerank score among unanswerable cases: `{max_unans_score}`",
        "- Note: This sample size is very small (`n=7`: 5 answerable + 2 unanswerable), so any threshold review is directional only.",
        "",
        "## Per-Case Details",
        "",
    ]

    for item in results:
        case = item["case"]
        res = item["response"]
        lines.append(f"### `{case['id']}` ({'Answerable' if case['answerable'] else 'Unanswerable'})")
        lines.append("")
        lines.append(f"- **Question:** {case['question']}")
        if case["answerable"]:
            lines.append(f"- **Gold chunk:** position `{case['expected_position']}` — `{case['expected_section']}`")
            lines.append(f"- **Gold hit in top 4:** `{item['gold_hit_top4']}` | **Gold chunk cited:** `{item['gold_cited']}`")
        else:
            lines.append(f"- **Expected:** Honest refusal (`answered=false`)")
        lines.append(f"- **Result:** `answered={res['answered']}`, `reason={res['reason']}`, `top_rerank_score={item['top_score']}`")
        lines.append(f"- **Timings (ms):** `{json.dumps(res['timings'])}`")
        lines.append(f"- **Token usage:** `{json.dumps(res['token_usage'])}` | **Est. cost (USD):** `${res['estimated_cost']['total_usd']:.8f}`")
        lines.append("")
        lines.append("**Top-4 Reranked Chunks:**")
        for cand in res["candidate_order"]["after_rerank"]:
            lines.append(
                f"1. `{cand['section']}` (pos `{cand['position']}`, mmr `#{cand['mmr_rank']}`, rerank score `{cand['rerank_score']}`)"
            )
        lines.append("")
        lines.append("**Full Answer:**")
        lines.append("")
        lines.append(f"> {res['answer'].replace(chr(10), chr(10) + '> ')}")
        lines.append("")
        if res["cited_sources"]:
            lines.append("**Cited Sources:**")
            for src in res["cited_sources"]:
                lines.append(
                    f"- `[{src['citation_number']}]` `{src['section']}` (pos `{src['position']}`, score `{src['rerank_score']}`)"
                )
            lines.append("")

    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {output_path} | recall@4={recall_at_4:.4f} precision@4={precision_at_4:.4f} refusal={refusal_rate:.4f}")
    print(f"min_answerable_top_score={min_ans_score} max_unanswerable_top_score={max_unans_score}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Evidence Desk gold evaluation.")
    parser.add_argument("--pause", type=float, default=12.0, help="Seconds to pause between queries.")
    parser.add_argument("--out", type=Path, default=ROOT / "eval" / "results.md", help="Output markdown path.")
    args = parser.parse_args()
    run_evaluation(pause_seconds=args.pause, output_path=args.out)
