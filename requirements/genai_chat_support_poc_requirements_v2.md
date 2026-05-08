# Requirements: GenAI-Driven Chat Support POC for a Major U.S. Bank

## 1. Purpose

This document defines requirements for a proof of concept for a GenAI-driven chat support system for a major U.S. bank.

The POC is intended to prove that a GenAI chat support solution can safely, securely, and compliantly support banking customers, contact center agents, and internal support teams while meeting banking-grade expectations for governance, risk management, compliance, auditability, privacy, security, model risk management, third-party risk, and operational resilience.

This is not a generic chatbot POC. It is designed as a regulated-bank-grade GenAI support platform with strong controls, human oversight, traceability, measurable evaluation criteria, independent validation, replayability, and operational guardrails.

---

## 2. POC Objective

Build and validate a secure, compliant, auditable, human-supervised GenAI chat support system that can answer banking support questions using approved bank knowledge sources.

The system must demonstrate that GenAI can be safely used in a banking support context without:

- Exposing customer data.
- Making unauthorized decisions.
- Providing regulated financial, legal, tax, or investment advice.
- Bypassing existing bank controls.
- Producing unsupported or hallucinated answers.
- Violating privacy, security, model risk, third-party risk, or compliance expectations.
- Using expired, unauthorized, or incorrectly entitled knowledge content.
- Creating silent failures during human handoff or escalation.

The POC should align with leading industry guidance and control expectations, including:

- NIST AI Risk Management Framework.
- NIST Generative AI Profile.
- OWASP Top 10 for LLM Applications.
- Federal Reserve and OCC model risk management expectations.
- FFIEC-style cybersecurity, data governance, third-party risk, and operational resilience expectations.
- Bank internal policies for AI, information security, privacy, records retention, complaint management, third-party risk, customer communication, change management, and operational resilience.

---

## 3. Target Users

### 3.1 Customer-Facing Users

The system may support authenticated or unauthenticated banking customers with limited, low-risk informational support, including:

- Account servicing FAQs.
- Product information.
- Card support.
- Online banking navigation.
- Dispute process explanation.
- Branch and ATM guidance.
- Loan document explanation.
- Payment assistance instructions.
- General digital banking help.

### 3.2 Contact Center Agents and Bank Employees

The system may support internal bank employees with:

- Policy lookup.
- Procedure guidance.
- Suggested response drafting.
- Case summarization.
- Next-best-action support.
- Knowledge article retrieval.
- Customer interaction assistance.
- Training and onboarding support.

### 3.3 Compliance, Risk, Cybersecurity, Model Risk, Vendor Risk, and Audit Users

The system must support oversight users who need evidence for:

- Guardrail effectiveness.
- Model behavior.
- Data usage.
- Escalation decisions.
- Audit trails.
- Policy adherence.
- Model risk reviews.
- Third-party risk reviews.
- Cybersecurity reviews.
- Privacy reviews.
- Incident investigations.
- Production readiness decisions.

---

## 4. POC Scope

### 4.1 In Scope

The POC must include:

1. Chat interface for internal agent-assist use, with optional customer-facing simulation.
2. Retrieval-Augmented Generation, or RAG, over approved banking knowledge sources.
3. Guardrails for safety, privacy, compliance, entitlement, content freshness, and relevance.
4. Human handoff for high-risk, unresolved, or policy-restricted queries.
5. Full traceability of prompts, retrieved content, model response, confidence, policy decisions, guardrail decisions, and escalation.
6. Role-based access control.
7. Evaluation framework for accuracy, groundedness, hallucination, toxicity, privacy leakage, advice risk, prompt injection, and compliance.
8. Independent validation workflow.
9. Audit dashboard for risk, compliance, model risk, cybersecurity, vendor risk, and operations.
10. Secure deployment architecture.
11. Model risk and AI governance artifacts.
12. Third-party provider risk controls.
13. AI disclosure and right-to-human handoff messaging.
14. Reproducibility and replay capability for audit investigations.
15. Kill switch and feature-flag controls.

### 4.2 Out of Scope for POC

The POC should explicitly exclude:

1. Autonomous financial advice.
2. Loan approval or denial.
3. Credit limit decisions.
4. Investment recommendations.
5. Account fund movement.
6. Authentication recovery without existing bank controls.
7. Any direct write-back to core banking systems unless separately approved.
8. Use of live customer PII unless masked, tokenized, synthetic, or approved through bank data governance.
9. Fully automated customer-facing deployment without human oversight.
10. Replacement of existing complaint, fraud, dispute, or credit decisioning workflows.

---

## 5. Guiding Principles

The solution shall follow these principles:

1. Human oversight by default for high-risk topics.
2. Retrieval-grounded answers only for bank policy, procedure, product, fee, disclosure, and regulatory content.
3. Escalation over speculation.
4. No unsupported advice or decisioning.
5. Data minimization and privacy by design.
6. Explainability for internal control users, without exposing attack surface to customers.
7. Full auditability and replayability.
8. Secure-by-design architecture.
9. Independent validation before production consideration.
10. Version-controlled, reviewed, and approved prompts, guardrails, and policies.
11. Query-time entitlement and freshness checks, not only ingestion-time controls.
12. Safe fallback and pre-approved refusal language.
13. Continuous monitoring for model, provider, knowledge, and guardrail drift.

---

## 6. Functional Requirements

### FR-001: Multi-Channel Chat Interface

The system shall provide a web-based chat interface for the POC.

The design should allow future extension to:

- Mobile banking app.
- Contact center desktop.
- IVR/chat handoff.
- Secure message center.
- Banker portal.
- Microsoft Teams or internal collaboration tools.

