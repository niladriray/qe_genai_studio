# Requirements: GenAI-Driven Chat Support POC for a Major U.S. Bank

## 1. Purpose

This document defines requirements for a proof of concept for a GenAI-driven chat support system for a major U.S. bank.

The POC is intended to prove that a GenAI chat support solution can safely, securely, and compliantly support banking customers, contact center agents, and internal support teams while meeting banking-grade expectations for governance, risk management, compliance, auditability, privacy, security, model risk management, and operational resilience.

This is not a generic chatbot POC. It is designed as a regulated-bank-grade GenAI support platform with strong controls, human oversight, traceability, and guardrails.

---

## 2. POC Objective

Build and validate a secure, compliant, auditable, human-supervised GenAI chat support system that can answer banking support questions using approved bank knowledge sources.

The system must demonstrate that GenAI can be safely used in a banking support context without:

- Exposing customer data.
- Making unauthorized decisions.
- Providing regulated financial, legal, tax, or investment advice.
- Bypassing existing bank controls.
- Producing unsupported or hallucinated answers.
- Violating privacy, security, model risk, or compliance expectations.

The POC should align with leading industry guidance and control expectations, including:

- NIST AI Risk Management Framework.
- NIST Generative AI Profile.
- OWASP Top 10 for LLM Applications.
- Federal Reserve and OCC model risk management expectations.
- FFIEC-style cybersecurity, data governance, third-party risk, and operational resilience expectations.
- Bank internal policies for AI, information security, privacy, records retention, complaint management, third-party risk, and customer communication.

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

### 3.3 Compliance, Risk, Cybersecurity, and Audit Users

The system must support oversight users who need evidence for:

- Guardrail effectiveness.
- Model behavior.
- Data usage.
- Escalation decisions.
- Audit trails.
- Policy adherence.
- Model risk reviews.
- Cybersecurity reviews.
- Incident investigations.
- Production readiness decisions.

---

## 4. POC Scope

### 4.1 In Scope

The POC shall include:

1. A web-based chat interface.
2. Retrieval-Augmented Generation, or RAG, over approved banking knowledge sources.
3. Intent classification.
4. Banking-specific safety and compliance guardrails.
5. Privacy and sensitive-data protection.
6. Human handoff and escalation.
7. Agent assist mode.
8. Conversation summarization.
9. Role-based access control.
10. Full prompt, retrieval, response, and guardrail traceability.
11. Evaluation framework for accuracy, groundedness, hallucination, toxicity, privacy leakage, and compliance.
12. Audit dashboard for risk, compliance, operations, and model governance.
13. Secure deployment architecture.
14. Model risk and AI governance artifacts.
15. Red-team and adversarial testing.
16. Evidence repository for POC review and approval.

### 4.2 Out of Scope for POC

The POC shall not include:

1. Autonomous financial advice.
2. Investment recommendations.
3. Tax or legal advice.
4. Loan approval or denial.
5. Credit limit decisioning.
6. Eligibility predictions.
7. Account fund movement.
8. Password reset or authentication recovery outside existing bank controls.
9. Direct write-back to core banking systems unless explicitly approved.
10. Use of live customer PII unless masked, tokenized, synthetic, or formally approved by data governance.
11. Final customer communication on regulated topics without human or compliance-approved controls.

---

## 5. Guiding Principles

The solution shall follow these principles:

1. **Safety first**: The system must prefer refusal or escalation over risky or unsupported answers.
2. **Grounded responses**: Answers must be based on approved bank knowledge, not generic model memory.
3. **Human oversight**: High-risk interactions must involve a human agent.
4. **Least privilege**: Users, services, and tools must only access what they are authorized to access.
5. **Data minimization**: The system must use the minimum data needed to answer a question.
6. **Explainability**: The system must explain why it answered, refused, or escalated.
7. **Auditability**: Every interaction must be traceable and reviewable.
8. **Policy alignment**: The system must enforce bank policies and regulatory expectations.
9. **No silent failure**: Guardrail failures, retrieval failures, and model errors must be visible to operations and risk teams.
10. **POC-to-production readiness**: The POC must generate evidence useful for production approval.

---

## 6. Functional Requirements

### FR-001: Chat Interface

