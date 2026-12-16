# Build plan and acceptance criteria

## Milestone 1 – Data and identity
- Four Nagpur branch master records.
- Shared patient identity and branch-specific appointments.
- Import audit: source counts, unmatched patient links, duplicate phones, unknown branches, overlapping active slots.
- Patient self-registration only; doctor/staff/management accounts are provisioned by management.

## Milestone 2 – Role separation
- Management: cross-branch operations, finance, approvals, compliance.
- Doctor: assigned patients, handover, investigations, clinical evidence.
- Hospital staff: shift tasks, OT, equipment, inventory, SOPs.
- Patient: own profile, appointments, own reports/prescriptions.
- Enforce permissions in API and retrieval filters, not only frontend navigation.

## Milestone 3 – RAG
- PDF/TXT ingestion starter implemented.
- Add DOCX, OCR for scanned PDFs, document version/effective dates, branch/department ACL.
- Embedding generation and vector retrieval; add lexical + vector hybrid search and reranker.
- Citation format: document, page, version; abstain if evidence is insufficient.
- Evaluate retrieval recall@k, citation correctness, faithfulness and abstention.

## Milestone 4 – Agents and automation
- Supervisor routes to specialist agents.
- Tool registry for read-only search, appointment availability, draft task, approval request, notification.
- Explicit confirmation for appointment booking; human approval for payroll, procurement, staffing and clinical actions.
- Audit every tool call and record change.

## Critical safety
Synthetic data only in demos. Never use LLM output as the source of truth for schedules, billing, payroll, prescriptions or emergency triage. Clinical red-flag handling must use clinician-reviewed rules and escalation.