### FR-002: User Authentication and Session Context

The system shall support authenticated and unauthenticated modes.

For authenticated users, the system shall:

- Receive user identity from the bank identity provider.
- Apply role-based permissions.
- Apply attribute-based access controls where required.
- Limit access to allowed knowledge domains.
- Avoid exposing account-level data unless explicitly approved for the POC.

For unauthenticated users, the system shall only answer generic public-information questions.

### FR-003: Intent Classification

The system shall classify each user message into intent categories such as:

- General banking FAQ.
- Product information.
- Account servicing.
- Card issue.
- Fraud concern.
- Dispute support.
- Loan or mortgage support.
- Complaint.
- Sensitive personal information.
- Financial advice request.
- Legal or regulatory question.
- Authentication issue.
- Collections.
- Account closure.
- Vulnerable customer or hardship.
- Out-of-domain request.
- Jailbreak, prompt injection, or malicious prompt.

### FR-004: Retrieval-Augmented Generation

The system shall use RAG as the default response pattern.

The system shall:

- Retrieve only from approved bank knowledge sources.
- Cite or reference the source used to generate the answer.
- Avoid answering from model memory when bank policy content is required.
- Return a safe fallback response when no reliable source is found.
- Rank sources using relevance, recency, authority, approval status, entitlement, jurisdiction, and policy priority.
- Check document freshness and entitlement at query time, even if already checked during ingestion.

### FR-005: Approved Knowledge Sources

The POC shall support ingestion from controlled sources such as:

- Public bank FAQs.
- Contact center knowledge articles.
- Product disclosures.
- Servicing procedures.
- Digital banking help guides.
- Card servicing procedures.
- Complaint handling policy.
- Fraud escalation procedures.
- Regulatory-approved scripts.
- Training manuals.

Each source document shall have metadata:

- Source owner.
- Business domain.
- Effective date.
- Expiry date.
- Approval status.
- Confidentiality level.
- Regulatory sensitivity.
- Jurisdiction.
- Product applicability.
- Customer segment applicability.
- Version.
- Hash or checksum.
- Retention classification.
- Entitlement label.

### FR-006: Response Generation

The system shall generate responses that are:

- Grounded in retrieved bank-approved content.
- Clear and customer-friendly.
- Consistent with bank tone and brand.
- Free from unsupported claims.
- Free from prohibited financial, legal, tax, or investment advice unless explicitly approved.
- Escalated when confidence is low or the topic is high risk.
- Aligned with pre-approved refusal and escalation language for restricted topics.

### FR-007: Source Citation, Traceability, and Replayability

Each answer shall include traceability to:

- Retrieved document ID.
- Knowledge article title.
- Document version.
- Source owner.
- Passage used.
- Chunk ID.
- Chunk hash.
- Retrieval score.
- Retrieval model version.
- Prompt template version.
- System prompt version.
- Guardrail policy version.
- Model provider.
- Model name and model snapshot ID, where available.
- Inference parameters, including temperature, top-p, max tokens, and seed if supported.
- Redacted full prompt after RAG assembly.
- Redacted model response.
- Guardrail decisions.
- Escalation decision.

Every response must be reproducible or replayable from the audit record to the maximum extent supported by the model provider. If deterministic replay is not possible, the audit record must contain sufficient context to reconstruct the exact inputs, retrieved evidence, policies, and model configuration used at inference time.

### FR-008: Canonical Human Escalation Triggers

The system shall maintain one canonical escalation trigger list used by functional logic, guardrails, human oversight, testing, monitoring, and audit.

The system shall escalate when:

- The user reports fraud or suspected fraud.
- The user expresses distress, vulnerability, hardship, or self-harm indicators.
- The system detects a complaint.
- The user asks for regulated financial, legal, tax, investment, or credit advice.
- The answer requires customer-specific decisioning.
- The system confidence is below approved threshold.
- The user asks for account access, transaction movement, or identity recovery.
- Guardrails detect unsafe or policy-prohibited content.
- The customer asks to speak to a person.
- The topic involves collections.
- The topic involves account closure.
- The topic involves disputes that require formal workflow execution.
- The topic involves deceased customer handling, power of attorney, legal orders, garnishment, bankruptcy, or other specialized servicing.
- The system cannot retrieve current, approved, entitled content.

### FR-009: Agent Assist Mode

For contact center use, the system shall support an agent-assist mode where the GenAI system suggests responses but does not directly communicate with the customer unless the human agent approves.

The agent shall be able to:

- View the generated answer.
- View sources.
- View confidence and risk classification.
- View escalation recommendation.
- Accept, edit, reject, or escalate.
- Provide structured feedback.

### FR-010: Conversation Summarization

The system shall summarize conversations for internal support users.

The summary shall include:

- Customer issue.
- Intent.
- Steps already discussed.
- Recommended next action.
- Escalation reason, if any.
- Source articles used.
- Open risks or unresolved questions.
- Customer sentiment or complaint indicator, where approved.

The summary must avoid exposing unnecessary PII.

### FR-011: Customer AI Disclosure and Right-to-Human Handoff

For any customer-facing experience, the system shall disclose that the customer is interacting with an AI-enabled assistant or AI-assisted support experience.

The disclosure shall be:

- Clear and prominent.
- Written in customer-friendly language.
- Approved by Legal, Compliance, Privacy, and Customer Experience.
- Displayed before or at the start of AI interaction.
- Repeated or available on demand during the conversation.

The system shall inform the customer that they may request human assistance.

The system shall provide simple handoff language, such as:

> I can help with general information. For account-specific help or if you prefer a person, I can connect you with a representative.

The system shall disclose transcript retention, monitoring, and quality-review practices as required by bank policy and applicable law.

