# Violation Review App: Design

Date: 2026-11-19. Status: draft, for the user's approval. Revised after a builder check, with the user's answers on demo footage, who builds, and the deadline.

The second half of the system. The review service of `2026-11-07-review-service-design.md` finds candidate violations in a video. This app receives camera videos, sends them to that service, shows each candidate to a supervisor who confirms or rejects it, looks the vehicle up in a simulated vehicle register, and issues a penalty decision ("quyết định xử phạt").

## 1. Intent

An academic project ("đồ án"). Lecturers will grade it from a live demo and from a written report on the system. The app must therefore:

- run the whole flow, from a video arriving to a printed decision, without breaking during the demo;
- look and behave like a real application, with a clean, explainable architecture;
- give the report what it needs: architecture, use cases, data model, state machines and the API, as diagrams (Section 13).

Everything is a demo. No real fines, no real personal data. The vehicle register and its owners are generated.

**Why the upload exists.** Uploading a video by hand stands in for a future recorder that films each camera in segments of 5 to 10 minutes and sends each segment automatically, and later for real-time processing. The app therefore receives videos through one intake API that a machine can call, and the upload page is only a simulator of that machine (Section 6.1).

## 2. Goals, non-goals, anti-goals

**Goals**

- Receive camera video segments, by a simulator page or a device with a key, and show each segment's processing state: waiting, processing with progress, done, or failed with the reason.
- Turn each candidate the service returns into a case "chờ duyệt" (pending), with its clip, three images, plate image, reason and warnings.
- Let the authority check and correct the plate, confirm or reject the case, look the owner up by the confirmed plate, and issue a decision that prints to PDF.
- Two roles, enforced by the API, not only hidden in the interface.
- An audit trail of every review act.
- Keep the evidence the app needs: the detection service deletes its job folders after 7 days.

**Non-goals for this version**

- Anything after the decision: notifying the owner, payment, appeals, cancelling a decision. The flow ends at the issued decision.
- The legal procedure of real "phạt nguội" (notice, the owner coming to the police station, a written record "biên bản" before the decision). The demo goes from a confirmed case straight to a decision, and the report says so.
- Driving-licence points. In "phạt nguội" the owner is not always the driver.
- Real-time streams and the real recorder. Only the intake API they will call, and a simulator.
- User management screens. Accounts are created by a script.
- Sending email or SMS. Owners' phone numbers and emails are stored and printed only.
- Changing the detection service, except one line of its deployment script (Section 10).

**Anti-goals: these would make it a failure, even if it runs**

- A demo that breaks in front of the lecturers.
- A decision page that could pass for a real document: every decision carries "BẢN DEMO – KHÔNG CÓ GIÁ TRỊ PHÁP LÝ".
- An officer reaching owner data or a decision by calling the API directly, because only the interface hid it.
- A plate stored as confirmed when only the OCR suggested it (`uncertain`) and no authority looked at it.
- Real plates of the test videos, or real-looking personal data, pushed to GitHub.

## 3. Decided by the user

| Topic | Decision |
|---|---|
| Purpose | Academic project, graded by lecturers from a demo and a written report |
| Frontend | A web app replaces the WPF app; the WPF app's five screens are the visual reference |
| Architecture | Approach B: a separate single-page frontend and a REST backend in Python (Section 4) |
| Input | Uploads simulate a future recorder of 5 to 10 minute segments per camera, then real time |
| Processing | Asynchronous: segments wait in a queue and are processed in turn |
| Roles | Two. The **authority** ("người có thẩm quyền") reviews, corrects plates, confirms or rejects, and issues decisions. The **officer** ("cán bộ cấp dưới") only views |
| Plate | The authority checks the plate in the clip, and corrects it, before the register is searched |
| Register | A local database of a few hundred generated vehicles plus the plates of the test videos |
| Owners | Generated, with name, address, phone number and email, all fake |
| Not found | A plate missing from the register is shown as "không tìm thấy chủ phương tiện"; no decision until the plate is corrected and found |
| End of flow | The issued decision, printable to PDF. No payment tracking |
| Demo footage | The existing test clips, re-sent whole as successive segments by the camera simulator (Section 10). No new camera file for now |
| Who builds | The user builds the backend (Parts 6, 7, 8 and 10) from step-by-step plans, as for the service. The user does not want to learn the frontend: the assistant builds the web app (Part 9) entirely |
| Deadline | Demo and report expected the week after 2026-11-19 |