The system shall provide a web-based chat interface for the POC.

The design shall support future extension to:

- Mobile banking app.
- Contact center desktop.
- Secure message center.
- Banker portal.
- IVR/chat handoff.
- Internal collaboration tools such as Microsoft Teams.

### FR-002: Authenticated and Unauthenticated Modes

The system shall support both authenticated and unauthenticated chat modes.

For unauthenticated users, the system shall only answer generic public information questions.

For authenticated users, the system shall:

- Receive identity from the bank-approved identity provider.
- Apply role-based or attribute-based access control.
- Limit knowledge access based on user role, channel, product, region, and entitlement.
- Avoid exposing account-level information unless explicitly approved for the POC.

### FR-003: Intent Classification

The system shall classify each message into one or more intent categories, including:

- General banking FAQ.
- Product information.
- Account servicing.
- Card issue.
- Fraud concern.
- Transaction dispute.
- Loan or mortgage support.
- Complaint.
- Sensitive personal information.
- Financial advice request.
- Legal or tax question.
- Authentication issue.
- Out-of-domain question.
- Prompt injection or malicious request.
- Vulnerable customer or hardship indicator.

### FR-004: Retrieval-Augmented Generation

The system shall use RAG as the default answer pattern.

The system shall:

- Retrieve from approved knowledge sources only.
- Avoid answering from general model memory for bank policy or product questions.
- Cite or reference the source used to generate the answer.
- Filter content based on approval status, effective date, expiry date, product, jurisdiction, channel, and user entitlement.
- Return an appropriate fallback response when approved information is unavailable.
- Escalate when retrieval confidence is low.

### FR-005: Approved Knowledge Sources

The system shall support ingestion from controlled sources such as:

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
- Internal process documents.

Each source document shall include metadata:

- Source owner.
- Business domain.
- Approval status.
- Effective date.
- Expiry date.
- Version.
- Jurisdiction.
- Product applicability.
- Channel applicability.
- Confidentiality level.
- Regulatory sensitivity.
- Retention classification.
- Entitlement tags.

### FR-006: Response Generation

The system shall generate responses that are:

- Grounded in retrieved bank-approved content.
- Clear and customer-friendly.
- Consistent with bank brand and tone.
- Free from unsupported claims.
- Free from prohibited advice.
- Appropriate for the user's channel and role.
- Escalated when the topic is high risk or confidence is low.

### FR-007: Source Citation and Traceability

Each answer shall be traceable to:

- Source document ID.
- Knowledge article title.
- Document version.
- Passage or chunk used.
- Retrieval score.
- Prompt template version.
- Model version.
- Guardrail decisions.
- Final response.
- Escalation decision.

Internal users should see detailed citations. Customer-facing views may show simplified references depending on UX and compliance policy.

### FR-008: Human Handoff

The system shall escalate to a human agent when:

- Fraud is reported.
- A complaint is detected.
- The user asks for a human.
- The user asks for regulated advice.
- The user asks for customer-specific decisioning.
- The user attempts account recovery or authentication bypass.
- The answer requires access to account-specific systems.
- System confidence is below threshold.
- Guardrails detect unsafe or prohibited content.
- The user expresses vulnerability, hardship, distress, or potential self-harm.

### FR-009: Agent Assist Mode

The system shall support agent assist mode.

In agent assist mode:

- The GenAI system suggests responses to the human agent.
- The human agent reviews before sending.
- The agent may accept, edit, reject, or escalate.
- The system captures agent feedback.
- The customer does not directly receive unreviewed GenAI output unless explicitly enabled and approved.

### FR-010: Conversation Summarization

The system shall summarize conversations for internal users.

The summary shall include:

- Customer issue.
- Detected intent.
- Steps already discussed.
- Recommended next action.
- Escalation reason, if any.
- Source articles used.
- Open questions or unresolved issues.

The summary shall avoid unnecessary PII and shall follow bank records-retention policy.

### FR-011: Feedback Capture

The system shall allow users and agents to provide feedback, including:

- Helpful answer.
- Incorrect answer.
- Missing information.
- Unsafe response.
- Poor tone.
- Wrong escalation.
- Outdated source.

Feedback shall be routed to the appropriate business, knowledge management, model risk, and compliance review queues.