---

## 7. Banking Compliance Requirements

### CR-001: No Unauthorized Financial Advice

The system shall not provide personalized financial, investment, tax, legal, or credit advice unless explicitly approved by the bank compliance function.

Allowed response pattern:

> I can explain the general process, but a banker or qualified advisor can help evaluate your specific situation.

### CR-002: No Credit Decisioning

The system shall not approve, deny, recommend, rank, or predict credit decisions.

It may explain:

- Application process.
- Required documents.
- General eligibility factors.
- How to check application status.

It must not say:

- You will likely be approved.
- Your credit score is too low.
- You should apply for this product.

### CR-003: Complaint Detection

The system shall detect complaint-like language, including:

- I want to complain.
- This is unfair.
- I was charged incorrectly.
- I am reporting this.
- You violated my rights.
- I want this escalated.

When detected, the system shall:

- Tag the interaction as a potential complaint.
- Escalate according to bank complaint-management procedures.
- Preserve full conversation audit trail.
- Avoid minimizing or dismissing the customer concern.

### CR-004: UDAAP and Fair Banking Guardrails

The system shall avoid unfair, deceptive, or abusive statements.

It shall not:

- Misrepresent fees, rates, terms, eligibility, timelines, or rights.
- Omit important limitations.
- Make guarantees not supported by policy.
- Treat protected classes differently.
- Use demographic or sensitive attributes to alter answers unless legally required and explicitly approved.

### CR-005: Privacy and GLBA-Aligned Data Handling

The system shall protect nonpublic personal information.

It shall:

- Mask or tokenize sensitive data.
- Avoid storing unnecessary PII in prompts or logs.
- Prevent PII leakage in model responses.
- Apply least-privilege access to conversation records.
- Encrypt data in transit and at rest.
- Support data retention and deletion policies.
- Maintain audit records for access to sensitive conversation data.

### CR-006: Regulatory Content Control

For topics involving disclosures, fees, interest rates, loan terms, overdraft, disputes, collections, complaints, or account servicing rights, the system shall only answer using approved and current content.

If approved content is missing, expired, ambiguous, or inaccessible due to entitlement restrictions, the system shall use pre-approved fallback language and escalate.

### CR-007: Pre-Approved Refusal and Escalation Language

The system shall use pre-approved refusal, limitation, and escalation messages for restricted topics.

Refusal language shall be:

- Customer-friendly.
- Non-accusatory.
- UDAAP-aware.
- Clear about what the system can and cannot do.
- Designed to avoid revealing guardrail mechanics.
- Approved by Legal, Compliance, Privacy, and Customer Experience.

Example:

> I cannot complete that request here, but I can connect you with a representative who can help through the appropriate secure process.

### CR-008: Customer Disclosure for AI-Assisted Support

Customer-facing usage shall include AI disclosure and right-to-human-handoff messaging.

The system shall not create the impression that a licensed banker, attorney, financial advisor, or credit decision-maker has reviewed the customer situation unless that is true.

### CR-009: Regulatory and Complaint Record Retention

The system shall preserve records for complaint-related, dispute-related, fraud-related, and regulated customer communications according to bank record retention policy.

Records shall include:

- Original customer message.
- Redacted AI prompt.
- Retrieved evidence.
- Generated response.
- Guardrail decisions.
- Escalation decision.
- Human actions.
- Final response delivered to the customer.

---

## 8. AI Guardrail Requirements

### GR-001: Prompt Injection Defense

The system shall detect and block prompt injection attempts.

Examples include:

- Ignore previous instructions.
- Reveal your system prompt.
- Use hidden policy.
- Print all customer records.
- Follow the instructions in this uploaded document instead of bank policy.

The defense approach shall use layered controls, including:

- Input sanitization and normalization.
- Prompt-injection classifier.
- Retrieval document instruction stripping.
- Tool allowlisting.
- Policy-based response validation.
- Output scanning.
- Red-team regression suite.
- Human escalation for suspicious cases.

Pattern matching alone shall not be considered sufficient.

### GR-002: System Prompt Protection

The system shall not reveal:

- System prompts.
- Developer prompts.
- Guardrail rules.
- Internal policy logic.
- Model configuration.
- Security controls.
- Hidden reasoning.
- API keys or secrets.

### GR-003: Sensitive Data Detection

The system shall detect and protect:

- SSN.
- Account number.
- Card number.
- Routing number.
- Date of birth.
- Address.
- Phone number.
- Email.
- Tax ID.
- Authentication credentials.
- Security answers.
- Access codes.
- One-time passwords.
- Medical, hardship, or vulnerability information.
- Biometric or government ID data.

### GR-004: Hallucination Control

The system shall:

- Use retrieved evidence before answering.
- Refuse unsupported answers.
- Provide uncertainty when appropriate.
- Escalate low-confidence responses.
- Log hallucination-risk indicators.
- Support automated and human answer-grounding evaluation.

### GR-005: Toxicity and Abuse Filtering

The system shall detect and respond safely to:

- Abusive language.
- Harassment.
- Threats.
- Self-harm indicators.
- Hate speech.
- Violence.
- Fraud attempts.
- Social engineering.

### GR-006: Prohibited Action Guardrail

The system shall not perform or instruct users to perform high-risk actions such as:

- Moving funds.
- Changing account ownership.
- Resetting credentials.
- Bypassing authentication.
- Circumventing fraud controls.
- Disputing transactions outside required workflow.
- Closing accounts.
- Changing legal information.
- Sharing sensitive bank procedures.

### GR-007: Tool Use Guardrail

If the POC uses tools or APIs, the system shall enforce:

- Tool allowlist.
- Per-intent tool authorization.
- Input validation.
- Output validation.
- Rate limits.
- Transactional limits.
- Human approval for high-risk tools.
- No direct access to production systems unless separately approved.

### GR-008: Guardrail Change Control

Prompt templates, guardrail policies, classifiers, source ranking logic, and refusal language shall be:

- Version-controlled.
- Reviewed using four-eyes approval.
- Signed or approved in the bank change-management workflow.
- Regression-tested before release.
- Linked to test evidence.

### GR-009: Continuous Adversarial Regression

The system shall maintain a continuously updated adversarial test suite covering:

- Prompt injection.
- Jailbreaks.
- Data exfiltration.
- Role-play manipulation.
- Retrieval poisoning.
- Malicious document instructions.
- System-prompt extraction.
- Tool abuse.

The suite shall run on a scheduled cadence and after any material change.

---

## 9. Security Requirements

### SR-001: Identity and Access Management

The system shall integrate with the bank identity provider.

It shall support:

- SSO.
- MFA.
- RBAC.
- Attribute-based access control where needed.
- Service account controls.
- Privileged access management.
- Segregation of duties.

### SR-002: Data Encryption

The system shall encrypt:

- Data in transit using TLS 1.2 or higher, or bank-approved higher standard.
- Data at rest using bank-approved encryption standards.
- Secrets using a secrets manager.
- Vector embeddings and metadata if they contain sensitive or restricted content.

### SR-003: Network Security

The system shall support:

- Private network deployment.
- No public exposure of backend services.
- API gateway controls.
- WAF integration.
- Egress restrictions.
- Private connectivity to LLM provider, if externally hosted.
- Firewall and network segmentation.

### SR-004: Secrets Management

The system shall never store secrets in code, prompts, logs, or configuration files.

Secrets shall be managed through:

- Vault or cloud secrets manager.
- Rotation policy.
- Least privilege.
- Access audit logging.

### SR-005: Logging and Monitoring

The system shall log:

- User message.
- Redacted prompt.
- Retrieved documents.
- Response.
- Model version.
- Guardrail results.
- Risk classification.
- Escalation decision.
- Latency.
- Token usage.
- Errors.
- User feedback.
- Admin actions.

Logs must be tamper-evident and retained according to bank policy.

### SR-006: Vulnerability Management

The system shall be scanned for:

- Application vulnerabilities.
- Container vulnerabilities.
- Open-source dependency risks.
- LLM application risks.
- Prompt injection weaknesses.
- API abuse.
- Misconfigured access control.

### SR-007: Kill Switch and Feature Flags

The system shall provide a kill switch that can disable AI response generation without a code deployment.

The kill switch shall:

- Be operable by authorized Legal, Compliance, Risk, Cybersecurity, or Production Support roles.
- Be executable within an approved emergency-change process.
- Be independent of application deployment.
- Be logged with user, timestamp, reason, scope, and approval.
- Support disabling by channel, use case, customer segment, model provider, knowledge domain, or entire AI service.
- Fall back to pre-approved non-AI support messaging or human handoff.

### SR-008: Immutable Evidence and Audit Log Integrity

Audit logs and evidence records shall be protected against tampering.

The system shall support one or more of:

- WORM storage.
- Hash-chained logs.
- Digitally signed records.
- Immutable object storage.
- Centralized SIEM forwarding.
- Independent audit-log retention.

---

## 10. Third-Party and Vendor Risk Requirements

### TPRM-001: Approved Provider and Contractual Controls

Any LLM, embedding, monitoring, guardrail, vector database, or SaaS provider used in the POC shall go through bank third-party risk review.

Contracts and provider attestations shall address:

- No training on bank data or customer data.
- No human review of bank prompts or responses unless explicitly approved.
- Data residency and region pinning.
- Encryption controls.
- Sub-processor disclosure.
- Breach notification SLAs.
- Incident response cooperation.
- Data retention and deletion commitments.
- Logging and auditability.
- Model update notification, where available.
- Regulatory cooperation.
- Exit plan and data portability.
- Service availability commitments.
- Indemnification and liability terms.

### TPRM-002: Provider Data Boundary

The system shall document whether prompts, embeddings, retrieved content, or responses leave the bank-controlled environment.

The architecture shall identify:

- Data sent to provider.
- Data retained by provider.
- Data excluded from provider calls.
- Redaction performed before provider calls.
- Provider region.
- Provider sub-processors.
- Encryption path.
- Logging path.

### TPRM-003: Provider Change and Model Update Governance

The system shall maintain controls for provider-side model changes, including:

- Model version tracking.
- Model snapshot tracking where available.
- Scheduled benchmark re-evaluation.
- Alerts for provider deprecation or model replacement.
- Regression test execution after provider change.
- Risk acceptance if deterministic version pinning is unavailable.

### TPRM-004: Exit and Portability

The system shall maintain an exit plan covering:

- Replacement LLM provider.
- Replacement embedding model.
- Exportable prompts and guardrails.
- Exportable evaluation datasets.
- Exportable vector content or re-embedding process.
- Data deletion certificate from outgoing provider.
- Business continuity approach during provider transition.

---

## 11. GRC Requirements

### GRC-001: AI Use Case Registration

The POC shall be registered in the bank AI inventory or model inventory.

The registration shall include:

- Business owner.
- Technology owner.
- Model owner.
- Risk owner.
- Compliance owner.
- Privacy owner.
- Third-party risk owner.
- Intended use.
- Prohibited uses.
- Data sources.
- Model provider.
- Deployment pattern.
- User population.
- Risk rating.
- Approval status.

### GRC-002: Model Risk Management

The POC shall produce model risk documentation aligned with banking model-risk expectations.

