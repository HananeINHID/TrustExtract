export const en = {
  // App
  appName: "TrustExtract",
  tagline: "Protect locally. Extract intelligently.",
  demoMode: "DEMO MODE — Synthetic data",
  language: "Language",
  switchLang: "FR",

  // Navigation
  nav: {
    home: "Home",
    newCase: "New Case",
    workspace: "Workspace",
    history: "History",
    settings: "Settings",
  },

  // Landing
  landing: {
    eyebrow: "Privacy-first hybrid AI · Firebase BuildHybridAI Hackathon 2026",
    headline: "Documents deserve\nbetter than a\nblind upload.",
    subheadline:
      "TrustExtract detects and masks sensitive information locally before any cloud AI touches your document. Original values never leave your machine.",
    cta: "Open a document",
    ctaDemo: "Try with synthetic data",
    architectureTitle: "Two AIs. One boundary.",
    architectureBody:
      "A bilingual XLM-RoBERTa model runs entirely on your device, detecting 22 categories of sensitive information. Only the approved, pseudonymized text crosses the boundary to Gemini for structured extraction.",
    categoriesTitle: "22 protected categories",
    phaseLocal: "On your device",
    phaseCloud: "Cloud-eligible",
    step1: "Import document",
    step2: "Detect sensitive entities",
    step3: "Pseudonymize locally",
    step4: "Review & approve",
    step5: "Extract with Gemini",
    step6: "Reconstruct locally",
    docTypesTitle: "Supported documents",
    contract: "Employment Contract",
    invoice: "Invoice",
    cv: "CV / Résumé",
    langTitle: "Bilingual support",
    langBody: "French and English, including mixed-language documents.",
    privacyTitle: "Privacy by design",
    privacyBody:
      "Original text, mapping tables and entity values are stored only in your browser session. They are never serialized into the outgoing cloud payload.",
    stackTitle: "Built with",
  },

  // New Case
  newCase: {
    title: "New Case",
    dropzone: "Drop a document here",
    dropzoneOr: "or",
    browse: "Browse files",
    supported: "File support depends on the connected Local AI adapter.",
    docType: "Document type",
    docTypePrompt: "Select…",
    langLabel: "Primary language",
    langNote: "Mixed FR/EN documents are accepted. Select the dominant language.",
    contract: "Employment Contract",
    invoice: "Invoice",
    cv: "CV / Résumé",
    fr: "French",
    en: "English",
    tryDemo: "Try with synthetic sample",
    beginAnalysis: "Begin analysis",
    validating: "Validating…",
  },

  // Privacy Lens
  privacyLens: {
    title: "Privacy Lens",
    panelOriginal: "Original document",
    panelProtected: "Protected version",
    boundary: "LOCAL DEVICE",
    cloudLabel: "CLOUD-ELIGIBLE",
    payloadInspector: "What leaves your device?",
    payloadNote:
      "This is the exact JSON payload that will be sent to the Cloud AI. It contains no original values.",
    entityCount: "entity detected",
    entityCountPlural: "entities detected",
    approveBtn: "Approve & transmit",
    editEntity: "Edit entities",
    approvalWarning:
      "Review the protected version carefully. Once you approve, the pseudonymized text will be sent to Cloud AI for extraction.",
    approved: "Approved",
    approvalInvalidated: "Approval invalidated — pseudonymized text was modified. Please re-approve.",
    addEntity: "Add entity",
    removeEntity: "Remove",
    categoryLabel: "Category",
    unsupportedLang: "This document language is not supported. Only French and English are accepted.",
  },

  // Intelligence Bridge
  bridge: {
    title: "Intelligence Bridge",
    stage_importing: "Importing document",
    stage_extracting_text: "Extracting text",
    stage_detecting_entities: "Detecting sensitive entities",
    stage_pseudonymizing: "Pseudonymizing",
    stage_awaiting_approval: "Awaiting your approval",
    stage_transmitting: "Transmitting approved payload",
    stage_extracting_structured: "Extracting structured data",
    stage_reconstructing: "Reconstructing original values",
    stage_complete: "Complete",
    stage_error: "Error",
    localLabel: "XLM-RoBERTa (local)",
    cloudLabel: "Gemini (cloud)",
    reconstructLabel: "Local reconstruction",
  },

  // Results
  results: {
    title: "Extraction results",
    viewStructured: "Structured",
    viewJson: "Protected JSON",
    viewReconstructed: "Reconstructed",
    exportJson: "Export JSON",
    printReceipt: "Privacy Receipt",
    noResults: "No results available.",
    warnings: "Warnings",
    partial: "Partial extraction — some fields could not be extracted.",
  },

  // Privacy Receipt
  receipt: {
    title: "Privacy Receipt",
    docId: "Document ID",
    docType: "Document type",
    language: "Language",
    entitiesProtected: "Entities protected",
    approvedAt: "Approved at",
    inferenceSource: "Inference source",
    originalDataLeft: "Original data transmitted",
    no: "No",
    receiptNote:
      "This receipt confirms that original values were pseudonymized before cloud transmission.",
  },

  // Errors
  errors: {
    unsupportedLang: "Unsupported language. Only French (fr) and English (en) are accepted.",
    approvalRequired: "User approval is required before transmitting to cloud AI.",
    egressBlocked: "Privacy guard blocked transmission: original text detected in payload.",
    cloudUnavailable: "Cloud AI is unavailable. Please check your connection.",
    noDocument: "No document loaded.",
    buildFailed: "Extraction failed.",
  },

  // General
  loading: "Loading…",
  retry: "Retry",
  back: "Back",
  close: "Close",
  cancel: "Cancel",
  confirm: "Confirm",
};

export type TranslationKey = typeof en;