## 4. Approaches considered

| | Approach | Trade-off |
|---|---|---|
| A | Server-rendered Python web app (FastAPI with Jinja2 templates) | One language and one codebase, least work; looks less like a modern application |
| **B** | **Single-page React app and a Python REST API** | **Clean separation that lecturers recognise, an app-like interface, an explicit API contract; about twice the work of A, and Node.js and TypeScript to learn** |
| C | C# web app (Blazor or ASP.NET), reusing the WPF app's models and SQL Server | Keeps the teammate's code; brings .NET into a Python project |

The WPF app itself was ruled out: it runs only on Windows, and the user works on Linux. Most of it is static layout with no working logic, so little is lost.

**Chosen: B**, because the work is graded and the polish of both the interface and the architecture counts. Its main cost, learning React and TypeScript, falls away: the assistant builds the web app. A side benefit: any other client, such as the WPF app, could later call the same API.

## 5. Architecture

```mermaid
flowchart LR
    subgraph Browser
        W[Web app<br/>React + Ant Design]
    end
    REC[Future recorder /<br/>camera simulator script]
    subgraph ai_server_2 [ai_server_2, Docker]
        N[nginx<br/>static files + /api proxy<br/>127.0.0.1:8060]
        API[review-api<br/>FastAPI]
        WK[review-worker<br/>background loop]
        DB[(PostgreSQL<br/>schemas: review, registry)]
        FS[(review storage<br/>segments, evidence)]
        TVD[tvd-service<br/>detection, GPU<br/>existing, unchanged]
    end
    W -- HTTPS via SSH tunnel --> N
    REC -- POST /api/segments + camera key --> N
    N --> API
    API --> DB
    API --> FS
    WK --> DB
    WK --> FS
    WK -- POST /jobs, GET /jobs/id, records, files --> TVD
```