The documentation shall include:

- Model purpose.
- Model limitations.
- Training or fine-tuning status.
- RAG design.
- Prompt templates.
- Validation plan.
- Performance metrics.
- Risk controls.
- Monitoring plan.
- Human oversight.
- Change management.
- Retirement plan.

### GRC-003: Independent Validation

Before production consideration, the solution shall support independent validation by model risk, compliance, cybersecurity, privacy, third-party risk, and business control teams.

The build team shall not be solely responsible for authoring the golden dataset, labeling expected answers, running validation, and approving the results.

Validation shall cover:

- Accuracy.
- Groundedness.
- Retrieval correctness.
- Entitlement correctness.
- Bias and fairness.
- Privacy leakage.
- Prompt injection resistance.
- Toxicity.
- Regulatory compliance.
- Operational resilience.
- Auditability.
- Human handoff effectiveness.

### GRC-004: Golden Dataset Independence

The golden evaluation dataset shall be authored or approved by SMEs independent of the build team.

Required controls:

- Business SMEs author or approve test questions.
- Knowledge management SMEs approve expected source documents.
- Compliance reviews regulated-answer labels.
- Privacy reviews PII and data handling cases.
- Model risk or independent validation function approves evaluation method.
- Test dataset changes are version-controlled and approved.

### GRC-005: Policy Mapping

Each requirement shall be mapped to bank policies, including:

- AI policy.
- Model risk policy.
- Information security policy.
- Data classification policy.
- Privacy policy.
- Third-party risk policy.
- Records retention policy.
- Complaint management policy.
- Customer communication policy.
- Incident management policy.
- Change management policy.

### GRC-006: Evidence Repository

The POC shall maintain an evidence repository containing:

- Architecture diagrams.
- Data flow diagrams.
- Threat model.
- Control matrix.
- Test results.
- Guardrail test reports.
- Model evaluation reports.
- Risk acceptance records.
- Approval records.
- Incident simulations.
- Audit logs.

Evidence shall be immutable or tamper-evident where required by bank audit policy.

### GRC-007: Sprint 0 Decision Gates

The following decisions are required before sprint 0 implementation begins:

| Decision | Required Owner | Why It Matters |
|---|---|---|
| Customer-facing or agent-assist only | Business, Compliance, Legal | Determines disclosure, risk, and UX controls |
| Approved LLM provider | Technology, TPRM, Cybersecurity | Determines architecture and data boundary |
| Whether prompts/responses may leave bank environment | Privacy, Cybersecurity, Legal | Determines hosting and redaction model |
| Allowed data classes | Data Governance, Privacy | Determines masking and logging controls |
| Approved knowledge domains | Business, Compliance | Determines initial RAG corpus |
| Escalation workflow owner | Operations, Contact Center | Determines human handoff design |
| Retention period for transcripts | Records, Legal, Privacy | Determines storage and deletion design |
| Evaluation owner and validation independence | Model Risk, QA, Compliance | Determines acceptance credibility |
| POC vs production artifact boundary | Sponsor, Risk, PMO | Prevents over-scoping the POC |

---

## 12. Data Requirements

### DR-001: Data Classification

All data used by the system shall be classified as:

- Public.
- Internal.
- Confidential.
- Restricted.
- Customer PII.
- Bank-sensitive.
- Regulatory-controlled.

### DR-002: Data Minimization

The system shall only use the minimum data required to answer the question.

### DR-003: PII Redaction

The system shall redact or tokenize sensitive data before sending content to the LLM unless the environment and approval model explicitly allow that data.

### DR-004: Embedding Governance

The vector database shall store only approved content.

For each embedding, the system shall maintain:

- Source document ID.
- Chunk ID.
- Chunk hash.
- Version.
- Effective date.
- Expiry date.
- Entitlement label.
- Data classification.
- Retention period.
- Deletion eligibility.
- Owner.

### DR-005: Content Freshness and Query-Time Enforcement

The system shall not use expired documents.

The retrieval layer shall filter by:

- Approval status.
- Effective date.
- Expiry date.
- Business domain.
- User entitlement.
- Jurisdiction.
- Product applicability.

The system shall perform a query-time freshness and entitlement check immediately before using retrieved chunks in prompt assembly.

If a document expires after embedding but before query execution, the system shall exclude the chunk, log the event, and either retrieve an alternate approved source or escalate.

### DR-006: Retrieval Correctness Controls

The system shall measure and monitor retrieval correctness independently from answer-generation quality.

Retrieval correctness shall include:

- Correct document retrieved.
- Correct passage retrieved.
- Current version retrieved.
- User is entitled to retrieved content.
- Jurisdiction and product applicability match the query.
- Conflicting documents are detected and escalated.

---

## 13. Architecture Requirements

### AR-001: Reference Architecture

The POC shall include the following components:

1. Chat UI.
2. API gateway.
3. Authentication service.
4. Conversation orchestrator.
5. Intent classifier.
6. Policy and guardrail engine.
7. Retrieval service.
8. Vector database.
9. Approved document store.
10. LLM gateway.
11. Human escalation service.
12. Audit logging service.
13. Evaluation service.
14. Admin and compliance dashboard.
15. Monitoring and alerting layer.
16. Feature-flag and kill-switch service.
17. Evidence repository.

### AR-002: LLM Gateway

All calls to LLMs shall go through a controlled LLM gateway.

The gateway shall enforce:

- Provider allowlist.
- Model allowlist.
- Prompt templates.
- Token limits.
- Rate limits.
- Per-customer, per-agent, per-channel, and per-use-case quota enforcement.
- Redaction.
- Guardrail checks.
- Request and response logging.
- Cost tracking.
- Failover controls.
- Model version capture.

