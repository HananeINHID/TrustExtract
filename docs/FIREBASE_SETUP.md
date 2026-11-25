# Firebase Setup & Architecture Guide

## 1. Overview

TrustExtract relies on a **single shared Firebase project** for both team members.
No remote Firebase resources are provisioned automatically during initialization. All infrastructure configurations are prepared as code in `firebase/` and `firebase.json`.

---

## 2. Cloud Firestore Collections Specification

### Security & Privacy Principle
Firestore strictly stores **only user-approved pseudonymized documents and non-sensitive extraction metadata**. 
**NEVER STORE IN FIRESTORE OR STORAGE:**
- Original confidential documents (PDF, TXT, images)
- Correspondence / pseudonym-to-PII mapping tables (kept exclusively in local vault on device)
- Original personal data values (names, addresses, national IDs, emails, phone numbers)
- Gemini API keys or service account credentials
- Reconstructed text containing resolved personal information

### Initial Collections

```mermaid
erDiagram
    USERS ||--o{ DOCUMENTS : "owns"
    DOCUMENTS ||--o{ EXTRACTION_RESULTS : "yields"
    USERS ||--o{ AUDIT_EVENTS : "triggers"

    USERS {
        string uid PK
        string email
        string display_name
        timestamp created_at
        timestamp last_login
    }

    DOCUMENTS {
        string document_id PK
        string owner_uid FK
        string document_type
        string language
        string pseudonymized_text
        string privacy_review_status
        boolean contains_original_pii
        int detected_entities_count
        timestamp created_at
    }

    EXTRACTION_RESULTS {
        string result_id PK
        string document_id FK
        string owner_uid FK
        string status
        map extracted_fields
        array warnings
        string inference_source
        timestamp created_at
    }

    AUDIT_EVENTS {
        string event_id PK
        string owner_uid FK
        string source
        string mode
        string note
        timestamp at
    }
```

#### Collection 1: `users/{userId}`
- **Purpose**: User identity and profile metadata.
- **Fields**:
  - `uid` (`string`): Firebase Auth UID.
  - `email` (`string`): User email.
  - `display_name` (`string`): Display name.
  - `created_at` (`timestamp`): Account creation date.
- **Permissions**: Read & write restricted strictly to `request.auth.uid == userId`.

#### Collection 2: `documents/{documentId}`
- **Purpose**: Approved, pseudonymized documents ready for extraction or archival.
- **Fields**:
  - `document_id` (`string`): Unique document identifier.
  - `owner_uid` (`string`): Reference to `users/{userId}`.
  - `document_type` (`string`): e.g. `employment_contract`, `invoice`, `medical_report`.
  - `language` (`string`): ISO language code (e.g. `fr`, `en`).
  - `pseudonymized_text` (`string`): Sanitized text where PII is replaced by tokens (e.g. `PERSON_001`, `COMPANY_001`).
  - `privacy_review_status` (`string`): Must be `"approved"`.
  - `contains_original_pii` (`boolean`): Must be `false`.
  - `detected_entities_count` (`integer`): Number of sensitive tokens detected and replaced locally.
  - `created_at` (`timestamp`): Timestamp of creation.
- **Permissions**: Read/write restricted to authenticated owner. Create operation strictly validated to enforce `contains_original_pii == false` and `privacy_review_status == 'approved'`.

#### Collection 3: `extraction_results/{resultId}`
- **Purpose**: Structured JSON extraction output returned by the AI services.
- **Fields**:
  - `result_id` (`string`): Unique extraction result identifier.
  - `document_id` (`string`): Reference to `documents/{documentId}`.
  - `owner_uid` (`string`): Reference to `users/{userId}`.
  - `status` (`string`): `"success"`, `"partial"`, or `"error"`.
  - `extracted_fields` (`map`): Structured key-value fields (placeholders preserved, missing fields null).
  - `warnings` (`array[string]`): Extraction warnings or uncertainty flags.
  - `inference_source` (`string`): `"academic_gemini_api"`, `"firebase_ai_on_device"`, `"firebase_ai_in_cloud"`.
  - `created_at` (`timestamp`): Timestamp of extraction.
- **Permissions**: Read & write restricted strictly to `request.auth.uid == owner_uid`.

#### Collection 4: `audit_events/{eventId}`
- **Purpose**: Append-only log of AI inference operations (source verification, model mode).
- **Fields**:
  - `event_id` (`string`): Unique event identifier.
  - `owner_uid` (`string`): Authenticated user ID.
  - `source` (`string`): `"ON_DEVICE"` or `"IN_CLOUD"`.
  - `mode` (`string`): `"ONLY_ON_DEVICE"` or `"ONLY_IN_CLOUD"`.
  - `note` (`string`): Audit notice (e.g. "Observed after execution. Not a preventative egress control").
  - `at` (`string` / `timestamp`): Timestamp of invocation.
- **Permissions**: Create allowed for owner without any sensitive keys (`original_text`, `correspondence_table`, `pii_values`). Updates and deletes are **forbidden** (`allow update, delete: if false`).

---

## 3. Firebase Cloud Storage Structure

Storage is strictly used for storing pseudonymized document exports (if user requests download or cloud sync).
- **Path**: `/users/{userId}/pseudonymized/{documentId}.json`
- **Security Rule**: Read and write allowed only if `request.auth.uid == userId`.
- **Prohibition**: Original binary documents (PDFs, raw images) and mapping files are **never** uploaded to Cloud Storage.

---

## 4. Manual Setup Instructions

Follow these steps once the team is ready to connect the Firebase project:

1. **Create Shared Project**:
   - Go to [Firebase Console](https://console.firebase.google.com/).
   - Click "Add project" and name it (e.g., `trustextract-hackathon-2026`).
   - Add both team members as Project Owners.

2. **Activate Core Services**:
   - **Authentication**: Enable Email/Password or Google provider.
   - **Firestore**: Create database in production mode (default rules will be overwritten by `firebase/firestore.rules`). Choose an appropriate region (e.g., `europe-west9` or `us-central1`).
   - **Storage**: Enable Cloud Storage default bucket.
   - **Hosting**: Enable Firebase Hosting.

3. **Configure Firebase AI Logic**:
   - Navigate to **Build > AI Logic** in Firebase Console.
   - Select **Gemini Developer API** backend (free tier available for hackathon exploration without mandatory billing).
   - Enforce **Firebase App Check** for AI Logic services.

4. **Register Web App & Environment Variables**:
   - Register a Web Application under Project Settings.
   - Copy the configuration object into `frontend/.env` based on `frontend/.env.example`:
     ```env
     VITE_FIREBASE_API_KEY=your_api_key
     VITE_FIREBASE_AUTH_DOMAIN=your_project.firebaseapp.com
     VITE_FIREBASE_PROJECT_ID=your_project_id
     VITE_FIREBASE_STORAGE_BUCKET=your_project.appspot.com
     VITE_FIREBASE_MESSAGING_SENDER_ID=your_sender_id
     VITE_FIREBASE_APP_ID=your_app_id
     VITE_FIREBASE_APPCHECK_DEBUG_TOKEN=your_local_debug_token
     ```
   - Update `.firebaserc`:
     ```json
     {
       "projects": {
         "default": "your-firebase-project-id"
       }
     }
     ```

5. **Deploy Rules and Emulators**:
   - Install Firebase CLI: `npm install -g firebase-tools`
   - Log in: `firebase login`
   - Test locally with emulators:
     ```bash
     firebase emulators:start
     ```
   - Deploy security rules when ready:
     ```bash
     firebase deploy --only firestore:rules,storage:rules
     ```