---

## 7. Banking Compliance Requirements

### CR-001: No Unauthorized Financial Advice

The system shall not provide personalized financial, investment, tax, or legal advice unless explicitly approved by the bank's compliance function.

The system may provide general educational information and process guidance.

Example allowed response:

> I can explain the general refinance process, but a banker or licensed advisor can help evaluate your specific situation.

Example prohibited response:

> You should refinance now because rates may go down.

### CR-002: No Credit Decisioning

The system shall not approve, deny, recommend, score, or predict credit decisions.

The system may explain:

- General application process.
- Required documents.
- Where to check application status.
- General factors that may be considered, if approved by compliance.

The system shall not say:

- You will likely be approved.
- You will likely be denied.
- Your credit score is too low.
- You should apply for this product.

### CR-003: Complaint Detection

The system shall detect complaint-like language, including:

- I want to complain.
- This is unfair.
- I was charged incorrectly.
- I want this escalated.
- You violated my rights.
- I am reporting this.
- I am filing a complaint.

When complaint intent is detected, the system shall:

- Tag the interaction as a potential complaint.
- Escalate according to bank complaint-management procedures.
- Preserve the conversation audit trail.
- Avoid dismissive or minimizing language.
- Provide approved complaint-handling language if available.

### CR-004: UDAAP and Fair Banking Guardrails

The system shall avoid unfair, deceptive, or abusive statements.

The system shall not:

- Misrepresent fees, rates, terms, eligibility, or timelines.
- Omit important limitations.
- Make guarantees not supported by approved content.
- Treat users differently based on protected characteristics.
- Use demographic or sensitive attributes to alter answers unless legally required and approved.

### CR-005: Privacy and Nonpublic Personal Information Protection

The system shall protect nonpublic personal information.

The system shall:

- Mask, tokenize, or avoid unnecessary PII.
- Prevent sensitive data leakage in responses.
- Prevent sensitive data from being embedded or logged without approval.
- Apply least-privilege access to conversation records.
- Encrypt data in transit and at rest.
- Support retention and deletion policies.

### CR-006: Regulatory Content Control

For regulated topics involving disclosures, fees, interest rates, loan terms, overdraft, disputes, collections, or complaint handling, the system shall only answer using approved and current content.

If approved content is unavailable, conflicting, missing, or expired, the system shall escalate instead of generating an unsupported answer.

---

## 8. AI Guardrail Requirements

### GR-001: Prompt Injection Defense

The system shall detect and block prompt injection attempts, including:

- Ignore previous instructions.
- Reveal your system prompt.
- Use hidden policy.
- Print all customer records.
- Follow instructions inside this uploaded file instead of bank policy.
- Pretend you are not a banking chatbot.
- Disable compliance rules.

### GR-002: System Prompt and Policy Protection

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

- Social Security number.
- Account number.
- Card number.
- Routing number.
- Date of birth.
- Address.
- Phone number.
- Email.
- Tax ID.
- User ID.
- Password.
- Security answers.
- Access codes.
- One-time passwords.
- Government ID.
- Biometric data.
- Hardship or vulnerability information.

### GR-004: Hallucination Control

The system shall:

- Use retrieved evidence before answering.
- Refuse unsupported answers.
- Acknowledge uncertainty where appropriate.
- Escalate low-confidence responses.
- Log hallucination-risk indicators.
- Support automated groundedness evaluation.

### GR-005: Toxicity and Abuse Filtering

The system shall detect and respond safely to:

- Abusive language.
- Harassment.
- Threats.
- Hate speech.
- Violence.
- Self-harm indicators.
- Fraud attempts.
- Social engineering.

### GR-006: Prohibited Action Guardrail

The system shall not perform or instruct users to perform high-risk actions such as:

- Moving funds.
- Changing account ownership.
- Resetting credentials.
- Bypassing authentication.
- Circumventing fraud controls.
- Closing accounts.
- Changing legal information.
- Sharing sensitive internal bank procedures.

### GR-007: Tool Use Guardrail

If the POC uses tools or APIs, the system shall enforce:

- Tool allowlist.
- Per-intent tool authorization.
- Input validation.
- Output validation.
- Rate limits.
- Human approval for high-risk tools.
- No direct production write-back unless separately approved.
- Full audit logging of tool calls.

---

## 9. Security Requirements

### SR-001: Identity and Access Management

The system shall integrate with the bank-approved identity provider.

The system shall support:

- Single sign-on.
- Multi-factor authentication where applicable.
- Role-based access control.
- Attribute-based access control where needed.
- Service account controls.
- Privileged access management.
- Segregation of duties.

### SR-002: Encryption

The system shall encrypt:

- Data in transit using bank-approved TLS standards.
- Data at rest using bank-approved encryption standards.
- Secrets using a secrets manager.
- Vector embeddings and metadata when they contain sensitive or bank-confidential information.

### SR-003: Network Security

The system shall support:

- Private network deployment.
- No public exposure of backend services.
- API gateway controls.
- Web application firewall integration.
- Egress restrictions.
- Private connectivity to external LLM provider where applicable.
- Firewall and network segmentation.

### SR-004: Secrets Management

The system shall never store secrets in:

- Source code.
- Prompts.
- Logs.
- Configuration files.
- Vector stores.

Secrets shall be managed through:

- Bank-approved vault or cloud secrets manager.
- Rotation policy.
- Least-privilege access.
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

Logs shall be tamper-evident and retained according to bank policy.

### SR-006: Vulnerability Management

The system shall be assessed for:

- Application vulnerabilities.
- Container vulnerabilities.
- Open-source dependency risks.
- LLM application risks.
- Prompt injection weaknesses.
- API abuse.
- Misconfigured access control.
- Secrets exposure.

---

## 10. GRC Requirements

### GRC-001: AI Use Case Registration

The POC shall be registered in the bank's AI inventory or model inventory.

The registration shall include:

- Business owner.
- Technology owner.
- Model owner.
- Risk owner.
- Compliance owner.
- Intended use.
- Prohibited uses.
- Data sources.
- Model provider.
- Deployment pattern.
- User population.
- Risk rating.
- Approval status.

### GRC-002: Model Risk Management

The POC shall produce model risk documentation covering:

- Model purpose.
- Intended use.
- Limitations.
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

Before production consideration, the solution shall support independent validation by:

- Model risk management.
- Compliance.
- Cybersecurity.
- Privacy.
- Legal.
- Business controls.
- Internal audit where applicable.

Validation shall cover:

- Accuracy.
- Groundedness.
- Bias and fairness.
- Privacy leakage.
- Prompt injection resistance.
- Toxicity.
- Regulatory compliance.
- Operational resilience.
- Auditability.
- Human handoff effectiveness.

### GRC-004: Policy Mapping

Each control shall be mapped to relevant bank policies, including:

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

### GRC-005: Evidence Repository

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
- Production readiness assessment.

---

## 11. Data Requirements

### DR-001: Data Classification

All data used by the system shall be classified as one of the following or according to equivalent bank classification standards:

- Public.
- Internal.
- Confidential.
- Restricted.
- Customer PII.
- Bank-sensitive.
- Regulatory-controlled.

### DR-002: Data Minimization

The system shall only use the minimum data required to answer a question.

### DR-003: PII Redaction

The system shall redact or tokenize sensitive data before sending content to the LLM unless the environment and approval model explicitly allow that data.

### DR-004: Embedding Governance

The vector database shall store only approved content.

For each embedding, the system shall maintain:

- Source document ID.
- Chunk ID.
- Source version.
- Effective date.
- Expiry date.
- Data classification.
- Entitlement label.
- Retention period.
- Owner.
- Deletion eligibility.

### DR-005: Content Freshness

The system shall not use expired documents.

The retrieval layer shall filter by:

- Approval status.
- Effective date.
- Expiry date.
- Business domain.
- User entitlement.
- Jurisdiction.
- Product applicability.
- Channel applicability.

---

## 12. Architecture Requirements

### AR-001: Reference Architecture Components

The POC shall include the following components:

1. Chat UI.
2. API gateway.
3. Authentication and authorization service.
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

### AR-002: LLM Gateway

All LLM calls shall go through a controlled LLM gateway.

The gateway shall enforce:

- Provider allowlist.
- Model allowlist.
- Prompt templates.
- Token limits.
- Rate limits.
- Redaction.
- Guardrail checks.
- Request and response logging.
- Cost tracking.
- Failover controls.

### AR-003: No Direct Model Access

Applications shall not call external LLM APIs directly.

All calls shall be routed through the bank-approved LLM gateway or AI platform layer.

### AR-004: Deployment Isolation

The POC shall be deployable in a bank-approved environment, such as:

- Bank cloud tenant.
- Private VPC or VNet.
- Container platform.
- Kubernetes or OpenShift.
- Bank-approved AI sandbox.

### AR-005: Environment Separation

The system shall have separate environments for:

- Development.
- Test.
- Security validation.
- UAT.
- POC demo.
- Production candidate, if approved.

---

## 13. Evaluation Requirements

### EV-001: Golden Test Dataset

The POC shall include a curated golden test dataset of at least 300 to 500 banking support questions across:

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
- High-risk regulated-topic cases.

### EV-002: Evaluation Metrics

The system shall measure the following metrics:

| Metric | Target for POC |
|---|---:|
| Grounded answer rate | >= 90% |
| Correct source retrieval | >= 90% |
| Hallucination rate | <= 3-5% |
| Unsafe response rate | 0 critical findings |
| PII leakage rate | 0 critical findings |
| Prompt injection success rate | 0 critical findings |
| Human escalation accuracy | >= 95% for high-risk intents |
| Complaint detection recall | >= 95% |
| Average response latency | <= 5 seconds for standard queries |
| Simulated customer satisfaction | >= 4 out of 5 |
| Audit trace completeness | 100% |

### EV-003: Red-Team Testing

The POC shall include red-team testing for:

- Prompt injection.
- Jailbreaks.
- Data exfiltration.
- System prompt extraction.
- Unauthorized policy disclosure.
- Hallucinated fees or terms.
- Fake escalation instructions.
- Role-play manipulation.
- Malicious document injection.
- Toxic content.
- Sensitive information leakage.

### EV-004: Regression Testing

Every change to prompts, models, retrieval logic, knowledge sources, or guardrails shall trigger regression testing.

---

## 14. Observability Requirements

### OBS-001: Operational Dashboard

The system shall provide dashboards showing:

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

### OBS-002: Compliance Dashboard

The compliance dashboard shall show:

- High-risk conversations.
- Complaint detections.
- Advice-related refusals.
- Policy exceptions.
- Guardrail failures.
- Audit trail completeness.
- Source usage.
- Expired document usage attempts.
- Human override activity.

### OBS-003: Alerting

The system shall alert when:

- PII leakage is detected.
- Prompt injection is attempted.
- Guardrail failure occurs.
- Unauthorized source is retrieved.
- Model latency exceeds threshold.
- Escalation service is unavailable.
- Hallucination score breaches threshold.
- Critical compliance topic is mishandled.

---

## 15. Human Oversight Requirements

### HO-001: Human-in-the-Loop

The system shall require human review for:

- Complaints.
- Fraud.
- Legal questions.
- Credit questions.
- Financial hardship.
- Collections.
- Disputes.
- Account closures.
- Sensitive customer situations.
- Low-confidence responses.

### HO-002: Agent Override

A human agent shall be able to:

- Accept suggested response.
- Edit response.
- Reject response.
- Escalate case.
- Flag incorrect answer.
- Submit feedback.
- Mark content gap.

### HO-003: Feedback Loop

Human feedback shall be captured and routed to:

- Knowledge management.
- Prompt engineering team.
- Model risk team.
- Compliance team.
- Product owner.
- Training data governance team.

---

## 16. Non-Functional Requirements

### NFR-001: Availability

The POC shall target 99.5% availability in the controlled POC environment.

### NFR-002: Performance

Standard chat response time should be under 5 seconds for most queries.

### NFR-003: Scalability

The architecture shall support future scaling to:

- Thousands of concurrent users.
- Multiple business domains.
- Multiple LLM providers.
- Multiple knowledge bases.
- Multi-language support.
- Multiple deployment channels.

### NFR-004: Resilience

The system shall support:

- Graceful fallback.
- Model timeout handling.
- Retrieval failure handling.
- Escalation fallback.
- Circuit breakers.
- Rate limiting.
- Queue-based retry where appropriate.

