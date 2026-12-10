# Operational Evidence & Records Governance Policy (NC-402)

Effective Date: March 1, 2026
Document Version: 4.2
Owner: Office of Regulatory Governance, Meridian Clearing Services

## 1. Purpose, Scope, and Governance Authority

This policy establishes mandatory rules for capturing, verifying, storing, reviewing, and disposing of operational evidence across Meridian Clearing Services ("Meridian"). It applies to all full-time employees, fixed-term contractors, automated ingestion pipelines, and external audit support personnel operating within Meridian's clearing, settlement, and document intelligence environments. Legacy archival tapes created prior to January 1, 2019 remain governed by Legacy Archival Directive LD-104 until their scheduled decommissioning date of December 31, 2027, except where a live dispute or regulatory inquiry brings a legacy tape into active evidentiary review.

Overall interpretive authority rests with the Chief Compliance Officer (CCO), who chairs the monthly Evidence Governance Committee. Operational enforcement of technical controls is delegated to the Vice President of Infrastructure Security, while legal hold determinations and privilege assertions remain exclusively under the General Counsel. No department head may issue local procedures that relax any retention floor, encryption minimum, or approval threshold defined in this policy without a countersigned formal waiver under Section 12.

## 2. Information Classification Tiers and Cryptographic Controls

Every ingested record and derived evidence snippet must be assigned one of four classification tiers at the moment of capture, and unclassified payloads must be quarantined before indexing:

- **Tier 1 (Public Reference):** Published fee schedules, approved public disclosures, and external educational guides. Integrity checksums (SHA-256) are required, though encryption at rest relies on standard cloud volume encryption.
- **Tier 2 (Internal Operations):** Standard operating runbooks, non-client engineering post-mortems, and internal staffing rosters. Access is restricted to authenticated Meridian personnel via role-based groups.
- **Tier 3 (Regulated Client Evidence):** Executed client contracts, settlement dispute packets, know-your-business filings, and automated extraction outputs containing client identifiers. All Tier 3 payloads must be encrypted in transit using TLS 1.3 and encrypted at rest with AES-256-GCM under customer-managed keys rotated every 90 calendar days.
- **Tier 4 (Restricted Cryptographic & Audit Material):** Hardware security module (HSM) key material, unredacted whistleblower submissions, fraud investigation dossiers, and regulator examination correspondence. Tier 4 records may never be replicated to staging or developer sandboxes under any circumstance, and vector embeddings derived from Tier 4 text must remain isolated inside dedicated production key namespaces.

Exception for Diagnostic Sandboxes: Engineering teams debugging parser failures may use synthetic replicas generated from structural templates, provided zero real client names, account numbers, or tax identifiers appear in the fixture. Synthetic fixtures exceeding 50 megabytes must still be purged from local workstations within 24 hours.

## 3. Mandatory Retention Schedules and Purge Timers

Meridian enforces minimum retention floors alongside strict maximum retention ceilings so stale records do not accumulate unnecessary exposure. Unless suspended by an active legal hold, automated lifecycle jobs evaluate retention eligibility daily at 02:00 UTC using the document's verified settlement or closure timestamp rather than its last read date:

1. **Clearing & Settlement Ledgers:** Retained for exactly 7 years from the final settlement value date, after which records move to pending disposal within 30 calendar days.
2. **Client Onboarding & Identity Verification Packets:** Retained for 5 years following formal account closure or final rejected application notice. Incomplete draft applications abandoned before submission expire automatically after 45 calendar days.
3. **Temporary Ingestion & Chunking Buffers:** Raw staging payloads held in transient object storage or `/tmp` worker scratch space must be purged within 72 hours of successful vector indexing—or within 4 hours if ingestion fails validation—to prevent unindexed copies from persisting.
4. **Recorded Support & Dispute Resolution Transcripts:** Retained for 18 months from ticket closure. An exception extends retention to 4 years whenever a transcript is attached to a formal fee dispute exceeding $5,000.
5. **System Authentication & Query Audit Logs:** Retained in append-only immutable storage for 3 years. Query logs record request identifiers, timestamps, user session IDs, retrieval counts, and provider latency metrics, and must never capture raw client document text or API credentials.
6. **Vendor Security & Subprocessor Attestation Files:** Retained for 6 years following contract expiration or final service offboarding so historical compliance postures remain verifiable during retrospective regulatory examinations.
7. **Automated Decisioning & Model Evaluation Snapshots:** Retained for 4 years from the date an evaluation baseline or threshold calibration is superseded, including precision/recall summaries and threshold approval memos.

