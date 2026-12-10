# Evidence Desk — Evaluation Results

- **Run timestamp (UTC):** 2026-12-10 14:06:10 UTC
- **Document:** `eval/sample_policy.md` (`doc_id=ea162c7eb69b...`, `14` chunks, `3802` tokens)
- **Eval session ID:** `44444444-4444-4444-8444-444444444444`
- **Pipeline config:** `embed=embed-v5.0-pro` (1024d), `MMR=40->20` (`diversity=0.3`), `rerank=rerank-v5.0-fast` (`top_n=4`), `MIN_SCORE=0.25` (`calibrated=False`), `llm=gemini-3.5-flash-lite` (`thinking_level=LOW`)
- **Inter-query pause:** `12.0s`

## Aggregate Metrics

- **Answerable questions (`n=5`):**
  - `recall@4`: **1.0000** (5/5)
  - `precision@4`: **0.2500** (note: with exactly 1 gold chunk per question and `k=4`, the theoretical maximum `precision@4` is `1/4 = 0.2500`)
  - Grounded answer rate: **1.0000** (5/5)
  - Gold chunk cited rate: **1.0000** (5/5)
- **On-topic unanswerable questions (`n=2`):**
  - Refusal rate: **1.0000** (2/2)

## MIN_SCORE Review

- Configured `MIN_SCORE`: `0.25` (`calibrated=False`)
- Lowest top-1 rerank score among answerable cases: `0.637658`
- Highest top-1 rerank score among unanswerable cases: `0.1274`
- Note: This sample size is very small (`n=7`: 5 answerable + 2 unanswerable), so any threshold review is directional only.

## Per-Case Details

### `q1_crypto_rotation` (Answerable)

- **Question:** How often must customer-managed encryption keys protecting client contracts and settlement packets be rotated, and what cipher is required?
- **Gold chunk:** position `2` — `2. Information Classification Tiers and Cryptographic Controls`
- **Gold hit in top 4:** `True` | **Gold chunk cited:** `True`
- **Result:** `answered=True`, `reason=grounded`, `top_rerank_score=0.816372`
- **Timings (ms):** `{"embed_ms": 439.13, "pinecone_ms": 1605.72, "mmr_ms": 10.59, "rerank_ms": 455.87, "llm_ms": 9428.61, "total_ms": 11997.8}`
- **Token usage:** `{"embed_query_tokens": 22, "rerank_input_tokens": 4378, "llm_prompt_tokens": 1717, "llm_thoughts_tokens": 0, "llm_output_tokens": 64, "llm_total_tokens": 1781}` | **Est. cost (USD):** `$0.00076530`

**Top-4 Reranked Chunks:**
1. `2. Information Classification Tiers and Cryptographic Controls` (pos `2`, mmr `#1`, rerank score `0.816372`)
1. `4. Access Control, Dual Custody, and Authentication Rules` (pos `4`, mmr `#3`, rerank score `0.07124`)
1. `3. Mandatory Retention Schedules and Purge Timers` (pos `3`, mmr `#2`, rerank score `0.054475`)
1. `10. Records Disposal, Certificates of Destruction, and Legal Holds` (pos `10`, mmr `#5`, rerank score `0.049791`)

**Full Answer:**

> Customer-managed encryption keys protecting Tier 3 payloads (such as executed client contracts and settlement dispute packets) must be rotated every 90 calendar days [1]. The required cipher for encryption at rest is AES-256-GCM, and encryption in transit must use TLS 1.3 [1].

**Cited Sources:**
- `[1]` `2. Information Classification Tiers and Cryptographic Controls` (pos `2`, score `0.816372`)

### `q2_municipal_exception` (Answerable)

- **Question:** Under what dollar cap and variance conditions can recurring payments to state or city tax agencies skip manual Senior Compliance Analyst sign-off?
- **Gold chunk:** position `5` — `5. Automated Decisioning, Grounding, and Human Review Thresholds`
- **Gold hit in top 4:** `True` | **Gold chunk cited:** `True`
- **Result:** `answered=True`, `reason=grounded`, `top_rerank_score=0.767034`
- **Timings (ms):** `{"embed_ms": 482.96, "pinecone_ms": 5125.49, "mmr_ms": 16.55, "rerank_ms": 1102.22, "llm_ms": 2762.97, "total_ms": 9490.69}`
- **Token usage:** `{"embed_query_tokens": 24, "rerank_input_tokens": 4420, "llm_prompt_tokens": 1356, "llm_thoughts_tokens": 0, "llm_output_tokens": 77, "llm_total_tokens": 1433}` | **Est. cost (USD):** `$0.00069058`

**Top-4 Reranked Chunks:**
1. `5. Automated Decisioning, Grounding, and Human Review Thresholds` (pos `5`, mmr `#1`, rerank score `0.767034`)
1. `11. Role-Based Training, Certification, and Disciplinary Escalation` (pos `11`, mmr `#5`, rerank score `0.035072`)
1. `12. Policy Exceptions, Waivers, and Annual Governance Review` (pos `12`, mmr `#2`, rerank score `0.007844`)
1. `Operational Evidence & Records Governance Policy (NC-402)` (pos `0`, mmr `#14`, rerank score `0.005917`)

