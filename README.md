# DeadlineMate AI

**AI-Powered Academic Deadline Detection and Management System**

DeadlineMate AI is an Android-first student productivity platform that automatically discovers academic deadlines (assignments, exams, lab records, projects, seminars, presentations, and fee payments) from fragmented student channels—**Gmail**, **Google Classroom**, **WhatsApp Share Intents**, **PDFs**, and **images/screenshots**—validates them deterministically, prevents cross-source duplicates, schedules smart reminders, and provides a database-grounded conversational AI Student Assistant.

> **Workspace Note:** Stored under `deadlinemate_ai/` so the existing `PrepPilot` project at the repository root remains untouched.

---

## 1. Architecture Diagram

```mermaid
flowchart LR
    subgraph Mobile["Android Mobile App (Flutter + Material 3)"]
        UI["11 Feature Screens + Bottom Nav"]
        Share["Android Share Intent + File Picker"]
        MLKit["On-Device Google ML Kit OCR"]
        LocalDB["Offline SQLite Cache (sqflite)"]
        Notif["flutter_local_notifications"]
    end

    subgraph Backend["FastAPI Backend (Python 3.10+)"]
        API["REST API Routes (/api/v1/*)"]
        DocSvc["DocumentService (PyMuPDF + OCR)"]
        GmailSvc["GmailService (OAuth 2.0 Read-Only)"]
        ClassSvc["ClassroomService (OAuth 2.0 Read-Only)"]
        ExtractSvc["ExtractionService (Confidence Calibration + Date Parser)"]
        Gemini["GeminiService (gemini-2.5-flash Structured JSON)"]
        DupSvc["DuplicateService (Source ID + Title/Subject/Date)"]
        NotifSvc["NotificationService (3d / 1d / 0d / Overdue)"]
        AssistSvc["AssistantService (DB-Grounded NL Replies)"]
        Repo["Abstract Repository Layer -> SQLite (Migrations 001-002)"]
    end

    Share --> MLKit
    Share --> API
    MLKit --> API
    UI <--> LocalDB
    UI <--> API
    API --> DocSvc --> ExtractSvc
    API --> GmailSvc --> ExtractSvc
    API --> ClassSvc --> DupSvc
    ExtractSvc <--> Gemini
    ExtractSvc --> DupSvc --> Repo
    API --> NotifSvc --> Repo
    API --> AssistSvc --> Repo
    AssistSvc <--> Gemini
    NotifSvc --> Notif
```

---

## 2. Technology Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Mobile Frontend** | Flutter, Dart, Material 3, `provider` | Android-first responsive UI, light/dark themes, state management |
| **Mobile Persistence** | `sqflite`, `shared_preferences` | Offline task cache and user preferences |
| **Mobile Device APIs** | `receive_sharing_intent`, `google_mlkit_text_recognition`, `flutter_local_notifications`, `file_picker` | Share receiver, on-device OCR, local reminders |
| **Backend API** | Python 3.10, FastAPI, Pydantic v2 | REST APIs, strict request/response validation |
| **Database** | SQLite (WAL mode + versioned migrations + repository ABCs) | Local relational storage ready for future cloud sync |
| **AI Engine** | Google Gemini API (`google-genai`, `gemini-2.5-flash`) | Structured JSON extraction & DB-grounded assistant responses |
| **Document Processing** | PyMuPDF (`fitz`), Pillow, Gemini Vision / ML Kit | Multi-page PDF parsing and image OCR |
| **Google Integrations** | `google-api-python-client`, `google-auth-oauthlib` | Gmail & Google Classroom OAuth 2.0 sync |
| **Testing** | `pytest`, FastAPI `TestClient`, 100-sample benchmark | Unit, integration, and quantitative extraction evaluation |

---

## 3. Project Folder Structure

```text
deadlinemate_ai/
├── .github/workflows/
│   └── build_android_apk.yml        # CI workflow to build release APK
├── README.md
├── backend/
│   ├── .env.example
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py                  # FastAPI lifespan + router registration
│   │   ├── config.py                # Pydantic Settings (env-based secrets & thresholds)
│   │   ├── api/
│   │   │   ├── dependencies.py
│   │   │   └── routes/              # health, tasks, dashboard, users, ai, documents, gmail, classroom, assistant, notifications
│   │   ├── database/
│   │   │   ├── connection.py        # SQLite WAL connection manager
│   │   │   ├── migrations.py        # Migrations 001 (core tables) & 002 (extraction_reviews)
│   │   │   └── repository.py        # Storage-agnostic ABCs + SQLite implementations
│   │   ├── models/                  # TaskEntity, ExtractionReviewEntity, UserEntity, IntegrationEntity, NotificationEntity, ProcessedSourceEntity
│   │   ├── schemas/                 # Task & AI extraction Pydantic schemas
│   │   ├── services/                # task, gemini, extraction, document, duplicate, gmail, classroom, notification, assistant
│   │   └── utils/                   # date_parser (contextual/relative), validators, logging_config
│   └── tests/
│       ├── conftest.py
│       ├── test_database.py
│       ├── test_tasks_api.py
│       ├── test_ai_extraction.py
│       ├── test_phases_3_to_6.py
│       ├── test_benchmark.py
│       ├── evaluate_benchmark.py
│       └── dataset/
│           ├── generate_dataset.py
│           └── academic_announcements_100.json
└── mobile/
    ├── pubspec.yaml
    ├── analysis_options.yaml
    ├── android/app/src/main/AndroidManifest.xml
    ├── lib/
    │   ├── main.dart
    │   ├── core/                    # constants, theme, utils, api_client, local_storage, share_intent_service, notification_service
    │   ├── models/                  # task_model, dashboard_summary, user_profile, extraction_models
    │   ├── features/                # onboarding, dashboard, tasks, ai_assistant, integrations, notifications, settings
    │   └── shared/widgets/          # app_shell, task_card, priority_badge, status_chip, summary_stat_card
    └── test/task_model_test.dart
```