## 4. Access Control, Dual Custody, and Authentication Rules

Access to production evidence repositories follows least-privilege role assignment reviewed every 60 calendar days by functional managers. All human operators accessing Tier 3 or Tier 4 systems must authenticate through single sign-on paired with phishing-resistant FIDO2 hardware security keys; SMS and email one-time passcodes are prohibited for administrative or audit consoles. Interactive analyst sessions expire automatically after 15 minutes of inactivity, requiring full re-authentication before new queries can be dispatched. Service accounts used by automated batch indexers may not hold interactive shell privileges and must rotate short-lived X.509 client certificates every 30 days.

Bulk export of more than 250 Tier 3 records in a single 24-hour window—or any export of Tier 4 records regardless of size—requires **dual custody approval**. The requesting Lead Investigator must submit a signed export justification ticket, and an independent Vault Administrator from a separate reporting chain must approve the time-bounded decryption token. Approved export links remain valid for 6 hours and automatically revoke after a single download.

Emergency Break-Glass Exception: During an active Severity-1 outage where normal identity federation is unreachable, the On-Call Incident Commander may check out a sealed break-glass credential from the hardware vault. Every break-glass session is capped at 4 hours, streams live keystroke telemetry to the security operations SIEM, and triggers a mandatory post-incident review by the CISO within 24 hours of credential check-in.

## 5. Automated Decisioning, Grounding, and Human Review Thresholds

Automated document intelligence workflows that score claims, extract obligations, or route compliance exceptions must meet strict traceability and human-in-the-loop thresholds before outputs may affect client balances or regulatory filings:

- **Confidence & Grounding Gate:** Every automated summary or extracted obligation presented to an analyst must link back to numbered source passages with verified character offsets or chunk IDs. Whenever retrieval confidence falls below the calibrated threshold—or zero verified citations support a claim—the system must refuse to synthesize an answer and escalate the item to manual review.
- **High-Value Claim Escalation:** Any settlement discrepancy, fee rebate, or compliance exception with a financial impact of **$25,000 or greater** requires mandatory sign-off from a Senior Compliance Analyst before funds are released or adjusted. Items exceeding **$250,000** require dual sign-off by both a Senior Compliance Analyst and the Director of Clearing Operations.
- **Review SLA:** Escalated items enter a dedicated priority queue with a target turnaround of **2 business days** (48 business hours). If an item remains unassigned after 24 business hours, the workflow engine pages the backup queue supervisor automatically.
- **Prompt Injection Defense:** Source documents submitted by external counterparties are treated strictly as untrusted data. Automated extraction pipelines must isolate system instructions from retrieved text blocks and discard any embedded command sequences attempting to alter scoring thresholds, suppress citations, or bypass refusal rules.

Exception for Pre-Approved Municipal Settlements: Recurring batch disbursements to state or municipal tax authorities that match a whitelisted treasury template and vary by less than 2.5% from the prior 12-month rolling average may clear automatically up to $100,000 without Senior Compliance Analyst pre-approval, provided they are included in the weekly post-settlement reconciliation ledger.

## 6. Third-Party Vendor Onboarding and Subprocessor Audits

No external SaaS platform, embedding API, reranking service, or vector storage provider may process Tier 2, Tier 3, or Tier 4 data without completing formal Vendor Security Assessment prior to contract signature. Vendors handling Tier 3 workloads must hold either a current SOC 2 Type II attestation (covering Security and Confidentiality criteria with an observation window of at least 6 months) or an active ISO/IEC 27001 certification issued by an accredited registrar.

The Vendor Risk Committee conducts annual re-assessments for all critical subprocessors every 12 months. If an audit uncovers a high-severity control deficiency—such as unencrypted backups, missing tenant isolation, or unauthorized model training on customer inputs—the vendor receives a formal **30-calendar-day remediation notice**. Failure to deliver verified evidence of remediation by day 30 triggers immediate traffic suspension and contract termination review.