**Full Answer:**

> Recurring batch disbursements to state or municipal tax authorities may clear automatically without Senior Compliance Analyst pre-approval up to **$100,000**, provided they match a whitelisted treasury template, vary by **less than 2.5%** from the prior 12-month rolling average, and are included in the weekly post-settlement reconciliation ledger [1].

**Cited Sources:**
- `[1]` `5. Automated Decisioning, Grounding, and Human Review Thresholds` (pos `5`, score `0.767034`)

### `q3_vendor_deficiency` (Answerable)

- **Question:** How many days does a service provider get to fix a serious security gap before Meridian cuts off traffic, and who can approve fourth-party tools for Tier 4 data?
- **Gold chunk:** position `6` — `6. Third-Party Vendor Onboarding and Subprocessor Audits`
- **Gold hit in top 4:** `True` | **Gold chunk cited:** `True`
- **Result:** `answered=True`, `reason=grounded`, `top_rerank_score=0.796153`
- **Timings (ms):** `{"embed_ms": 1463.63, "pinecone_ms": 9143.72, "mmr_ms": 10.11, "rerank_ms": 2866.68, "llm_ms": 9726.28, "total_ms": 23210.67}`
- **Token usage:** `{"embed_query_tokens": 33, "rerank_input_tokens": 4532, "llm_prompt_tokens": 1632, "llm_thoughts_tokens": 474, "llm_output_tokens": 82, "llm_total_tokens": 2188}` | **Est. cost (USD):** `$0.00197420`

**Top-4 Reranked Chunks:**
1. `6. Third-Party Vendor Onboarding and Subprocessor Audits` (pos `6`, mmr `#1`, rerank score `0.796153`)
1. `2. Information Classification Tiers and Cryptographic Controls` (pos `2`, mmr `#7`, rerank score `0.301505`)
1. `12. Policy Exceptions, Waivers, and Annual Governance Review` (pos `12`, mmr `#6`, rerank score `0.252727`)
1. `7. Security Incident Response and Regulatory Notification` (pos `7`, mmr `#3`, rerank score `0.182821`)

**Full Answer:**

> A service provider receives a formal **30-calendar-day remediation notice** to fix a high-severity control deficiency before failure to deliver verified evidence triggers immediate traffic suspension [1]. 
> 
> Fourth-party subprocessors for Tier 4 workloads are banned outright unless the **Chair of the Board Risk Committee** grants a written 6-month transitional waiver backed by dedicated single-tenant VPC isolation [1].

**Cited Sources:**
- `[1]` `6. Third-Party Vendor Onboarding and Subprocessor Audits` (pos `6`, score `0.796153`)

### `q4_breach_reporting` (Answerable)

- **Question:** After a confirmed major security breach, how quickly must Meridian inform government authorities versus impacted institutional clients?
- **Gold chunk:** position `7` — `7. Security Incident Response and Regulatory Notification`
- **Gold hit in top 4:** `True` | **Gold chunk cited:** `True`
- **Result:** `answered=True`, `reason=grounded`, `top_rerank_score=0.637658`
- **Timings (ms):** `{"embed_ms": 874.23, "pinecone_ms": 4511.74, "mmr_ms": 16.5, "rerank_ms": 849.85, "llm_ms": 5588.73, "total_ms": 11841.42}`
- **Token usage:** `{"embed_query_tokens": 19, "rerank_input_tokens": 4336, "llm_prompt_tokens": 1760, "llm_thoughts_tokens": 313, "llm_output_tokens": 92, "llm_total_tokens": 2165}` | **Est. cost (USD):** `$0.00162950`

**Top-4 Reranked Chunks:**
1. `7. Security Incident Response and Regulatory Notification` (pos `7`, mmr `#1`, rerank score `0.637658`)
1. `6. Third-Party Vendor Onboarding and Subprocessor Audits` (pos `6`, mmr `#3`, rerank score `0.047519`)
1. `2. Information Classification Tiers and Cryptographic Controls` (pos `2`, mmr `#4`, rerank score `0.039558`)
1. `3. Mandatory Retention Schedules and Purge Timers` (pos `3`, mmr `#7`, rerank score `0.034888`)

**Full Answer:**

> Based on the operational policy, Meridian's notification timelines are as follows:
> 
> * **Government Authorities (External Regulators):** Where statutory or contractual breach thresholds are triggered, the General Counsel must file a preliminary regulatory notice within **72 hours** of confirmed breach determination [1].
> * **Impacted Institutional Clients:** Impacted institutional clients must receive written notice detailing affected record categories and remediation steps within **5 business days** of scope confirmation [1].

**Cited Sources:**
- `[1]` `7. Security Incident Response and Regulatory Notification` (pos `7`, score `0.637658`)

### `q5_exam_lockout` (Answerable)