| Component | Role | Technology (assistant's calls, Section 15) |
|---|---|---|
| `review-web` | The single-page app, in Vietnamese | React, TypeScript, Vite, Ant Design (with its `vi_VN` locale), TanStack Query, React Router |
| `nginx` | Serves the built app and proxies `/api` to `review-api`, so the browser sees one origin | nginx |
| `review-api` | REST API: login, intake, cases, review, register lookup, decisions, statistics | FastAPI, SQLAlchemy 2, Alembic, psycopg 3, httpx2 |
| `review-worker` | Sends received segments to the detection service, follows their jobs, imports the results | Same Python package as `review-api`, its own process |
| `review-db` | The app's data, and the simulated register in its own schema | PostgreSQL 16 |
| `tvd-service` | Finds candidates, as today | Existing container |

**Boundaries.**

- The app talks to the detection service only through its REST API, behind a `DetectionClient` interface. It never reads the service's folders and never imports the `tvd` package.
- The register is reached only through a `VehicleRegistry` interface. In the report it plays the role of an external national register; replacing it means writing one class.
- The detection service never confirms anything (its spec, Section 1). Every review act happens in this app.

## 6. Behaviour

### 6.1 Intake

`POST /api/segments` accepts a video with `camera_id` and `recorded_at` (the time of its first frame, ISO 8601 with time zone; the interface defaults to `+07:00`). Two callers:

- the **authority**, through the page "Giả lập camera" (camera simulator), logged in;
- a **device**, with the header `X-Camera-Key` matching the key in the app's settings. The camera simulator script (Section 10) uses this path, as the future recorder will.

The API checks the camera exists in the app and is configured in the detection service, streams the file to the app's storage with the same size limit as the service (4096 MB), records the segment as `received`, and returns `202` at once. It does not wait for the detection service: if that service is down, the segment simply waits.

### 6.2 Processing (the worker)

The worker loops every few seconds (configurable, default 5 s):

1. **Submit.** Each `received` segment is sent to `POST /jobs` of the detection service. On `202` it becomes `queued` with the job id. A refusal (`4xx`, for example a frame size that does not match the camera) makes it `failed` with the service's reason. A connection error leaves it `received`, to try again.
2. **Follow.** For each `queued` or `processing` segment, `GET /jobs/{id}`. The service's `running` becomes `processing`, with its `stage` and `frames_done / frames_total` as progress. The service's `failed` becomes `failed` with its `failure`.
3. **Import.** When the job is `done`, the segment becomes `importing`. The worker reads `GET /jobs/{id}/records`, downloads each record's clip, three images and plate image through `GET /jobs/{id}/files/{path}`, stores them under the case's folder, and creates one case per record. Then the segment is `done`, with its number of cases.

Import is idempotent: `event_id` is unique, so a worker restarted halfway skips what was imported and fetches the rest. A segment the service has already deleted (after 7 days) fails with that reason. One segment at a time is imported; the service already processes one job at a time.

```mermaid
stateDiagram-v2
    [*] --> received: POST /api/segments
    received --> queued: service accepted (202)
    received --> failed: service refused (4xx)
    queued --> processing: service job running
    processing --> importing: service job done
    queued --> failed: service job failed
    processing --> failed: service job failed
    importing --> done: evidence copied, cases created
    importing --> failed: results missing or deleted
    done --> [*]
    failed --> [*]
```

**Throughput, for the report.** The queue absorbs bursts, but not a sustained rate above the service's speed. A fixed camera costs about 2.2 s of processing per second of video (service settings, measured on ai_server_2), so one camera sending 10 minutes every 10 minutes already outruns one GPU. The report states this limit, with ways forward: a faster pipeline, more GPUs.

### 6.3 Review

```mermaid
stateDiagram-v2
    [*] --> pending: imported from the service
    pending --> rejected: authority rejects, with a reason
    pending --> approved: authority confirms the violation and the plate
    approved --> approved: plate corrected (logged), register searched again
    approved --> rejected: authority withdraws it, with a reason
    approved --> decided: authority issues the decision
    rejected --> [*]
    decided --> [*]
```

- **Pending.** The case page shows the clip, the three images (before, at and after the trigger), the plate image, the reason (`why`), the warnings (`needs_attention`, in Vietnamese, Section 8.3) and the OCR plate with its status.
- **Approve.** The authority enters the plate, prefilled with the OCR text when its status is `read`, and shown only as a suggestion when it is `uncertain`, and adds optional notes. The plate is required and normalised (Section 8.2). `plate_source` is `ocr` when the confirmed text equals an OCR text of status `read`, otherwise `reviewer`. A case whose plate cannot be read at all is rejected, since no decision can follow.
- **Reject.** A reason is required. Following `docs/event_schema.md`, the case keeps its event, reviewer, time and reason for audit, and its evidence files are deleted: the vehicle was cleared.
- **Withdraw.** An approved case without a decision can still be rejected, with a reason, for a case approved by mistake or a plate that is never found in the register. Without it such a case would stay approved for ever. The audit trail keeps both acts.
- **One decision per act.** A transition applies only from the expected state (`UPDATE … WHERE status = 'pending'`, or `IN ('pending', 'approved')` for a rejection). A second authority acting on the same case gets `409`.
- **Audit.** Every act writes a `case_events` row: who, when, what, and the data (plate before and after, reason, decision number).

### 6.4 Register lookup

After approval, the case page searches the register by the normalised confirmed plate:

- **Found:** the owner (name, date of birth, ID number, address, phone, email) and the vehicle (type, brand, model, colour). When the register's vehicle type differs from the detected class (`track.class_name`), a warning says so; the register's type decides the fine.
- **Not found:** "Không tìm thấy chủ phương tiện". The authority can correct the plate, which is logged, and search again. No decision can be issued.

Only the authority sees owner data, in the interface and in the API.

### 6.5 Decision

The authority opens the decision form from a found case. The form shows the fine rule for the violation and the vehicle's category, with the amount prefilled at the middle of the legal range and editable within it. On issue:

- the decision gets the number `<sequence>/QĐ-XPHC`, its sequence counted per year;
- it copies, at that moment, the issuer (name, title, unit), the owner, the vehicle, the violation (type, time, place, plate), the legal basis and the amount. Later changes to an account or to the register never change an issued decision;
- the case becomes `decided`. A decision is never edited or deleted.

The decision page is laid out as an A4 document and printed to PDF from the browser (a print stylesheet). It carries:

- the national heading and the issuing unit; the number and date;
- the legal bases (from configuration);
- the issuer; the person fined (the owner); the vehicle;
- the act, its time and place (the camera's location), and the evidence reference (case number, event id);
- the legal provision and the amount, in figures and in Vietnamese words;
- the mark "BẢN DEMO – KHÔNG CÓ GIÁ TRỊ PHÁP LÝ", visible on screen and in print.

**Fine rules** are configuration, not code: `violation_type`, vehicle category, legal provision, description, minimum, maximum. Starting values, from secondary sources on Decree 168/2024/NĐ-CP (in force from 2025-01-01), **to be checked by the team against the official text before the demo**:

| Violation | Category | Provision (to verify) | Range (to verify) |
|---|---|---|---|
| `red_light` | car (car, bus, truck) | Điều 6, khoản 9, điểm b | 18,000,000 to 20,000,000 VND |
| `red_light` | motorcycle | Điều 7, khoản 7, điểm c | 4,000,000 to 6,000,000 VND |
| `wrong_way` | car | Điều 6, khoản 9 | 18,000,000 to 20,000,000 VND |
| `wrong_way` | motorcycle | Điều 7, khoản 7 | 4,000,000 to 6,000,000 VND |

A detected `bicycle` has no plate and no rule: its case can only be rejected.

## 7. Roles and screens

| Screen | Officer | Authority |
|---|---|---|
| Đăng nhập (login) | yes | yes |
| Tổng quan (dashboard) | counts only | counts and decisions |
| Video (segments and their state) | yes | yes |
| Trường hợp vi phạm (cases list and detail) | view clip, images, plate, reason, state | plus review, plate correction, register lookup, decision |
| Quyết định xử phạt (decisions list and print page) | no | yes |
| Camera (configured cameras) | yes | yes |
| Giả lập camera (camera simulator) | no | yes |

```
┌───────────────┬──────────────────────────────────────────────────┐
│ TVD           │ Trường hợp #12 · Vượt đèn đỏ · Camera C          │
│               │ 19/11/2026 14:30:05 · Chờ duyệt                  │
│ Tổng quan     │ ┌───────────── clip ─────────────┐ ┌ biển số ┐   │
│ Video         │ │                                │ │ [image] │   │
│ Trường hợp ●  │ └────────────────────────────────┘ └─────────┘   │
│ Quyết định 🔒 │ [trước] [lúc vi phạm] [sau]                      │
│ Camera        │ Lý do: xe vượt vạch dừng khi đèn đỏ              │
│ Giả lập cam 🔒│ ⚠ Biển số chỉ là gợi ý                           │
│               │ Biển số: [30A12345     ]  Ghi chú: [__________]  │
│ Nguyễn Văn A  │                      [ Bác bỏ ]  [ Xác nhận ]    │
│ Trưởng phòng  │                                                  │
└───────────────┴──────────────────────────────────────────────────┘
```

- **Dashboard:** cases by state, by violation type and by camera; cases per day over the last 14 days; segments in progress; for the authority, decisions issued and their total amount. It replaces the WPF app's separate Reports screen; CSV export is dropped.
- **Video:** the segments, newest first, with camera, recording time, state, progress and number of cases; the list refreshes every few seconds while a segment is in progress. A segment's page plays the original video and lists its cases.
- **Cases:** filters by state, violation type, camera and date; the detail as sketched above.
- **Camera:** each camera's name, location, rules, motion type, frame size, and whether the detection service has it.
- **Simulator:** camera, recording time, file, with an upload progress bar, then a link to the new segment. Labelled as a simulator.

Accounts carry a full name, a title and a unit, which appear on decisions and in the sidebar.

## 8. Data

### 8.1 Model

PostgreSQL, one database, two schemas: `review` for the app, `registry` for the simulated register. Alembic migrations create both.

```mermaid
erDiagram
    users ||--o{ sessions : has
    users ||--o{ segments : "submitted (authority)"
    users ||--o{ case_events : acts
    users ||--o{ decisions : issues
    cameras ||--o{ segments : records
    segments ||--o{ cases : yields
    cases ||--o{ case_events : logs
    cases ||--o| decisions : "ends in"
    fine_rules ||--o{ decisions : applies
    owners ||--o{ vehicles : owns

    users { int id PK
        text username UK
        text password_hash
        text full_name
        text title
        text unit
        text role "authority | officer" }
    sessions { text token_hash PK
        int user_id FK
        timestamptz expires_at }
    cameras { text camera_id PK "same id as the service"
        text name
        text location
        bool active }
    segments { int id PK
        text camera_id FK
        timestamptz recorded_at
        text original_filename
        text video_path
        bigint size_bytes
        text submitted_via "web | device"
        int submitted_by FK "null for a device"
        text state
        text stage
        int frames_done
        int frames_total
        text service_job_id
        text failure
        int case_count
        timestamptz created_at
        timestamptz finished_at }
    cases { int id PK
        int segment_id FK
        text event_id UK
        text violation_type
        text vehicle_class
        timestamptz trigger_at
        timestamptz start_at
        timestamptz end_at
        text why
        jsonb needs_attention
        text signal_source
        text ocr_status
        text ocr_text
        float ocr_agreement
        text plate "confirmed, normalised"
        text plate_source "ocr | reviewer"
        text status
        int reviewer_id FK
        timestamptz reviewed_at
        text notes
        text reject_reason
        jsonb evidence "local paths"
        jsonb record "the service's full record" }
    case_events { int id PK
        int case_id FK
        int actor_id FK
        text kind
        jsonb data
        timestamptz at }
    fine_rules { int id PK
        text violation_type
        text vehicle_category "car | motorcycle"
        text provision
        text description
        bigint min_amount
        bigint max_amount }
    decisions { int id PK
        text number "recurs each year: year and sequence are unique"
        int year
        int sequence
        int case_id FK "unique"
        int issuer_id FK
        timestamptz issued_at
        jsonb issuer
        jsonb owner
        jsonb vehicle
        jsonb violation
        int fine_rule_id FK
        text provision
        bigint amount }
    owners { int id PK
        text full_name
        date date_of_birth
        text id_number "12 digits, fake"
        text address
        text phone
        text email }
    vehicles { int id PK
        text plate UK "normalised"
        text plate_display
        text vehicle_type "car | bus | truck | motorcycle"
        text brand
        text model
        text color
        int owner_id FK }
```

`owners` and `vehicles` live in the `registry` schema; everything else in `review`. The `record` column keeps the service's whole record, with its settings, models and versions, so a decision can be traced to the code and configuration that found it.

### 8.2 Plates

The OCR returns characters without separators (for example `30A12345`). A plate is normalised by upper-casing and keeping only `A–Z` and `0–9`; lookups compare normalised plates. The register also keeps a display form (`30A-123.45`). Validation is loose, 5 to 12 characters after normalisation, because the test videos may hold plates that are not Vietnamese; the interface warns when a plate does not match the Vietnamese patterns.

### 8.3 Warnings shown to the reviewer

| Flag | Vietnamese label |
|---|---|
| `simulated_signal` | Đèn tín hiệu là hình mô phỏng trên video |
| `entry_estimated` | Thời điểm vượt vạch được ước lượng (xe bị che) |
| `entry_not_seen` | Không thấy lúc xe bắt đầu vượt vạch |
| `plate_uncertain` | Biển số chỉ là gợi ý, cần kiểm tra |
| `plate_unreadable`, `plate_not_found`, `plate_not_attempted` | Không có biển số đọc được |

### 8.4 Generated data

- **Register:** a script generates a few hundred owners and vehicles, reproducibly (fixed seed), with Vietnamese names and addresses (Faker, `vi_VN`), 12-digit ID numbers, mobile numbers, emails on `example.com` (a domain reserved for examples, so no real person is ever addressed), and about 70% motorcycles. It also adds the plates of the test videos from a local file, `review/local/test_plates.csv`, which is git-ignored: those plates are real.
- **Accounts:** a script creates them from a git-ignored local file: at least one authority and one officer. Passwords never enter git.
- **Cameras:** `review/config/cameras.yaml` gives each camera's id (the same as the service's), display name and a fictitious location, which appears on decisions.
- **Fine rules and legal bases:** `review/config/fine_rules.yaml`, Section 6.5.

### 8.5 Storage

The app's own volume, separate from the service's:

- `segments/<segment id>/<original file name>`: the original video, kept (the service deletes its copy after 7 days);
- `cases/<case id>/`: `clip.mp4`, `before.jpg`, `entry.jpg`, `after.jpg` (or the hidden-entry roles of the schema), `plate.png`.

Files are served only through the API, after the session and role are checked, with HTTP range requests so the browser can seek in a video. The clips are H.264 with `faststart`, which browsers play directly.

## 9. API

Prefix `/api`. JSON, except uploads and files. Errors are `{"detail": "..."}`. FastAPI publishes the OpenAPI description, from which the web app generates its TypeScript types.

| Method | Path | Who | Does |
|---|---|---|---|
| POST | `/auth/login` | anyone | Username and password; sets the session cookie |
| POST | `/auth/logout` | logged in | Ends the session |
| GET | `/auth/me` | logged in | The account: name, title, unit, role |
| GET | `/cameras` | logged in | Cameras, with whether the detection service has them |
| POST | `/segments` | authority, or device key | Upload a segment (Section 6.1); `202` |
| GET | `/segments` | logged in | Segments, filterable by camera and state |
| GET | `/segments/{id}` | logged in | One segment, with progress and its cases |
| GET | `/segments/{id}/video` | logged in | The original video |
| GET | `/cases` | logged in | Cases, filterable by state, type, camera and date, paginated |
| GET | `/cases/{id}` | logged in | One case; owner fields only for the authority |
| GET | `/cases/{id}/files/{name}` | logged in | One evidence file |
| POST | `/cases/{id}/approve` | authority | `{plate, notes}`; `409` unless pending |
| POST | `/cases/{id}/reject` | authority | `{reason}`; `409` once rejected or decided |
| PUT | `/cases/{id}/plate` | authority | `{plate}`; only while approved |
| GET | `/cases/{id}/owner` | authority | Register lookup: found, with owner and vehicle, or not found |
| GET | `/cases/{id}/events` | logged in | The case's audit trail |
| GET | `/fine-rules` | authority | The fine rules |
| POST | `/cases/{id}/decision` | authority | `{amount}`; `409` unless approved and found; `422` outside the range |
| GET | `/decisions` | authority | Decisions, newest first |
| GET | `/decisions/{id}` | authority | One decision, everything the print page needs |
| GET | `/stats` | logged in | Dashboard figures; decision figures only for the authority |
| GET | `/health` | anyone | The API, the database, and whether the detection service answers |

**Sessions.** A random token in an `HttpOnly`, `SameSite=Strict` cookie, stored hashed in `sessions`, valid 8 hours. Passwords hashed with Argon2. The browser only ever talks to one origin, through nginx, so there is no cross-origin setup.

**Roles** are checked by a dependency on every route. A test checks every route against both roles and no session (Section 11).

## 10. Deployment and demo

- **Images.** `review-api` and `review-worker` share one Python image (no GPU). `review-web` is nginx with the built app and the proxy configuration.
- **Compose.** `review/deploy/compose.yaml` runs nginx, the API, the worker and PostgreSQL, with volumes for the database and the storage. Settings and secrets come from an `.env` file that is git-ignored, with a committed `.env.example`.
- **Reaching the detection service.** It stays a container managed by `scripts/deploy.sh`. That script also attaches it to a Docker network, `tvd-net`, which the compose project joins, so the worker calls `http://tvd-service:8040` and the service's port stays private.
- **Access.** nginx publishes `127.0.0.1:8060` on ai_server_2 (8050 is taken there by another service). The demo machine opens an SSH tunnel (`ssh -L 8060:127.0.0.1:8060 …`) and browses `http://localhost:8060`.
- **Camera simulator script.** `review/tools/camera_simulator.py` takes a camera id and one of its existing clips, and sends that whole clip to `POST /api/segments` with the device key, again every given interval, with `recorded_at` moved forward by the interval each time. It shows the automatic intake in the demo. It does not cut a video into pieces, because the existing cameras cannot take pieces:
  - `traffic_video_modified` and `video-test` are moving cameras whose geometry is measured on one frame of the whole clip (frames 357 and 450). A shorter piece is refused, and a piece starting elsewhere would be aligned to the wrong image;
  - `rlr_occasions-C` is one 7 s view cut from a compilation of different views.
  Each job has its own id, and the service puts that id in every `event_id`, so a clip sent twice gives new cases, not duplicates. The same violations appear in each round; the demo says so.
- **Offline demo mode.** The VPN to ai_server_2 is unreliable. A second `DetectionClient`, the recorded client, replays saved results: a command exports a finished service job (its records and files) into a recordings folder, and the recorded client matches an uploaded video to a recording by its SHA-256 and replays its progress over a short time. With it, the whole app runs on a laptop with Docker and no GPU. Built in Part 7, with the HTTP client, because the tests need it too.
- **Demo preparation.** The three test clips, which take from seconds (`rlr_occasions-C`) to about 2 minutes (`traffic_video_modified`) to process, by the Part 4 measurements. And a database already holding a few processed segments in every state, in case the shared GPU is busy.
- **New cameras, later.** The service copies `configs/` into its image when it is built, so a new camera, for example one long fixed view to cut into real 5 to 10 minute segments, means a new camera file with its geometry and a rebuild, or mounting `configs/cameras` from outside. Not in this version.

## 11. Testing

Following the project's rule, tests run on ai_server_2, then results come back to the local copy.

- **API:** pytest against a PostgreSQL test database in Docker, with a fake `DetectionClient` and `VehicleRegistry` where useful.
  - every route against officer, authority and no session;
  - the state transitions of segments and cases, including `409` on a second act;
  - the import: idempotent after a restart, a refused upload, a failed job, a deleted job folder;
  - plate normalisation, the fine range, decision numbering per year, the amount in Vietnamese words;
  - evidence deleted on rejection; owner data absent from officers' answers.
- **Web:** Vitest and React Testing Library for the role-dependent menu and actions, the approve form, and the decision page's content. They run on ai_server_2 too, with Node 24 from the conda environment `envs/web` (the server's own Node is 12).
- **End to end (optional, Section 12):** one Playwright test of the demo flow (upload, wait, approve with a corrected plate, lookup, decide, open the print page) against the compose stack with the recorded client.