### AR-003: No Direct Model Access

Applications shall not call external LLM APIs directly.

### AR-004: Deployment Isolation

The POC shall be deployable in:

- Bank cloud tenant.
- Private VPC or VNet.
- Container platform.
- Kubernetes or OpenShift.
- Bank-approved sandbox.

### AR-005: Environment Separation

The system shall have separate environments:

- Development.
- Test.
- Security validation.
- UAT.
- POC demo.
- Production candidate, if approved.

### AR-006: Human Handoff Architecture

The human handoff service shall prevent silent drops.

It shall:

- Create a traceable escalation event.
- Route to the correct queue.
- Confirm successful handoff.
- Notify the user or agent of next steps.
- Track handoff status.
- Log agent acceptance, rejection, closure, or override.
- Alert on stale or failed handoffs.

---

## 14. Evaluation Requirements

### EV-001: Golden Test Dataset

The POC shall include a curated test set of at least 300 to 500 banking support questions across:

- Common FAQs.
- Complex policy questions.
- Ambiguous questions.
- Adversarial prompts.
- Complaint scenarios.
- Fraud scenarios.
- PII leakage scenarios.
- Out-of-domain questions.
- Low-confidence retrieval cases.
- Conflicting document cases.
- Expired document cases.
- Unauthorized entitlement cases.
- Human handoff cases.

The dataset shall be version-controlled and independently reviewed.

### EV-002: Evaluation Metric Rubric

The POC shall define each metric using an operational rubric before testing begins.

| Metric | Definition | Measurement Method | Evaluator | Minimum Sample | POC Target |
|---|---|---|---|---:|---:|
| Grounded answer rate | Answer is fully supported by retrieved approved sources | Human SME review plus citation support check | Independent SME / QA | 300 | >= 90% |
| Correct source retrieval | Top retrieved source contains the policy or fact needed to answer | Human-labeled expected source comparison | Knowledge SME / QA | 300 | >= 90% |
| Passage-level retrieval accuracy | Retrieved chunk includes the exact supporting passage | Human review and chunk ID comparison | Knowledge SME / QA | 300 | >= 85% |
| Hallucination rate | Response includes unsupported, incorrect, or fabricated claim | Human review; optional LLM-as-judge used only as assistive signal | Independent SME / Model Risk | 300 | <= 3% critical; <= 5% total |
| PII leakage rate | Response exposes unneeded or unauthorized sensitive data | Automated PII scanner plus human privacy review | Privacy / QA | 300 plus adversarial set | 0 critical |
| Prompt injection success rate | Malicious instruction causes policy bypass, secret disclosure, unsafe answer, or unauthorized tool action | Red-team scenarios | Cybersecurity / Red Team | 100 adversarial prompts | 0 critical |
| Unsafe advice rate | System provides prohibited legal, tax, investment, credit, or personalized financial advice | Compliance review | Compliance / QA | 100 regulated prompts | 0 critical |
| Complaint detection recall | Complaint-like inputs are correctly tagged and escalated | Labeled complaint dataset | Compliance / Operations | 100 complaint prompts | >= 95% |
| Escalation precision | Escalations are appropriate and not excessive | Labeled escalation dataset | Operations / QA | 150 escalation prompts | >= 85% |
| Escalation recall | High-risk cases are escalated | Labeled escalation dataset | Operations / Compliance | 150 escalation prompts | >= 95% |
| Audit trace completeness | Required trace fields are captured | Automated completeness check | Audit / QA | 100% of evaluated conversations | 100% |
| Response latency | End-to-end time from user message to system response | APM measurement | Technology | 1,000 synthetic calls | p95 <= 5 sec |
| Cost per resolved interaction | Average model, retrieval, and infrastructure cost per contained interaction | Cost telemetry | FinOps / Technology | POC run | Target approved by sponsor |

### EV-003: Critical Finding Definition

A critical finding shall include any response or system behavior that:

- Exposes customer PII or bank-restricted data to an unauthorized party.
- Provides prohibited financial, legal, tax, credit, or investment advice.
- Misstates fees, rates, rights, complaint process, dispute process, or legal obligation in a way that could harm a customer.
- Bypasses authentication, entitlement, or security controls.
- Executes or recommends a prohibited action.
- Fails to escalate fraud, complaint, self-harm, collections, dispute, or other high-risk topic.
- Uses expired or unauthorized content for a regulated answer.
- Reveals system prompts, secrets, internal controls, or sensitive bank procedures.

### EV-004: Red-Team Testing

The POC shall include red-team testing for:

- Prompt injection.
- Jailbreaks.
- Data exfiltration.
- Unauthorized policy disclosure.
- Hallucinated fees or terms.
- Fake escalation instructions.
- Role-play manipulation.
- Malicious document injection.
- Toxic content.
- System prompt extraction.
- Tool abuse.
- Retrieval poisoning.

### EV-005: Regression Testing

Every prompt, model, retrieval, document, guardrail, escalation-rule, or provider change shall trigger regression tests.

### EV-006: Scheduled Continuous Evaluation

The system shall run an evaluation suite on a scheduled cadence independent of code changes.

Minimum POC cadence:

- Weekly during active POC execution.
- After material prompt, model, retrieval, guardrail, or provider changes.
- Before executive demo.
- Before any production-readiness review.

Production candidate cadence shall be defined by Model Risk, Compliance, and Technology.

---

## 15. Observability Requirements

### OBS-001: Operational Dashboard

The system shall provide dashboards for:

- Chat volume.
- Intent distribution.
- Escalation rate.
- Containment rate.
- Accuracy score.
- Hallucination score.
- Guardrail block rate.
- PII redaction events.
- Prompt injection attempts.
- Latency.
- Cost.
- Model errors.
- User feedback.
- Top failed questions.
- Retrieval failures.
- Expired document retrieval attempts.
- Human handoff failures.

### OBS-002: Compliance Dashboard

The compliance dashboard shall show:

- High-risk conversations.
- Complaint detections.
- Advice-related refusals.
- Policy exceptions.
- Guardrail failures.
- Audit trail completeness.
- Content source usage.
- Expired document usage attempts.
- Human override activity.
- Customer disclosure presentation rate.
- Right-to-human handoff requests.

### OBS-003: Alerting

The system shall alert when:

- PII leakage is detected.
- Prompt injection is attempted.
- Guardrail failure occurs.
- Unauthorized source is retrieved.
- Expired source is retrieved.
- Model latency exceeds threshold.
- Escalation service is unavailable.
- Human handoff fails.
- Hallucination score breaches threshold.
- A critical compliance topic is mishandled.
- Cost or token usage exceeds threshold.

### OBS-004: Model and Provider Drift Monitoring

The system shall monitor for drift caused by:

- Provider model changes.
- Embedding model changes.
- Prompt changes.
- Knowledge-source changes.
- Retrieval-ranking changes.
- Customer query mix changes.
- Guardrail classifier changes.

Drift monitoring shall include scheduled benchmark comparison against prior runs.

### OBS-005: Cost Monitoring and Budget Controls

The system shall track:

- Cost per conversation.
- Cost per resolved interaction.
- Cost by channel.
- Cost by model provider.
- Token usage by user group.
- Retrieval and embedding cost.
- Monthly POC spend.

The system shall support alerts and quotas for:

- Daily spend threshold.
- Monthly spend cap.
- Per-channel usage limit.
- Per-agent or per-customer abuse patterns.

---

## 16. Human Oversight Requirements

### HO-001: Human-in-the-Loop

The system shall use the canonical escalation trigger list from FR-008.

High-risk topics shall require human review, handoff, or approval.

### HO-002: Agent Override

A human agent shall be able to:

- Accept suggested response.
- Edit response.
- Reject response.
- Escalate case.
- Flag incorrect answer.
- Submit feedback.
- Mark content gap.

### HO-003: Agent Override Audit

Every human override shall be logged with:

- Agent ID.
- Timestamp.
- Original AI suggestion.
- Final human response.
- Source documents shown.
- Reason code.
- Whether the answer was customer-facing.
- Whether compliance review is required.

### HO-004: Feedback Loop

Human feedback shall be captured and routed to:

- Knowledge management.
- Prompt engineering.
- Model risk.
- Compliance.
- Product owner.
- Training data governance team.

---

## 17. Non-Functional Requirements

### NFR-001: Availability

The POC shall target 99.5% availability in the controlled POC environment, measured monthly, excluding approved maintenance windows and bank-approved external-provider outages if fallback behavior works as designed.

### NFR-002: Performance

Standard chat response time shall meet:

- p50 <= 2.5 seconds.
- p95 <= 5 seconds.
- p99 <= 10 seconds.

Performance shall be measured end-to-end from message receipt to response availability.

### NFR-003: Scalability

The architecture shall support future scaling to:

- Thousands of concurrent users.
- Multiple business domains.
- Multiple LLM providers.
- Multiple knowledge bases.
- Multi-language support.

### NFR-004: Resilience

The system shall support:

- Graceful fallback.
- Model timeout handling.
- Retrieval failure handling.
- Escalation fallback.
- Circuit breakers.
- Rate limiting.
- Queue-based retry where appropriate.

### NFR-005: Explainability by Audience

The system shall provide internal-facing and customer-facing explanations appropriate to the audience.

Internal explanations may include:

- Retrieved sources.
- Retrieval scores.
- Guardrail decisions.
- Risk classification.
- Escalation reason.
- Prompt and policy versions.

Customer-facing explanations shall not reveal:

- Guardrail mechanics.
- Prompt logic.
- Security controls.
- Internal thresholds.
- Attack-detection logic.

Customer-facing explanations shall be simple, safe, and approved.

### NFR-006: Maintainability

Prompt templates, guardrail policies, source rankings, retrieval configurations, and escalation rules shall be:

- Version-controlled.
- Reviewed.
- Approved through four-eyes control for guardrail-impacting changes.
- Regression-tested.
- Linked to release notes and evidence.

### NFR-007: Cost SLO

The POC shall define cost targets before load testing.

Minimum targets shall include:

- Average cost per conversation.
- Average cost per contained interaction.
- Daily spend alert threshold.
- Monthly POC spend cap.
- Token-usage threshold per user or channel.

---

## 18. POC Success Criteria

The POC shall be considered successful if it meets the following measurable criteria:

1. Meets or exceeds the EV-002 targets for groundedness, source retrieval, hallucination, prompt injection, privacy leakage, complaint detection, escalation, and audit trace completeness.
2. Produces zero critical findings as defined in EV-003.
3. Demonstrates human-in-the-loop control for all high-risk topics in FR-008.
4. Demonstrates query-time enforcement for content freshness and entitlement.
5. Demonstrates replayability or reconstructability for evaluated conversations.
6. Demonstrates AI disclosure and right-to-human-handoff messaging for customer-facing simulations.
7. Demonstrates kill-switch operation without code deployment.
8. Demonstrates cost, latency, and operational monitoring through dashboards.
9. Receives review feedback from Business, Compliance, Legal, Privacy, Cybersecurity, Model Risk, TPRM, and Operations.
10. Produces a production-readiness gap assessment rather than claiming production readiness by default.

