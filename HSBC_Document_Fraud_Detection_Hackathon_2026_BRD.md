
# Business Requirements Document (BRD)
## HSBC Document Fraud Detection Hackathon 2026

---

## 1. Background & Business Context

HSBC operates in a highly regulated, document-intensive environment where fraudulent or manipulated documents can directly impact underwriting quality, regulatory compliance, and financial risk exposure. During customer onboarding and underwriting, documents such as identity proofs, passports, licenses, and employment letters are frequently submitted. These documents are increasingly susceptible to fraud through digital manipulation, metadata tampering, reuse, or subtle textual and visual inconsistencies.

The **HSBC Document Fraud Detection Hackathon 2026** aims to explore an AI-assisted approach to proactively identify fraud risk signals in documents and support faster, more consistent underwriting decisions. The initiative is time-bound (3-day hackathon) and focused on delivering a **demo-ready, reusable fraud detection capability** rather than a production-hardened system.

---

## 2. Business Objectives & Goals

### 2.1 Primary Business Goals
- Build a **demo-able AI-assisted Document Fraud Detection module** that identifies fraud risk signals in submitted documents.
- Enable **faster underwriting decisions** by clearly surfacing risk indicators and evidence to human underwriters.
- Provide **explainability** for why a document is flagged as potentially fraudulent.

### 2.2 Strategic Goals
- Design the solution as a **reusable fraud detection component** applicable to insurance underwriting and other document-heavy workflows.
- Demonstrate **Hyper Velocity Engineering (HVE)** practices through rapid prototyping within a 3-day hackathon.

### 2.3 Hackathon Constraints
- Scope limited to **fraud signal identification**, not automated fraud decisions.
- Focus on detection, explanation, and scoring—not workflow orchestration or persistence.

---

## 3. In-Scope Requirements

### 3.1 Functional Scope
The solution shall detect fraud signals across **three anomaly categories**:
- Metadata
- Textual
- Visual

#### A. Metadata-Based Fraud Detection
- Source mismatch and device/application inconsistencies
- Missing or deleted metadata
- Editing software detection (e.g., Photoshop, Word)
- Timestamp anomalies (creation vs modification)
- File size or document characteristic anomalies

#### B. Textual Anomaly Detection
- Spelling errors
- Grammatical anomalies
- Cross-page or cross-document value inconsistencies
- Invalid dates or page numbering

#### C. Visual & Layout Anomaly Detection
- Font, color, and style mismatches
- Word- and sentence-level layout inconsistencies
- Layout drift or spacing anomalies
- Cropped or inconsistent document edges

### 3.2 Reconciliation Requirements
- Cross-page and cross-document reconciliation
- Highlight repeated-field mismatches (names, identifiers, totals)

---

## 4. Out-of-Scope / Discussion-Only Areas
- Logo detection
- Annotation analysis
- Overlay detection
- Advanced image forgery detection

---

## 5. User Journey & Demo Flow

### 5.1 Target User
- Underwriter / Risk Analyst

### 5.2 Demo Flow
1. Document upload
2. AI-driven fraud signal detection
3. Evidence-backed signal presentation
4. Confidence score and severity assignment
5. Human review and decision

---

## 6. Risk Scoring & Explainability
- Each fraud signal must include:
  - Category (Metadata / Textual / Visual)
  - Explanation
  - Confidence score
  - Severity level (Low / Medium / High)

Explainability is mandatory to enable trust and adoption.

---

## 7. Hackathon Delivery Plan

### Day 1 – Foundations
- Document ingestion and parsing
- Detect 2–3 fraud signals
- JSON-based signal output

### Day 2 – Signal Expansion
- Additional anomaly detection
- Visualize detected signals
- Define confidence scoring logic

### Day 3 – Risk & Demo
- Severity and confidence scoring
- Explainability
- End-to-end demo

---

## 8. Success Criteria
- Clear identification and explanation of fraud signals
- Usable confidence scoring for underwriters
- Demonstrated reusability beyond the hackathon

---

## 9. Assumptions & Dependencies
- Availability of sample fraudulent and non-fraudulent documents
- Explicit definition of metadata-to-signal mapping
- Explainability prioritized over model sophistication