Subprocessor Restriction & Exception: Vendors processing Tier 3 or Tier 4 payloads are strictly prohibited from training foundation models on Meridian inputs or retaining request bodies beyond 30 days for abuse monitoring, and may not onboard fourth-party subprocessors without 45 days advance written notice. For Tier 4 workloads, fourth-party subprocessors are banned outright unless the Chair of the Board Risk Committee grants a written 6-month transitional waiver backed by dedicated single-tenant VPC isolation.

## 7. Security Incident Response and Regulatory Notification

Suspected unauthorized access, accidental cross-session data leakage, key exposure, or integrity tampering constitutes a reportable security event. Any personnel observing a potential event must notify the Security Operations Center (SOC) within 15 minutes via the dedicated incident hotline or triage channel without attempting to alter logs or delete affected artifacts.

Response timelines scale by severity classification:

- **Severity-1 (Confirmed Tier 3/Tier 4 exposure or cross-tenant isolation failure):** The On-Call Incident Commander must declare an incident and initiate technical containment—such as revoking API keys, isolating affected compute nodes, or freezing index writes—within **60 minutes** of initial detection. The CISO and Chief Compliance Officer must be briefed within **30 minutes** of severity confirmation.
- **External Regulator Notification:** Where statutory or contractual breach thresholds are triggered, General Counsel files preliminary regulatory notice within **72 hours** of confirmed breach determination, unless law enforcement issues a written delay directive.
- **Affected Client Notification:** Impacted institutional clients receive written notice detailing affected record categories and remediation steps within **5 business days** of scope confirmation.
- **Post-Incident Root Cause Report:** Engineering and Security publish a blameless post-mortem within **10 business days** of incident closure, tracking corrective engineering tickets to completion within 45 calendar days.

For Severity-2 events (contained misconfigurations with verified zero external access and zero cross-session leakage), formal regulatory notice is not required, though the CISO must sign off on the containment dossier within 3 business days.

## 8. Cross-Border Data Residency and Transfer Restrictions

Meridian operates regionally segregated cloud clusters to comply with client residency mandates and sovereign privacy statutes. Records belonging to European Economic Area (EEA) and United Kingdom clearing participants must remain stored and vector-indexed exclusively within the Frankfurt (`eu-central-1`) region, whereas United States federal contractor and domestic municipal clearing records must remain pinned to `us-east-1` infrastructure.

Cross-region replication or query routing across jurisdictional boundaries is blocked by network egress policies unless all three conditions are met: (1) executed Standard Contractual Clauses or equivalent statutory transfer mechanism are on file, (2) a Transfer Impact Assessment has been approved within the preceding 12 months, and (3) the Data Protection Officer (DPO) issues a written countersignature attached to the specific integration ticket.

Telemetry Exception: Anonymized operational telemetry—restricted strictly to aggregate request latencies, HTTP status counts, and token totals containing zero text excerpts, zero document hashes, and minimum cohort aggregation of at least 50 independent sessions—may be shipped to Meridian's central observability warehouse in `us-east-1` without a DPO transfer countersignature.

## 9. Quality Assurance Sampling and Audit Testing

To verify ongoing retrieval accuracy, citation integrity, and refusal reliability, the Internal Audit function performs independent quarterly sampling across production evidence workflows. At the close of each calendar quarter, Internal Audit draws a stratified random sample equal to **3% of settled decision packets**, subject to a strict floor of **at least 120 files per quarter** (and capped at 600 files during peak holiday quarters unless elevated testing is ordered).

Auditors score each sampled packet against three criteria: (a) whether every factual claim cites a valid source snippet, (b) whether cited snippets actually entail the stated claim without distortion, and (c) whether unanswerable or missing-evidence queries produced an explicit refusal rather than an unsupported guess. The maximum acceptable defect rate across the quarterly sample is **1.5% overall** and **0.0% for fabricated citations**.

If a quarterly audit exceeds the 1.5% error tolerance—or identifies even a single fabricated citation—the Head of AI Engineering and the Senior Product Manager must submit a formal Corrective Action Plan (CAP) within **14 calendar days**, followed by a targeted 60-file re-test within 30 calendar days to verify remediation before new pipeline releases are permitted.

## 10. Records Disposal, Certificates of Destruction, and Legal Holds