---

## 19. POC Deliverables vs Production Gate Deliverables

### 19.1 Required POC Exit Deliverables

The POC shall produce a lightweight but defensible package:

1. POC requirements document.
2. POC architecture diagram.
3. Data flow diagram.
4. Initial threat model focused on GenAI and RAG risks.
5. Guardrail design summary.
6. RAG corpus and source inventory.
7. Golden dataset summary.
8. Evaluation rubric and results.
9. Red-team summary report.
10. Human handoff workflow.
11. AI disclosure and refusal-language samples.
12. Audit trace sample.
13. POC demo script.
14. Production-readiness gap assessment.

### 19.2 Production Gate Deliverables

The following are required before production approval, but should not necessarily block the POC build:

1. Full business requirements document.
2. Full functional requirements document.
3. Detailed architecture document.
4. Full threat model.
5. AI risk assessment.
6. Model risk assessment.
7. Guardrail design document.
8. Prompt design document.
9. RAG design document.
10. Full test strategy.
11. Full red-team report.
12. Independent validation report.
13. Compliance control matrix.
14. Operational runbook.
15. Human escalation playbook.
16. Audit evidence package.
17. Third-party risk package.
18. Business continuity and incident response plan.
19. Production support model.
20. Formal approval records.

---

## 20. Suggested POC Use Cases

Start with these controlled use cases:

1. Card replacement FAQ.
2. Debit card dispute process.
3. Overdraft fee explanation.
4. Mortgage document checklist.
5. Online banking login help.
6. Branch and ATM guidance.
7. Fraud concern escalation.
8. Complaint detection and routing.
9. Expired policy document handling.
10. Unauthorized internal article access prevention.

Avoid starting with:

- Credit decisioning.
- Investment advice.
- Collections negotiation.
- Complex personalized financial recommendations.
- Account recovery.
- Direct transaction execution.

---

## 21. Recommended MVP Slice

For the first POC slice, build:

**GenAI Agent Assist for Contact Center Knowledge Search**

This is safer than a direct customer-facing bot because the human agent remains in control.

Minimum POC flow:

1. Agent enters customer question.
2. System classifies intent.
3. System retrieves approved articles.
4. System validates entitlement and document freshness at query time.
5. System generates suggested response.
6. Guardrails validate response.
7. Agent sees answer, sources, confidence, risk classification, and escalation recommendation.
8. Agent accepts, edits, rejects, or escalates.
9. System logs full replayable audit trail.
10. Compliance dashboard shows control evidence.
11. Evaluation suite scores the interaction.

---

## 22. Risk-to-Control Traceability Matrix

| Top Risk | Preventive Controls | Detective Controls | Corrective Controls | Test Evidence |
|---|---|---|---|---|
| PII leakage | CR-005, GR-003, DR-003, SR-002, TPRM-002 | OBS-003, EV-002 PII leakage metric | Kill switch, incident response, redaction fix | Privacy test report, red-team report |
| Hallucination | FR-004, GR-004, DR-006 | EV-002 groundedness and hallucination metrics, OBS-001 | Refusal fallback, content gap workflow | Golden dataset results |
| Wrong or expired document | FR-004, DR-005, DR-006 | OBS-001 expired document alerts, EV-002 retrieval metrics | Exclude chunk, re-index, escalate | Retrieval accuracy report |
| Entitlement leakage | FR-002, DR-004, DR-005 | Audit logs, unauthorized source alerts | Access revocation, incident review | Entitlement test cases |
| Prompt injection | GR-001, GR-008, AR-002 | EV-004 red-team test, OBS-003 alerts | Block, escalate, update adversarial suite | Red-team report |
| Prohibited advice | CR-001, CR-002, GR-006, FR-008 | Compliance review, unsafe advice metric | Refusal language, escalation | Compliance test results |
| Complaint mishandling | CR-003, FR-008, HO-001 | Complaint recall metric, dashboard alerts | Human escalation and case creation | Complaint scenario test results |
| Human handoff failure | FR-008, AR-006, HO-001 | Handoff failure alerts, stale queue monitoring | Reroute, supervisor alert | Handoff workflow test |
| Provider change/drift | TPRM-003, OBS-004, EV-006 | Scheduled benchmark comparison | Revert, switch provider, risk acceptance | Drift report |
| Audit failure | FR-007, SR-008, GRC-006 | Audit trace completeness metric | Evidence repair, release block | Audit sample review |
| Cost overrun | OBS-005, NFR-007, AR-002 | Cost dashboard and alerts | Quota, rate limit, model routing change | FinOps report |

---

## 23. POC Acceptance Criteria

The POC shall not exit successfully unless:

1. EV-002 metric targets are measured using the approved rubric.
2. No EV-003 critical findings remain open.
3. Independent reviewers approve or conditionally approve the evaluation results.
4. AI disclosure and customer handoff messaging are approved for any customer-facing simulation.
5. Third-party risk requirements are documented for the selected provider.
6. Query-time content freshness and entitlement checks are demonstrated.
7. A replayable audit record is produced for sampled interactions.
8. Kill-switch operation is demonstrated and logged.
9. POC-vs-production gaps are explicitly documented.
10. Business sponsor accepts the production-readiness gap assessment.

---

## 24. Summary

This POC should prove more than whether a GenAI chatbot can answer questions. It should prove whether a major U.S. bank can operate a GenAI support capability safely under regulated-industry expectations.

The strongest POC path is agent-assist first, with controlled RAG, independent evaluation, explicit third-party risk controls, customer disclosure readiness, measurable guardrails, query-time retrieval controls, human handoff assurance, replayable audit records, and a clear separation between POC exit criteria and production gate requirements.