- **Question:** What happens to an employee's system access after failing the annual compliance test multiple times, and whose sign-off is required to restore it?
- **Gold chunk:** position `11` — `11. Role-Based Training, Certification, and Disciplinary Escalation`
- **Gold hit in top 4:** `True` | **Gold chunk cited:** `True`
- **Result:** `answered=True`, `reason=grounded`, `top_rerank_score=0.807631`
- **Timings (ms):** `{"embed_ms": 1361.74, "pinecone_ms": 6360.03, "mmr_ms": 16.34, "rerank_ms": 3517.97, "llm_ms": 8432.12, "total_ms": 19688.65}`
- **Token usage:** `{"embed_query_tokens": 26, "rerank_input_tokens": 4434, "llm_prompt_tokens": 1569, "llm_thoughts_tokens": 0, "llm_output_tokens": 72, "llm_total_tokens": 1641}` | **Est. cost (USD):** `$0.00074250`

**Top-4 Reranked Chunks:**
1. `11. Role-Based Training, Certification, and Disciplinary Escalation` (pos `11`, mmr `#1`, rerank score `0.807631`)
1. `12. Policy Exceptions, Waivers, and Annual Governance Review` (pos `12`, mmr `#2`, rerank score `0.04512`)
1. `4. Access Control, Dual Custody, and Authentication Rules` (pos `4`, mmr `#3`, rerank score `0.036285`)
1. `7. Security Incident Response and Regulatory Notification` (pos `7`, mmr `#8`, rerank score `0.024995`)

**Full Answer:**

> If an employee fails the recertification exam 3 consecutive times, or fails to complete training by day 7 of the grace period, the Identity Governance service automatically suspends their production access [1]. Reinstatement requires the completion of a live remedial workshop and joint written sign-off from the employee's Department Manager and the Compliance Director [1].

**Cited Sources:**
- `[1]` `11. Role-Based Training, Certification, and Disciplinary Escalation` (pos `11`, score `0.807631`)

### `u1_insurance_coverage` (Unanswerable)

- **Question:** What minimum cyber liability insurance coverage limit in dollars must Meridian carry under Policy NC-402?
- **Expected:** Honest refusal (`answered=false`)
- **Result:** `answered=False`, `reason=below_min_score`, `top_rerank_score=0.1274`
- **Timings (ms):** `{"embed_ms": 1840.82, "pinecone_ms": 11414.76, "mmr_ms": 14.73, "rerank_ms": 921.1, "llm_ms": 0.0, "total_ms": 14191.56}`
- **Token usage:** `{"embed_query_tokens": 18, "rerank_input_tokens": 4350, "llm_prompt_tokens": 0, "llm_thoughts_tokens": 0, "llm_output_tokens": 0, "llm_total_tokens": 0}` | **Est. cost (USD):** `$0.00008916`

**Top-4 Reranked Chunks:**
1. `12. Policy Exceptions, Waivers, and Annual Governance Review` (pos `12`, mmr `#4`, rerank score `0.1274`)
1. `Operational Evidence & Records Governance Policy (NC-402)` (pos `0`, mmr `#1`, rerank score `0.119755`)
1. `1. Purpose, Scope, and Governance Authority` (pos `1`, mmr `#5`, rerank score `0.024329`)
1. `6. Third-Party Vendor Onboarding and Subprocessor Audits` (pos `6`, mmr `#6`, rerank score `0.015168`)

**Full Answer:**

> I cannot answer this question based on the provided documents because there is insufficient supporting evidence.

### `u2_whistleblower_hotline` (Unanswerable)

- **Question:** Which external ethics hotline vendor or toll-free phone number should staff use to submit anonymous whistleblower complaints?
- **Expected:** Honest refusal (`answered=false`)
- **Result:** `answered=False`, `reason=below_min_score`, `top_rerank_score=0.0384`
- **Timings (ms):** `{"embed_ms": 565.5, "pinecone_ms": 11137.24, "mmr_ms": 14.45, "rerank_ms": 893.3, "llm_ms": 0.0, "total_ms": 12610.85}`
- **Token usage:** `{"embed_query_tokens": 19, "rerank_input_tokens": 4364, "llm_prompt_tokens": 0, "llm_thoughts_tokens": 0, "llm_output_tokens": 0, "llm_total_tokens": 0}` | **Est. cost (USD):** `$0.00008956`

**Top-4 Reranked Chunks:**
1. `2. Information Classification Tiers and Cryptographic Controls` (pos `2`, mmr `#5`, rerank score `0.0384`)
1. `7. Security Incident Response and Regulatory Notification` (pos `7`, mmr `#1`, rerank score `0.005078`)
1. `Operational Evidence & Records Governance Policy (NC-402)` (pos `0`, mmr `#14`, rerank score `0.003546`)
1. `11. Role-Based Training, Certification, and Disciplinary Escalation` (pos `11`, mmr `#6`, rerank score `0.003364`)

**Full Answer:**

> I cannot answer this question based on the provided documents because there is insufficient supporting evidence.