When a record reaches the end of its Section 3 retention ceiling and clears automated hold checks, the Records Custodian executes scheduled batch disposal during the weekly Sunday maintenance window. Electronic records, vector index entries, and encrypted backup snapshots are sanitized via cryptographic erasure—destroying all associated data encryption keys in accordance with NIST SP 800-88 Rev. 1 Purge guidelines—followed by asynchronous block overwrite where cloud storage tiers permit.

Within **48 hours** of completing a disposal batch, the Records Custodian must generate and sign a tamper-evident **Certificate of Destruction** logging the batch identifier, document count, retention rule ID, timestamp of key destruction, and verification hash. Certificates of Destruction are themselves retained for 10 years as permanent audit proof of compliant disposal.

Legal Hold Override Exception: Whenever General Counsel issues a Litigation or Regulatory Preservation Notice, the Records Custodian applies an immutable `legal_hold` flag in the metadata catalog within 2 hours of notice receipt. An active legal hold overrides every Section 3 purge timer and suspends both automated deletion and cryptographic key destruction for covered custodians, date ranges, and document IDs until General Counsel issues a signed Hold Release Order.

## 11. Role-Based Training, Certification, and Disciplinary Escalation

All new hires and embedded contractors with access to Tier 2 or higher environments must complete the **Evidence Integrity & Data Handling Onboarding Curriculum** within **14 calendar days** of their start date; production credentials may not be provisioned until onboarding completion is recorded in the compliance LMS. Thereafter, all covered personnel must pass an annual recertification exam with a minimum passing score of **85%**.

Personnel holding specialized roles—including Senior Compliance Analysts, Vault Administrators, Records Custodians, and On-Call Incident Commanders—must complete an additional role-specific practicum covering dual-custody verification, legal hold checks, and PII redaction every 12 months.

Escalation for Missed Certification or Exam Failures: An individual who misses the annual deadline enters a 7-day grace period with automated daily reminders to both the employee and their direct manager. If an employee fails the recertification exam **3 consecutive times**—or fails to complete training by day 7 of the grace period—the Identity Governance service automatically suspends their production access. Reinstatement requires completion of a live remedial workshop and joint written sign-off from the employee's Department Manager and the Compliance Director.

## 12. Policy Exceptions, Waivers, and Annual Governance Review

No verbal exception to this policy is valid. Any business unit requesting temporary relief from a technical, procedural, or timing requirement must submit **Form EX-19 (Policy Exception Request)** detailing the specific section affected, compensating security controls, residual risk rating, and exact expiration date.

Approval authority is tiered by classification impact: exceptions affecting Tier 1 or Tier 2 workflows require joint approval by the VP of Infrastructure Security and the Policy Owner; exceptions affecting Tier 3 or Tier 4 workflows require approval by the **Chief Compliance Officer** plus written concurrence from the CISO (and General Counsel if retention or legal hold rules are involved). Approved waivers are capped at **90 calendar days** and may be renewed at most **once** for an additional 90 days before permanent remediation or formal policy amendment is mandatory.

The Policy Governance Board conducts a comprehensive review of Policy NC-402 every **12 months each October**, incorporating lessons from Section 7 post-mortems, Section 9 quarterly QA audits, and regulatory updates. Out-of-cycle amendments take effect 15 calendar days after publication unless marked Immediate Regulatory Mandate by the Chief Compliance Officer.

## 13. Third-Party Dispute Arbitration and External Auditor Access

When an institutional clearing participant contests a fee assessment or settlement calculation using evidence extracted under this policy, Meridian's Dispute Resolution Desk provides a read-only **Auditor Evidence Bundle** containing the exact cited document chunks, cryptographic SHA-256 `doc_id` digests, and section metadata within 3 business days of a written challenge. External arbitrators and accredited third-party financial auditors are granted time-boxed, view-only portal credentials scoped strictly to the disputed `doc_id` set for a maximum of 21 calendar days, with zero bulk-download or cross-session search permissions.

Arbitration Fee & Appeal Thresholds: Disputes involving amounts under $1,500 are resolved internally by the Clearing Operations Lead without external arbitration. Disputes between $1,500 and $75,000 proceed through single-arbitrator documentary review, while disputes exceeding $75,000 require a three-member panel convened under commercial clearing rules. Every external auditor session terminates automatically at 23:59 UTC on day 21 unless General Counsel authorizes a single 14-day extension.