---

## 4. Core Modules & Engineering Decisions

### Confidence-Based AI Extraction (`ExtractionService`)
Raw LLM confidence scores are never trusted blindly. Every extracted candidate passes deterministic validation in `app/services/extraction_service.py`:
1. **Missing or Ambiguous Deadline Cap:** If a deadline is missing or ambiguous (e.g., `"before Monday"`, `"next week"`, `"soon"`), `deadline` remains `null` (never invented) and confidence is capped at `<= 0.50` (**Low** tier).
2. **Past Date Penalty:** Dates preceding the announcement timestamp are penalized (`-0.35`, capped `<= 0.65`) so casual/historical mentions are flagged for verification.
3. **Configurable Threshold Routing:**
   - **High (`>= 0.85`):** Auto-saved directly to SQLite `tasks` and scheduled for notifications.
   - **Medium (`0.55 – 0.84`):** Saved to `extraction_reviews` for user confirmation/editing in the **AI Extraction & Review** screen.
   - **Low (`< 0.55`):** Saved to `extraction_reviews` as `needs_deadline_input` prompting the student to supply missing details.

### Duplicate Detection & Manual Merge (`DuplicateService`)
- Tracks external IDs + SHA-256 content fingerprints in `processed_sources`.
- Compares normalized subjects (with CS aliases like `DBMS` ↔ `Database Management Systems`), normalized title similarity (`Jaccard + SequenceMatcher`), and deadline proximity (`<= 48h`).
- **Safety Guard:** Distinct numbered assignments (e.g., `DSA Assignment 1` vs `DSA Assignment 2`) and deadlines `> 7 days` apart are never merged. Uncertain matches are surfaced for manual merge via `POST /api/v1/tasks/merge`.

### Security & Privacy
- API keys (`GEMINI_API_KEY`) and Google OAuth credentials (`GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`) are loaded exclusively from environment variables (`.env` excluded from git).
- Minimum read-only Google OAuth scopes:
  - `https://www.googleapis.com/auth/gmail.readonly`
  - `https://www.googleapis.com/auth/classroom.courses.readonly`
  - `https://www.googleapis.com/auth/classroom.coursework.me.readonly`
- OAuth tokens are stored outside source control in `backend/data/tokens/` and deleted immediately upon disconnect.
- Untrusted email/document text is enclosed in `<untrusted_announcement>` tags with explicit prompt-injection resistance rules.
- Note on Google OAuth verification: unverified personal/dev apps require adding your student email as an authorized **Test User** in Google Cloud Console OAuth consent screen.

### Android Notification Limitations
- `LocalNotificationService` uses `flutter_local_notifications` with `AndroidScheduleMode.inexactAllowWhileIdle` by default so reminders do not crash on Android 12+ devices where `SCHEDULE_EXACT_ALARM` may be denied.
- Aggressive OEM battery optimization (Doze/App Standby on MIUI, ColorOS, OneUI, etc.) may delay background notifications unless the user excludes DeadlineMate AI from battery restrictions in Android Settings.

---

## 5. Evaluation Results (100-Announcement Benchmark)

Measured locally via `.\.venv\Scripts\python.exe -m tests.evaluate_benchmark` using the deterministic offline extraction + duplicate detection pipeline on `tests/dataset/academic_announcements_100.json` (100 academic announcements + 20 cross-source/near-miss duplicate pairs):

| Metric | Measured Result |
| :--- | :--- |
| **Task Extraction Precision** | **96.97%** (`96 TP / 3 FP`) |
| **Task Extraction Recall** | **91.43%** (`96 TP / 9 FN`) |
| **Deadline Extraction Accuracy** | **91.67%** (`88 / 96` matched tasks) |
| **Duplicate Detection Precision** | **100.00%** (0 false merges on numbered assignments) |
| **Duplicate Detection Recall** | **91.67%** |
| **Duplicate Detection Accuracy** | **95.00%** (`20` pairs) |
| **Processing Speed** | **69.53 ms total** (`0.695 ms` / announcement) |

---

## 6. Setup & Execution

### Backend Setup

```powershell
cd backend
copy .env.example .env
# Edit .env and add GEMINI_API_KEY (and optional Google OAuth credentials)

python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Run automated tests and the 100-announcement benchmark:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m tests.evaluate_benchmark
```

### Android / Flutter Build & APK

- **Important:** Flutter/Android SDK are not pre-installed on the development PC where this repository was created.
- To build the APK on a machine with Flutter `>=3.24.0` and Android SDK:

```bash
cd mobile
flutter create --platforms=android --org com.deadlinemate.ai --project-name deadlinemate_ai .
flutter pub get
flutter analyze
flutter test
flutter build apk --release
```

- Or trigger the included GitHub Actions workflow [build_android_apk.yml](.github/workflows/build_android_apk.yml) to compile and download `deadlinemate-ai-release-apk` automatically.