## 12. Parts

Like the service, the work is split into parts, each ending with working, tested software, each with a plan in `docs/superpowers/plans/`. The numbering continues the service's five parts.

- **Backend, Parts 6, 7, 8 and 10:** built by the user, in order, from step-by-step plans with the full code of every step, the command to run and the output to expect.
- **The contract, first:** before either side starts, the assistant writes the API of Section 9 out in full, every request and response with its fields and types, as `review/contract/openapi.yaml`. The backend's plans implement it; the web app generates its TypeScript types from it.
- **Web app, Part 9:** built by the assistant, directly, with tests, in the folder `frontend/` (the user's choice, 2026-11-19). It starts **at once, in parallel with the backend from Part 6**. Its first stage is a static interface: every page works against an in-memory implementation of the `ReviewApi` interface (`frontend/src/api/fixture/`), with fictitious people, plates and a synthetic clip, and keeps the contract's rules the pages depend on (roles, states, `409`, `422`). The second stage adds the HTTP implementation of the same interface, tested against mocked answers of the contract (Mock Service Worker), and switches to it as the real routes exist. The web image and its nginx configuration belong to Part 9; Part 10 puts them in the compose project.
- **Joining them:** a check compares the OpenAPI document that FastAPI generates with the contract's paths and fields, so a difference shows before the demo, not during it.

| Part | Builds |
|---|---|
| 6. API foundations | The `review/api` package and its settings, PostgreSQL, the models and Alembic migrations, accounts, sessions, roles, the accounts script, `/auth`, `/health` |
| 7. Intake and processing | Cameras, `DetectionClient` (HTTP, fake, and the recorded client with its export command), `POST /segments` with both callers, the worker (submit, follow, import), segment routes, evidence files |
| 8. Review, register and decisions | Case routes, approve, reject and plate correction, the audit trail, the register schema and its generator, `VehicleRegistry`, lookup, fine rules, decisions, statistics |
| 9. The web app | `frontend/`: login, layout, dashboard, segments, cases and review, decisions and the print page, cameras, simulator |
| 10. Deployment and demo | Images, compose, nginx, the `tvd-net` network, the camera simulator script, offline mode on a laptop, the demo database, a demo runbook, the end-to-end test |

**Priorities, for a demo next week.** Four backend parts in a week is tight. What the demo cannot do without comes first; the rest is built only if time is left, and the report can list it as future work.

| Must have | Optional |
|---|---|
| Login and both roles, enforced by the API | Dashboard charts beyond the counts |
| Simulator page, segment states | The camera simulator script (the API path for devices stays) |
| Case review, plate correction, withdrawal | The Playwright end-to-end test |
| Register lookup, decision, print page | The audit trail's page in the interface (the rows are still written) |
| Offline demo mode and the demo database | The camera screen's details beyond name, location and rules |
| Compose deployment on ai_server_2 | |

## 13. For the report

This document provides, ready to adapt:

| Report section | Source here |
|---|---|
| System architecture | Section 5 diagram and table |
| Use cases and roles | Section 7 table (and a use-case diagram drawn from it) |
| Main flow | Sections 6.1 to 6.5; a sequence diagram follows |
| Data model | Section 8.1 diagram |
| State machines | Sections 6.2 and 6.3 diagrams |
| API | Section 9 table, and the generated OpenAPI page |
| Limits and future work | Section 6.2 (throughput), segment boundaries (below), Section 2 non-goals |

```mermaid
sequenceDiagram
    actor A as Authority
    participant W as Web app
    participant API as review-api
    participant WK as review-worker
    participant S as tvd-service
    participant R as Register
    A->>W: upload segment (simulator)
    W->>API: POST /api/segments
    API-->>W: 202, segment received
    WK->>S: POST /jobs
    S-->>WK: 202, job queued
    loop every 5 s
        WK->>S: GET /jobs/{id}
        W->>API: GET /api/segments/{id}
    end
    WK->>S: GET records and files
    WK->>API: (database) cases pending
    A->>W: open case, correct plate, confirm
    W->>API: POST /api/cases/{id}/approve
    W->>API: GET /api/cases/{id}/owner
    API->>R: find(plate)
    R-->>API: owner and vehicle
    A->>W: issue decision
    W->>API: POST /api/cases/{id}/decision
    API-->>W: decision number
    A->>W: print to PDF
```

**Segment boundaries, a limit to state.** A vehicle crossing the line just as one segment ends and the next begins can be cut in two and missed. The service merges duplicates only within one video. A real recorder should overlap segments by a few seconds, and the app would then need to merge the same violation found in two segments.

## 14. What the builder must not change

- The detection service's code and API. Only `scripts/deploy.sh` gains the network attachment.
- The roles and their rights in Section 7, enforced in the API.
- The order: plate confirmed before the register is searched; no decision without a found owner.
- Issued decisions copy their data and are never edited.

## 15. Calls made by the assistant

- Stack: React, TypeScript, Vite, Ant Design, TanStack Query on the web; FastAPI, SQLAlchemy 2, Alembic, psycopg 3, httpx2 on the API; PostgreSQL 16.
- One repository: `review/api`, `frontend/` (the web app), `review/deploy`, `review/config`, `review/tools`; `review/local` git-ignored. The API package has its own `pyproject.toml` and never imports `tvd`.
- The worker is a separate process from the API.
- The API keeps uploads and evidence in its own storage; the worker, not the upload request, sends segments to the detection service.
- Device intake by one shared key for now; one key per camera is future work.
- Server-side sessions in a cookie rather than JWT.
- Evidence deleted when a case is rejected, as `docs/event_schema.md` says.
- An approved case without a decision can be withdrawn (rejected), so no case is stuck when its owner is never found.
- The recorded client built in Part 7 rather than last, and the priorities of Section 12, because of the deadline and the unreliable VPN.
- A detailed API contract (`review/contract/openapi.yaml`) written before any code, then the web app built in parallel with the backend from Part 6, against mocked answers of that contract, so the deadline does not wait on the backend.
- The amount prefilled at the middle of the legal range, editable within it.
- Printing to PDF from the browser, not generating PDFs on the server.
- The register in its own schema of the same PostgreSQL, behind `VehicleRegistry`.
- Port 8060 for nginx, behind an SSH tunnel (8050 is taken on ai_server_2).
- The offline demo mode with recorded results.
- The interface in Vietnamese; code, comments and documents in English.

## 16. Left to the builder

- Module layout inside `review/api` and `frontend/`.
- Exact column types, indexes and constraint names, within Section 8.1.
- Polling intervals, page sizes, the chart library, within the dashboard's content.
- The visual detail of each screen, following the WPF app's colours and layout.
- How progress is shown during `importing`.
- Retention of original videos in the app's storage: none for the demo.
