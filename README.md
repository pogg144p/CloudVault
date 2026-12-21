# ☁️ CloudVault: Enterprise Cloud Storage & DevSecOps Platform

<div align="center">

[![CI/CD DevSecOps](https://github.com/pogg144p/CloudVault/actions/workflows/ci.yml/badge.svg)](https://github.com/pogg144p/CloudVault/actions/workflows/ci.yml)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110.0-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18.3-61DAFB?logo=react&logoColor=black)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.2-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org)
[![Docker](https://img.shields.io/badge/Docker-Compose_Stack-2496ED?logo=docker&logoColor=white)](https://www.docker.com)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-Helm_Chart-326CE5?logo=kubernetes&logoColor=white)](https://helm.sh)
[![Terraform](https://img.shields.io/badge/Terraform-AWS_IaC-7B42BC?logo=terraform&logoColor=white)](https://www.terraform.io)
[![Prometheus](https://img.shields.io/badge/Prometheus-Telemetry-E6522C?logo=prometheus&logoColor=white)](https://prometheus.io)
[![Grafana](https://img.shields.io/badge/Grafana-SRE_Dashboards-F46800?logo=grafana&logoColor=white)](https://grafana.com)

**Architect & Owner:** Aakashdeep Dhall (`aakashdeep14122004@gmail.com`)  
**Live Production Web App (AWS CloudFront CDN):** [https://dq4f1j2zq9ncf.cloudfront.net](https://dq4f1j2zq9ncf.cloudfront.net)  
**Live Production Backend Health:** [https://dq4f1j2zq9ncf.cloudfront.net/health](https://dq4f1j2zq9ncf.cloudfront.net/health)  
**Interactive API Documentation (Swagger):** [https://dq4f1j2zq9ncf.cloudfront.net/api/v1/docs](https://dq4f1j2zq9ncf.cloudfront.net/api/v1/docs)

</div>

---

## 📖 Overview

**CloudVault** is a production-grade, security-hardened cloud file storage and DevSecOps platform deployed on **Amazon Web Services (AWS)** using Terraform Infrastructure as Code. 

Unlike conventional toy file-upload projects, CloudVault is engineered as a cloud-native distributed application:
* **Direct-to-S3 Pre-Signed Data Plane + Web Crypto SHA-256:** Browser-side SHA-256 digest computation (`crypto.subtle`) paired with AWS Signature v4 **Pre-signed S3 PUT/GET URLs** so files transfer directly between the client and S3 without bottlenecking backend EC2 compute.
* **Serverless Event-Driven Pipeline (AWS Lambda):** Every `s3:ObjectCreated:*` event automatically triggers a Python 3.12 **AWS Lambda** processor that audits encryption (`SSE-S3 AES256`), tags objects, emits custom **CloudWatch** metrics, and dispatches **Amazon SNS** alerts on risky executables.
* **S3 FinOps Storage Class Tiering:** Inspect live S3 object metadata, encryption headers, and object version history, and transition cold files between `STANDARD`, `STANDARD_IA`, and `GLACIER_IR` directly from the **AWS Cloud Ops** UI.
* **Active Cloud Security & WAF:** Integrated **Web Application Firewall (WAF)** with CIDR subnet blocking, regional Geo-Fencing, and an anti-DDoS **Token-Bucket Rate Limiter**, plus EC2 ingress locked strictly to AWS CloudFront origin-facing prefix lists.
* **Unified Edge CDN & Hardened Auth:** **Amazon CloudFront + Origin Access Control (OAC)** serves both the private S3 React SPA and the EC2 FastAPI API under one HTTPS origin, enabling native `HttpOnly; Secure; SameSite=Lax` JWT cookies and memory-hard **Argon2id** hashing.
* **Full-Spectrum Observability (CloudWatch + Prometheus + Grafana):** Live **AWS CloudWatch** metrics & alarms (`EC2 CPU`, `RDS FreeStorage`, `S3 BucketSize`, `Lambda Invocations`), **Amazon SNS** email alerting, and multi-target **Prometheus & Grafana** dashboards.
* **Cloud Infrastructure as Code:** Packaged with **Terraform AWS modules** (Free-Tier CloudFront/S3/EC2/RDS/Lambda/SNS/CloudWatch + optional EKS) and a production **Kubernetes Helm Chart**.

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    subgraph ClientLayer["Client & Ingress Layer"]
        UserBrowser["User Browser (Desktop / Mobile)"]
        CmdK["Global Quick Search (Ctrl+K)"]
        AutoSorter["Auto-Sorter & Category Guard"]
        UserBrowser --- CmdK
        UserBrowser --- AutoSorter
    end

    subgraph CDN_WAF["AWS CloudFront Edge & Security Middleware"]
        CloudFrontEdge["Amazon CloudFront CDN (TLS 1.3 + OAC)"]
        WAF_Middleware["CloudVault WAF & Security Engine\n(CIDR Subnet Matching, Token-Bucket Rate Limiter, Geo-Fencing)"]
    end

    subgraph ComputeLayer["Backend Compute Engine (EC2 + FastAPI Async)"]
        AuthRouter["/api/v1/auth (JWT, HttpOnly, Argon2)"]
        FilesRouter["/api/v1/files (Pre-signed S3 URLs & Streaming)"]
        FoldersRouter["/api/v1/folders (Materialized Path Hierarchy)"]
        SecurityRouter["/api/v1/security (WAF ACL, File Integrity)"]
        CloudRouter["/api/v1/cloud (S3 Tiering, CloudWatch, SNS, Lambda)"]
        SystemRouter["/api/v1/system (Fleet Probes, Telemetry)"]
    end

    subgraph Persistence["AWS Persistence & Serverless Event Pipeline"]
        PostgresDB[(Amazon RDS PostgreSQL\nUsers, Folders, Files, Audit Log)]
        RedisCache[(Redis Cache\nSession tokens & Distributed Locks)]
        S3Storage[(Amazon S3 Vault Bucket\nSSE-S3 AES256 + Versioning + Lifecycle)]
        LambdaWorker["AWS Lambda S3 Processor\n(Auto-Audit, Tagging, SNS Alerts)"]
    end

    subgraph SRE_Stack["Observability & SRE Infrastructure"]
        CloudWatch["Amazon CloudWatch & SNS\nAlarms, Custom Metrics & Email Alerts"]
        PrometheusServer["Prometheus Engine (:9090)\nScrapes Local + AWS Metrics"]
        GrafanaUI["Grafana Dashboard (:3001)\nThroughput, Latency (p95/p99), SLA Alerts"]
    end

    subgraph CI_CD["DevSecOps Quality Gate (GitHub Actions)"]
        CI_Backend["Stage 1: Pytest & Syntax Compile"]
        CI_Frontend["Stage 2: TypeScript & Vite Build"]
        CI_IaC["Stage 3: Terraform & Helm Linter"]
        CI_Deploy["Stage 4: S3 Sync, SSM Deploy & CloudFront Invalidation"]
    end

    UserBrowser -->|HTTPS Request| CloudFrontEdge
    CloudFrontEdge -->|Private S3 OAC| UserBrowser
    CloudFrontEdge --> WAF_Middleware
    WAF_Middleware -->|Allowed Traffic| ComputeLayer
    WAF_Middleware -->|Blocked CIDR / Rate Exceeded| UserBrowser

    FilesRouter -->|Metadata / Quota Check| PostgresDB
    FilesRouter -->|Pre-signed PUT / GET| S3Storage
    S3Storage -->|s3:ObjectCreated| LambdaWorker
    LambdaWorker -->|Metrics & Alerts| CloudWatch
    CloudRouter -->|Tiering / Alarms / Invalidate| S3Storage & CloudWatch & CloudFrontEdge
    AuthRouter -->|Store User / Verify Hash| PostgresDB
    SecurityRouter -->|SHA-256 Binary Scan| S3Storage

    PrometheusServer -->|Pull /metrics| ComputeLayer
    GrafanaUI --> PrometheusServer
    CI_Backend & CI_Frontend & CI_IaC & CI_Deploy -->|Merge to Main| CloudFrontEdge
```

---

## ✨ Key Features & Capabilities

### 1. 📁 File & Folder Management
* **Materialized Path Hierarchy:** Folder genealogical lineages are stored in indexed paths (e.g., `/Design/Logos/2026/`), eliminating slow recursive SQL queries and enabling $O(1)$ sub-tree cascade operations.
* **Immutable Version History:** Overwriting or uploading new iterations appends records into `file_versions` with their own storage key for instant rollbacks.
* **Soft-Delete Recycle Bin:** Deleted files enter a 30-day recovery stage before automated background purging.
* **Full-Featured Previewer:** In-browser interactive preview for Images, PDFs, Videos, Audio, and Source Code / Markdown syntax viewing.
* **Granular Link Sharing:** Generate unique public tokens with custom permissions (`view` vs. `download`), password protection, and expiration timers.
* **Favorites System:** One-click star/unstar across Grid View, List View, Preview Modal, and Quick Search, consolidated under the dedicated **Favorites** tab.

### 2. ⚡ Intelligent Auto-Sorter & Category Guard
* **Batch Auto-Sort:** Uploading mixed files together automatically categorizes and routes them into their designated root folders:
  * Images (`.jpg, .png, .webp, .svg`) $\to$ `/Images/`
  * Documents (`.pdf, .docx, .txt, .xlsx, .pptx`) $\to$ `/Documents/`
  * Videos (`.mp4, .mov, .webm, .mkv`) $\to$ `/Videos/`
  * Music (`.mp3, .wav, .flac, .aac`) $\to$ `/Music/`
* **Category Mismatch Enforcement:** When uploading inside a specific category view (e.g. inside Images), if an incompatible file type is selected, an immediate alert modal appears with two explicit choices:
  * 🔴 **"Skip this file"** (Red Box): Skips the invalid file and uploads only compatible ones.
  * 🟢 **"Auto-Sort"** (Green Button): Automatically uploads and redirects the file to its proper designated category folder!

### 3. 🔍 Global Quick Search (Command Bar `Ctrl + K`)
* Spotlight/Raycast-inspired command palette accessible globally with `Ctrl + K` or `Cmd + K`.
* Live debounced query matching across file names, paths, and extensions.
* Category filter chips (`All`, `Documents`, `Images`, `Videos`, `Audio`, `★ Favorites`).
* Keyboard navigation (`↑`, `↓`, `Enter`) with immediate preview and folder jump capabilities.

### 4. 🛡️ Cloud Networking & WAF Security Center
* **CIDR Subnet Firewall:** Real-time IP and subnet blocking (e.g., `192.168.1.0/24` or known botnet origins).
* **Anti-DDoS Token-Bucket Rate Limiter:** 100-token capacity, 5 tokens/sec refill rate per client IP to mitigate volumetric and brute-force attacks.
* **Regional Geo-Fencing:** Simulates edge CDN geo-locking by restricting traffic to permitted ISO country codes.
* **Live Intrusion Stream:** Real-time tabular audit log tracking blocked attempts, client IPs, timestamps, and trigger reasons.
* **Cryptographic Tamper Detection:** Streams raw storage bytes from S3 and validates them against original in-flight SHA-256 checksums.

### 5. 🔐 Hardened Authentication & Administration
* **HttpOnly Dual-Token Session:** 30-minute Access Token + 7-day Refresh Token stored in `HttpOnly; Secure; SameSite=Lax` cookies (immune to XSS token exfiltration).
* **Silent Auto-Renewal:** Axios response interceptors catch 401s and refresh tokens seamlessly without interrupting user operations.
* **Argon2id Hashing:** Memory-hard password hashing impervious to GPU/ASIC brute-force cracking.
* **Admin Governance:** Superuser-only Admin tab to list all accounts, view quotas, and dynamically grant or revoke admin permissions.

---

## 📊 Observability & SRE Operations

* **Prometheus Metrics Engine (`/metrics`):**
  * `cloudvault_http_requests_total` (method, endpoint, status_code).
  * `cloudvault_http_request_duration_seconds` (latency percentiles: p50, p90, p95, p99).
  * `cloudvault_storage_used_bytes` & `cloudvault_registered_users_total`.
  * `cloudvault_security_blocks_total` (WAF and rate-limit trip counters).
* **Multi-Fleet Telemetry:** Scrapes both local microservices and remote live Render instances side-by-side.
* **Grafana SRE Dashboard (`:3001`):** Complete visualization panels for throughput, SLI/SLO error budgets, and SLA alert thresholds.
* **Chaos Engineering Simulator:** Injects artificial latency and fault errors (`500`) to test frontend error boundaries and Prometheus alert triggers.

---

## 🛠️ Technology Stack Summary

| Domain | Technology / Tool | Purpose |
| :--- | :--- | :--- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS | High-performance SPA with modern styling & strict typing |
| **Backend** | Python 3.11, FastAPI, Pydantic v2, Starlette | Async REST API engine with microsecond validation |
| **Database** | Amazon RDS PostgreSQL 16, asyncpg, SQLAlchemy 2.0 | Async relational persistence & materialized path trees |
| **Caching** | Redis 7 | High-speed cache, session state & rate limiting |
| **Cloud Storage** | Amazon S3 (SSE-S3 AES256, Versioning, Lifecycle) | Direct Pre-signed PUT/GET & FinOps IA/Glacier tiering |
| **Serverless & Edge** | AWS Lambda, Amazon CloudFront (OAC), Amazon SNS | S3 event auditing, HTTPS edge CDN & security alert emails |
| **Security** | Argon2id, PyJWT, Custom WAF Middleware, Web Crypto | Memory-hard hashing, HttpOnly cookies, browser SHA-256 |
| **Containers** | Docker, Docker Compose | Isolated local & EC2 production runtime stacks |
| **Orchestration**| Kubernetes, Helm Charts | Declarative deployments, Services, Ingress, and HPA autoscaling |
| **IaC** | Terraform (AWS Provider) | Free-Tier CloudFront/S3/EC2/RDS/Lambda/SNS + optional EKS |
| **Monitoring** | Amazon CloudWatch, Prometheus, Grafana | CloudWatch Alarms, pull-based histograms & SLA dashboards |
| **CI/CD** | GitHub Actions, Trivy, AWS SSM | Automated testing, Trivy scans & zero-SSH SSM deployment |

---

## 🚀 Local Quickstart Guide (Docker Compose)

### Prerequisites
* [Docker Desktop](https://www.docker.com/products/docker-desktop/) (running)
* [Git](https://git-scm.com/)

### 1. Clone the Repository
```bash
git clone https://github.com/pogg144p/CloudVault.git
cd CloudVault
```

### 2. Launch the 6-Container Microservices Stack
```bash
docker compose up -d
```

### 3. Access Services
| Interface | URL | Credentials / Notes |
| :--- | :--- | :--- |
| **CloudVault Frontend** | `http://localhost:80` | Web Application UI |
| **Backend API & Swagger** | `http://localhost:8000/docs` | Interactive OpenAPI documentation |
| **Prometheus Telemetry** | `http://localhost:9090` | Time-series metrics engine |
| **Grafana SRE Dashboard** | `http://localhost:3001` | User: `admin` \| Pass: `admin` |
| **Health Check Endpoint** | `http://localhost:8000/health` | Service status JSON |

---

## 🔒 Security & Vulnerability Disclosures

CloudVault follows standard security best practices:
1. **Never store passwords in plain text:** Always hashed using Argon2id with high memory cost.
2. **Never expose tokens to JavaScript:** All JWTs reside in `HttpOnly` cookie jars.
3. **Never stream untrusted multi-GB uploads through compute instances:** Pre-signed S3 URLs transfer data directly to object storage.
4. **Automated Container Scans:** Every Docker image is scanned by **Aqua Security Trivy** in CI/CD to block deployments containing high/critical CVEs.

---

## 📜 License & Acknowledgments

This project is open-source under the [MIT License](LICENSE).  
Engineered with ❤️ by **Aakashdeep Dhall**.
