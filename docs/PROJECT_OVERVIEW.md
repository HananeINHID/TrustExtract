# Project Overview

# TrustExtract — A Hybrid AI System for Privacy-Preserving Document Processing and Intelligent Information Extraction

> **Slogan:** Protect locally. Extract intelligently.

---

## 1. Executive Summary

**TrustExtract** is a hybrid artificial intelligence solution engineered to process confidential and sensitive documents (employment contracts, medical records, financial statements, administrative documents) while preventing the exposure of personal identifiable information (PII) to remote cloud models.

Traditional approaches either:
1. Transfer complete documents to public cloud LLMs, risking regulatory non-compliance (GDPR / HIPAA) and confidential data leakage; or
2. Rely entirely on small local models, sacrificing the reasoning capabilities and structured extraction power of state-of-the-art multimodal foundation models.

TrustExtract bridges this divide by performing **local privacy-preserving preprocessing** (OCR, NER, pseudonymization, and human-in-the-loop review) on the user's device, while leveraging **Gemini models** (via Gemini API and Firebase AI Logic) strictly on sanitized, pseudonymized content.

---

## 2. General Workflow (10-Step Lifecycle)

1. **Document Ingestion**: The user imports a PDF, TXT, or scan in the client interface.
2. **Local Text Extraction**: Text is extracted locally using PyMuPDF / Tesseract or client parsers.
3. **Sensitive Entity Detection**: A local AI model (CamemBERT / XLM-RoBERTa or Gemini Nano) detects sensitive entities.
4. **Consistent Pseudonymization**: PII is replaced with consistent placeholders (`PERSON_001`, `COMPANY_001`, `DATE_001`).
5. **Human Review & Validation**: The user reviews, adjusts, and approves the pseudonymized document.
6. **Egress Guard Verification**: Only user-approved, verified content is authorized for transmission to the cloud.
7. **Cloud AI Extraction**: Gemini extracts structured key information from the pseudonymized document.
8. **Structured Output Generation**: The output is validated against strict JSON schemas, preserving placeholder tokens.
9. **Secure Cloud Persistence**: Firebase stores pseudonymized documents and extraction results (never original files).
10. **Local Result Consultation**: The user views results, with the option to reconstruct original values locally via the private vault.

Original documents and mapping tables remain **strictly and exclusively** on the user's machine.

---

## 3. Team Responsibilities & Division of Labor

We are two Master Data & Artificial Intelligence students collaborating on this system:

- **Member 1 — Local AI & Privacy (`local-ai/`)**:
  - NER model research and dataset preparation (French / Multilingual).
  - Fine-tuning of CamemBERT and XLM-RoBERTa for token classification.
  - Local OCR and text extraction (PyMuPDF, Tesseract).
  - Sensitive entity detection, pseudonymization engine, and local vault.
  - Model evaluation (Precision, Recall, F1-score) and optimization / quantization.
  - Local processing UI and validation components.

- **Member 2 — Cloud AI & Information Extraction (`cloud-ai/`)**:
  - Gemini model benchmarking and selection via the Google Gen AI SDK (`google-genai`).
  - Cloud AI extraction pipeline and prompt engineering (zero-shot, few-shot, classification).
  - Structured JSON generation, Pydantic validation, and extraction quality evaluation.
  - FastAPI REST API development and Docker containerization.

- **Shared Responsibilities**:
  - React/TypeScript frontend application (`frontend/`).
  - Firebase Authentication, Cloud Firestore, Firebase Storage, and Hosting.
  - Firebase AI Logic hybrid inference and App Check attestation.
  - End-to-end testing, documentation, and final deployment.

---

## 4. Dual Delivery Tracks

1. **Academic Track**: Demonstrates local NLP token classification (CamemBERT/XLM-RoBERTa) paired with a containerized FastAPI service consuming Gemini API.
2. **Hackathon Track (Google #BuildHybridAI 2026)**: Implements client-side hybrid routing with Gemini Nano on-device in Google Chrome and Gemini Cloud via Firebase AI Logic.