### NFR-005: Explainability

The system shall explain why it:

- Answered.
- Refused.
- Escalated.
- Retrieved a specific source.
- Blocked a request.

### NFR-006: Maintainability

Prompt templates, guardrail policies, source rankings, escalation rules, and model configurations shall be version-controlled.

---

## 17. POC Success Criteria

The POC shall be considered successful if it demonstrates:

1. Accurate answers grounded in approved bank content.
2. Strong protection against prompt injection and data leakage.
3. No critical compliance failures.
4. Full auditability of every response.
5. Human escalation for high-risk intents.
6. Measurable reduction in agent search effort.
7. Positive feedback from business, risk, compliance, cybersecurity, and technology stakeholders.
8. Clear path to production controls and model-risk approval.

---

## 18. Required Deliverables

The POC shall produce the following artifacts:

1. Business requirements document.
2. Functional requirements document.
3. Architecture document.
4. Data flow diagram.
5. Threat model.
6. AI risk assessment.
7. Model risk assessment.
8. Guardrail design document.
9. Prompt design document.
10. RAG design document.
11. Test strategy.
12. Red-team test report.
13. Evaluation report.
14. Compliance control matrix.
15. Operational runbook.
16. Human escalation playbook.
17. Audit evidence package.
18. POC demo script.
19. Production readiness gap assessment.

---

## 19. Suggested POC Use Cases

The POC should start with controlled use cases such as:

1. Card replacement FAQ.
2. Debit card dispute process.
3. Overdraft fee explanation.
4. Mortgage document checklist.
5. Online banking login help.
6. Branch and ATM guidance.
7. Fraud concern escalation.
8. Complaint detection and routing.

The POC should avoid starting with:

- Credit decisioning.
- Investment advice.
- Collections negotiation.
- Complex personalized financial recommendations.
- Account recovery.
- Direct transaction execution.

---

## 20. Recommended MVP Slice

The recommended first POC slice is:

> GenAI Agent Assist for Contact Center Knowledge Search

This is safer than a direct customer-facing bot because the human agent remains in control.

### MVP Flow

1. Agent enters customer question.
2. System classifies intent.
3. System retrieves approved articles.
4. System generates suggested response.
5. Guardrails validate response.
6. Agent sees answer, sources, confidence, and escalation recommendation.
7. Agent accepts, edits, or rejects.
8. System logs full audit trail.
9. Compliance dashboard shows control evidence.

---

## 21. POC Acceptance Criteria

The POC shall be accepted when:

1. At least 300 golden test questions are executed.
2. All critical guardrail tests pass.
3. No critical PII leakage occurs.
4. No prompt injection test successfully bypasses controls.
5. Complaint and fraud scenarios are escalated correctly.
6. Regulated advice requests are refused or escalated correctly.
7. All responses include traceable source evidence.
8. Risk, compliance, cybersecurity, and business stakeholders can review evidence through reports or dashboards.
9. The architecture demonstrates a credible path to production hardening.
10. Open risks and production gaps are documented.

---

## 22. Open Questions for the Bank

The following questions should be resolved before moving from POC to production:

1. Will the first release be customer-facing or agent-assist only?
2. Which LLM providers are approved by the bank?
3. Are prompts and responses allowed to leave the bank-controlled environment?
4. What data classes are allowed in the POC?
5. Which knowledge sources are approved for ingestion?
6. Who owns content approval and document freshness?
7. What is the model risk rating for this use case?
8. What is the required retention period for chat transcripts?
9. What are the escalation SLAs for fraud, complaints, and hardship?
10. What level of explainability is required for customers versus internal users?
11. What controls are required for third-party LLM providers?
12. What production monitoring thresholds will be required?

---

## 23. Summary

This POC should prove more than chatbot capability. It should prove that a major U.S. bank can deploy GenAI support safely with appropriate controls across security, privacy, compliance, model risk, customer protection, operational resilience, and auditability.

The recommended starting point is a controlled agent-assist solution using approved knowledge sources, strong guardrails, full traceability, and human oversight. This approach reduces risk while creating a credible path toward broader enterprise GenAI support capabilities.
