# 🚀 AI-Enhanced Centralized HTTP Log Observability Platform

[![Python 3.10+](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Elasticsearch 9.5](https://img.shields.io/badge/Elasticsearch-9.5.3-005571?style=flat&logo=elasticsearch&logoColor=white)](https://www.elastic.co/)
[![Kibana 9.5](https://img.shields.io/badge/Kibana-9.5.3-E5007E?style=flat&logo=kibana&logoColor=white)](https://www.elastic.co/kibana)
[![Redis](https://img.shields.io/badge/Redis-7.4--alpine-DC382D?style=flat&logo=redis&logoColor=white)](https://redis.io/)
[![OpenRouter AI](https://img.shields.io/badge/AI%20Copilot-OpenRouter%20API-6366F1?style=flat&logo=openai&logoColor=white)](https://openrouter.ai/)
[![Vite](https://img.shields.io/badge/Frontend-Vite%20SPA-646CFF?style=flat&logo=vite&logoColor=white)](https://vitejs.dev/)
[![Docker](https://img.shields.io/badge/Docker%20Compose-Orchestrated-2496ED?style=flat&logo=docker&logoColor=white)](https://www.docker.com/)

Platform pemantauan dan observabilitas log web/aplikasi HTTP terpusat berbasis **ELK Stack (Elasticsearch 9, Logstash, Kibana)** dengan buffer antrean **Redis**, backend **FastAPI**, agen **AI SRE Copilot via OpenRouter API**, serta rangkaian worker otomatis untuk **Deteksi Insiden HTTP**, **Notifikasi Telegram Real-Time**, dan **Laporan Eksekutif Berkala (disertai screenshot dashboard Kibana via Playwright)**.

---

## 🏛️ Arsitektur Sistem

```mermaid
flowchart TD
    subgraph Layer1["1. Ingestion & Message Broker Layer"]
        G1["HTTP Access Log Generator / Web Server\n(generators/generator-http)"] --> AppLog[("Local File\nlogs/application.log")]
        AppLog --> FB["Filebeat 9.5 (Docker)\nHarvests /logs/*.log"]
        FB --> Redis[("Redis 7.4 (Docker)\nkey: logs (List Buffer)")]
        Redis --> LS["Logstash 9.5 Pipeline\nHTTP Access & Error Grok Parser"]
        LS --> ES[("Elasticsearch 9.5 Cluster\nIndex: app-logs-%{+YYYY.MM.dd}")]
    end

    subgraph Layer2["2. Observability Backend & AI Copilot Layer"]
        ES --> Tools["Controlled HTTP Observability Tools\n- get_log_summary (2xx-5xx, Tech/Biz 4xx)\n- search_logs\n- slow_requests (response_time)\n- top_error_paths (request_path)\n- error_peak_hours"]
        Tools --> Validator["Timezone Normalizer (WIB / UTC+7)\nresolve_search_index()"]
        Validator --> FastApi["FastAPI REST Core (Port 8000)\nbackend/app/main.py"]
        FastApi --> Orchestrator["AI SRE Copilot Orchestrator\nbackend/app/ai/orchestrator.py"]
        Orchestrator --> OpenRouter["OpenRouter LLM API\n(Configurable Model via .env)"]
        FastApi --> ReportBuilder["Shared Deterministic Report Builder\nbackend/app/services/report_builder.py"]
    end

    subgraph Layer3["3. Autonomous Automation & Worker Layer"]
        ES --> IncWorker["Incident Worker (Every 60s)\nincident-worker/worker.py\n- 5-Min Sliding Window Aggregation\n- 5xx/4xx Rate, Repeated Endpoint, P95 Latency, Stale Log"]
        IncWorker --> SQLiteInc[("SQLite State Store\nincident-worker/data/incidents.sqlite3")]

        SQLiteInc --> NotifWorker["Notification Worker (Every 10s)\nnotification-worker/worker.py\n- Exponential Backoff Retry\n- RETRY / UNCERTAIN / FAILED_FINAL"]
        NotifWorker --> TG["Telegram Channel / Bot\nReal-time OPEN & RESOLVED Alerts"]

        ReportBuilder --> RepWorker["Report Worker (Hourly Cron)\nreport-worker/worker.py\n- Automated Playwright Screenshot\n- Executive Telegram Summary"]
        RepWorker --> TG
    end

    subgraph Layer4["4. User Workspace & Presentation Layer"]
        ES --> Kibana["Kibana 9.5 (Port 5601)\nHTTP Dashboards & Discover"]
        FastApi --> WebUI["Vite SPA Workspace (Port 5173)\nworkspace/src\n- Embedded Kibana Iframe\n- HTTP Monitoring Report Viewer\n- Floating AI Copilot Widget with Quick Prompts"]
        Kibana -.-> WebUI
    end
```

---

## 📂 Struktur Repositori

```text
elk-stack/
├── docker-compose.yml              # Definisi Cluster Docker: Elasticsearch, Kibana, Redis, Logstash, Filebeat
├── verify_phase5_e2e.py            # Automated End-to-End System Smoke Test (7/7 Test Suites)
├── logs/                           # Folder shared volume penyimpanan file log (/logs/application.log)
│
├── backend/                        # FastAPI REST API & AI Copilot Core
│   ├── app/
│   │   ├── ai/                     # AI Orchestrator, HTTP SRE System Prompt, OpenAPI Tool Definitions & Executor
│   │   ├── api/                    # REST Router: /api/reports/generate
│   │   ├── services/               # Shared Report Builder & OpenRouter LLM Client
│   │   ├── tools/                  # Controlled ES Query Tools (summary, search, slow_requests, peak_hours, validators)
│   │   ├── config.py               # Pydantic Settings (OpenRouter API Key, Index Allowlist, Timeouts)
│   │   ├── es_client.py            # Singleton Elasticsearch Client Connection
│   │   └── main.py                 # FastAPI Application Entrypoint
│   ├── requirements.txt            # Dependensi Python Backend
│   └── .env                        # Konfigurasi Backend & OpenRouter API Key
│
├── incident-worker/                # Engine Deteksi Anomali & Manajemen Insiden HTTP
│   ├── data/incidents.sqlite3      # Database SQLite Penyimpan Insiden & Event OPEN/RESOLVED
│   ├── endpoint_detector.py        # Detektor Endpoint HTTP Error Berulang (request_path.keyword)
│   ├── latency_detector.py         # Detektor Degradasi Latensi P95 (response_time > 4000 ms)
│   ├── stale_detector.py           # Heartbeat Detector: Mendeteksi aliran log berhenti (Silent Outage)
│   ├── incident_store.py           # State Machine Insiden & Konfirmasi Normal Berurutan
│   ├── rules.py                    # Definisi & Evaluator Rule HTTP
│   ├── worker.py                   # Continuous Polling Loop (Default: setiap 60 detik)
│   └── .env                        # Ambang Batas (Threshold) Evaluasi Insiden
│
├── notification-worker/            # Worker Notifikasi Alert Telegram
│   ├── state/notifications.sqlite3 # Database SQLite pencatat status pengiriman (SENT, RETRY, UNCERTAIN)
│   ├── telegram_client.py          # HTTP Client Telegram Bot API (GET/POST)
│   ├── worker.py                   # Worker pengirim notifikasi dengan Exponential Backoff & Flag --retry-uncertain
│   └── .env                        # Telegram Bot Token & Chat ID
│
├── report-worker/                  # Worker Laporan Kesehatan Sistem Berkala
│   ├── state/reports.sqlite3       # Database SQLite tracking riwayat laporan berkala
│   ├── scheduler.py                # Perhitungan periode 1 jam kalender selesai
│   ├── screenshot.py               # Headless Playwright/Chromium untuk screenshot otomatis Dashboard Kibana
│   ├── telegram_sender.py          # Formatter Laporan Eksekutif & Pengirim Gambar ke Telegram
│   ├── worker.py                   # Worker laporan otomatis per jam
│   └── .env                        # Konfigurasi URL Kibana & Telegram
│
├── workspace/                      # Frontend SPA (Vite + Vanilla JS)
│   ├── src/
│   │   ├── floating-ai/            # Komponen Floating Chat AI Copilot & Quick Suggestion Action Pills
│   │   ├── main.js                 # Workspace Controller, Report Generator & Export (.txt / .json)
│   │   └── style.css               # Styling UI Workspace
│   ├── index.html                  # Container Iframe Kibana & Floating Panels
│   └── package.json                # Script Vite & Frontend Manifest
│
├── generators/
│   └── generator-http/             # Generator Log Akses HTTP Apache/Nginx (2xx–5xx & Latency Control)
│       ├── log_generator.py        # Simulator trafik normal, 4xx-spike, 5xx-spike, slow-response, mixed
│       ├── generator_endPoint.py   # Generator custom endpoint & status HTTP
│       └── generator_endpoint_rt.py# Generator custom endpoint, status & response time
│
├── logstash/pipeline/logstash.conf # Pipeline Logstash: Redis Input, HTTP Access/Error Grok, Date Parse, ES Output
└── filebeat/filebeat.yml           # Konfigurasi Filestream Ingestion Filebeat -> Redis
```

---

## 🌟 Fitur Utama Platform

### 1. Observabilitas HTTP Access Log Terstruktur
Setiap baris log web HTTP di-parsing oleh Logstash ke field terstruktur di Elasticsearch:
- `ip_addr`, `http_method`, `request_path`, `http_version`, `status_code` (`2xx`–`5xx`), `request_size`, `referrer`, `user_agent`, `response_time` (ms), dan `@timestamp`.
- Klasifikasi error operasional membedakan **Technical 4xx** (`400, 404, 405, 408, 416, 429`), **Business 4xx** (`401, 403, 422`), **Unclassified 4xx**, dan **Server 5xx** (`500–599`).

### 2. Timezone-Aware Index Resolution (WIB / UTC+7 Alignment)
Logstash mempartisi index harian berdasarkan waktu UTC (`app-logs-%{+YYYY.MM.dd}`). Karena waktu operasional di Indonesia adalah **WIB (UTC+7)**, sistem backend menerapkan `resolve_search_index()`:
- Query analitik untuk tanggal spesifik (misal `app-logs-2026.09.14`) otomatis diarahkan ke pattern `app-logs-*` dengan filter `@timestamp` rentang WIB (`00:00:00+07:00` s/d `23:59:59+07:00`).
- Menjamin data jam `00:00–07:00 WIB` (yang berada di shard UTC hari sebelumnya) dan `07:00–24:00 WIB` ikut terhitung lengkap, **sinkron 100% dengan Kibana Discover**.

### 3. Autonomous Incident Worker & Deduplikasi SQLite
Berjalan di background setiap 60 detik mengevaluasi jendela geser (*sliding window*) 5 menit terakhir:
- **`HIGH_5XX_ERROR_RATE`**: Terpicu jika rasio HTTP 5xx dan jumlah error 5xx melewati ambang batas (`min_total_requests >= 100`).
- **`HIGH_4XX_ERROR_RATE`**: Terpicu jika lonjakan HTTP 4xx melebihi threshold.
- **`REPEATED_ERROR_ENDPOINT`**: Mendeteksi endpoint (`request_path.keyword`) yang gagal berulang kali (mengecualikan HTTP `416` secara default).
- **`HIGH_RESPONSE_TIME`**: Menghitung **Percentile 95 (P95 Latency)** dari field `response_time` (bukan sekadar rata-rata) untuk mendeteksi degradasi performa nyata.
- **`STALE_NO_LOG`**: Memantau kesegaran data ingestion (*heartbeat*) dan memberi alert jika aliran log terhenti.
- **Lifecycle Deduplikasi**: Menggunakan `incident_key` (SHA-256) di SQLite (`incidents.sqlite3`) agar insiden `OPEN` tidak membuat tiket berulang dan baru berstatus `RESOLVED` setelah lolos konfirmasi normal berurutan (`INCIDENT_RESOLVE_CONFIRMATIONS=2`).

### 4. Fault-Tolerant Telegram Alerts & Hourly Report Worker
- **Notification Worker**: Mengirim alert `OPEN` / `RESOLVED` ke Telegram secara real-time dengan *exponential backoff* (`RETRY`, `UNCERTAIN`, `FAILED_FINAL`) serta mendukung retry otomatis untuk status `UNCERTAIN` (`NOTIFICATION_RETRY_UNCERTAIN=true`) dan flag `--retry-uncertain`.
- **Report Worker**: Membuat laporan ringkasan HTTP per jam secara deterministik, mengambil screenshot aktual Dashboard Kibana via headless **Playwright**, lalu mengirimkannya ke Telegram.

### 5. AI SRE Copilot (Powered by OpenRouter API)
Backend mengintegrasikan LLM via **OpenRouter API** dengan arsitektur *Agentic Tool Calling* (`Evidence-First` & *read-only*) menggunakan 7 tool Elasticsearch:
`get_index_info`, `get_latest_event`, `search_logs`, `get_log_summary`, `get_top_error_paths`, `get_slow_requests`, dan `get_error_peak_hours`.

---

## ⚙️ Panduan Konfigurasi (`.env`)

### 1. Root & Backend Environment (`.env`)
```env
ELASTICSEARCH_URL=http://localhost:9200
ELASTICSEARCH_INDEX_ALLOWLIST=app-logs-*
TOOL_MAX_RESULTS=100
TOOL_MAX_LOOKBACK_HOURS=168

# OpenRouter AI LLM Configuration
OPENROUTER_API_KEY=your_openrouter_api_key_here
LLM_PROVIDER=openrouter
LLM_MODEL=openrouter/free
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
LLM_TIMEOUT_SECONDS=120
LLM_MAX_RETRIES=2
LLM_RETRY_BASE_SECONDS=1.0
```

### 2. Incident Worker (`incident-worker/.env`)
```env
ELASTICSEARCH_URL=http://localhost:9200
INCIDENT_INDEX=app-logs-*
POLL_INTERVAL_SECONDS=60
WINDOW_MINUTES=5

INCIDENT_MIN_TOTAL_REQUESTS=100
INCIDENT_5XX_RATE_THRESHOLD_PERCENT=5.0
INCIDENT_5XX_MIN_ERRORS=10
INCIDENT_4XX_RATE_THRESHOLD_PERCENT=20.0
INCIDENT_4XX_MIN_ERRORS=30

INCIDENT_REPEATED_MIN_ERRORS=15
INCIDENT_REPEATED_MAX_PATHS=100
INCIDENT_REPEATED_EXCLUDE_416=true

INCIDENT_RESOLVE_CONFIRMATIONS=2
INCIDENT_EXPECT_LOGS=false
INCIDENT_STALE_AFTER_SECONDS=600
INCIDENT_STARTUP_GRACE_SECONDS=600

INCIDENT_LATENCY_THRESHOLD_MS=4000
INCIDENT_LATENCY_MIN_SAMPLES=100
INCIDENT_LATENCY_MIN_SLOW_REQUESTS=15
```

### 3. Notification Worker (`notification-worker/.env`)
```env
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
TELEGRAM_CHAT_ID=your_telegram_chat_id
INCIDENT_DB_PATH=../incident-worker/data/incidents.sqlite3
NOTIFICATION_DB_PATH=state/notifications.sqlite3
NOTIFICATION_POLL_SECONDS=10
NOTIFICATION_RETRY_SECONDS=60
NOTIFICATION_MAX_ATTEMPTS=5
NOTIFICATION_RETRY_UNCERTAIN=true
```

### 4. Report Worker (`report-worker/.env`)
```env
REPORT_INDEX=app-logs-*
REPORT_TIMEZONE=Asia/Jakarta
REPORT_POLL_SECONDS=180
REPORT_DB_PATH=state/reports.sqlite3
KIBANA_DASHBOARD_URL="http://localhost:5601/app/dashboards#/view/<your-dashboard-id>"
REPORT_SCREENSHOT_DIR=state/screenshots
REPORT_INCLUDE_ENDPOINT_PATHS=true
REPORT_SEND_SCREENSHOT=true
REPORT_TELEGRAM_RETRY_SECONDS=90
REPORT_TELEGRAM_MAX_ATTEMPTS=5
```

---

## 🚀 Panduan Menjalankan Sistem

### 1. Menjalankan Infrastruktur Docker (ELK Stack + Redis)
```bash
docker compose up -d elasticsearch redis logstash kibana filebeat
```
- **Elasticsearch**: `http://localhost:9200`
- **Kibana Web UI**: `http://localhost:5601`
- **Logstash API**: `http://localhost:9600`

### 2. Menjalankan FastAPI Backend
```bash
cd backend
source .venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Swagger UI API Docs: `http://localhost:8000/docs`

### 3. Menjalankan Frontend Workspace SPA
```bash
cd workspace
npm install
npm run dev -- --host
```
Akses Workspace Portal: `http://localhost:5173`

### 4. Menjalankan Background Workers
Jalankan masing-masing worker di terminal terpisah:
```bash
# Incident Worker (Evaluasi anomali HTTP tiap 60s)
cd incident-worker && .venv/bin/python3 worker.py

# Notification Worker (Distribusi alert Telegram tiap 10s)
cd notification-worker && .venv/bin/python3 worker.py

# Report Worker (Laporan eksekutif & screenshot Kibana tiap jam)
cd report-worker && .venv/bin/python3 worker.py
```

### 5. Menjalankan HTTP Log Generator
```bash
cd generators/generator-http

# Trafik normal / 4xx-spike / 5xx-spike / slow-response
python3 log_generator.py --mode normal

# Custom endpoint & status code tertentu
python3 generator_endPoint.py --path /api/payments,/api/orders --status 200,500

# Custom endpoint, status & response time (misal simulasi > 4000ms)
python3 generator_endpoint_rt.py --path /api/checkout --status 500 --rt buruk
```

---

## 🧪 Verifikasi Sistem & Smoke Test

```bash
backend/.venv/bin/python3 verify_phase5_e2e.py
```
Memvalidasi kontrak `report_builder`, 7 HTTP AI tools & `resolve_search_index()`, rule HTTP `incident-worker`, format pesan & retry classification `notification-worker`, format laporan `report-worker`, normalisasi waktu WIB, dan registrasi route FastAPI.
