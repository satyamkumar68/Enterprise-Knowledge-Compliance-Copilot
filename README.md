# Enterprise Knowledge & Compliance Copilot

[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.14-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.143.0-009688.svg)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-19.2-61DAFB.svg)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2B%20pgvector-336791.svg)](https://github.com/pgvector/pgvector)
[![CI](https://github.com/satyamkumar68/Enterprise-Knowledge-Compliance-Copilot/actions/workflows/ci.yml/badge.svg)](https://github.com/satyamkumar68/Enterprise-Knowledge-Compliance-Copilot/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Ask questions about local documents and inspect the passages behind each answer.
PostgreSQL filters results by read permission. The app returns a direct excerpt
for unambiguous policy lookups and streams other answers from a local Ollama model.
When evidence is insufficient, the assistant can decline to answer.

[Local setup](#run-locally) · [Retrieval and permissions](#how-answers-work) · [Benchmark](#benchmark) · [Tests](#development-and-tests)

## Run locally

Install Docker Compose and start Ollama on the host. The standard model and
embedding model are required. Pull `qwen2.5-coder:1.5b` separately for the compact profile.

```sh
ollama pull nomic-embed-text
ollama pull qwen3:4b
docker compose up --build -d
docker compose exec app python -m scripts.create_dev_user demo-user
docker compose exec app python -m scripts.set_user_password demo-user
```

Open [the application](http://localhost:8000), sign in as `demo-user` with the
password you chose, and upload a file from [data/sample_documents](data/sample_documents).
The [API documentation](http://localhost:8000/docs) runs on the same port.
The account creation command prints a private token and rotates it if the account
already exists. Keep that token out of Git.

The Compose setup uses local development credentials. Change those settings
before deployment. See [deployment](docs/DEPLOY.md) and [security](docs/SECURITY.md).

## How answers work

```mermaid
flowchart TD
  Q[Question] --> P[Filter passages by read permission in PostgreSQL]
  P --> E{Evidence}
  E -->|Clear policy match| D[Return excerpt]
  E -->|Needs synthesis| M[Stream answer from Ollama]
  E -->|Insufficient| A[Decline to answer]
```

```mermaid
flowchart TD
    subgraph Client["Client Tier (React 19 SPA)"]
        UI["Web UI Dashboard"]
        SSE["SSE Token Stream Consumer"]
    end

    subgraph Gateway["FastAPI Application Gateway"]
        AUTH["Auth & CSRF (scrypt + SHA-256 tokens)"]
        ROUTER["API Router (/api/v1/ask, /api/v1/documents)"]
        CACHE["In-Memory LRU Embedding Cache"]
    end

    subgraph Database["PostgreSQL 16 + pgvector"]
        HNSW["HNSW Vector Index (m=16, ef=64)"]
        GIN["Full-Text GIN Index (tsvector)"]
        RBAC["Retrieval-Time RBAC Filter\n(dp.principal_id = %s)"]
        RRF["Reciprocal Rank Fusion CTE\n(k = 60 Merge)"]
        AUDIT["Audit log (audit_events)"]
    end

    subgraph LLM["Local Inference (Ollama)"]
        EMBED["nomic-embed-text (768-dim)"]
        GEN["qwen3:4b (Standard) / qwen2.5-coder:1.5b (Compact)"]
    end

    UI -->|Submit Question| AUTH
    AUTH --> ROUTER
    ROUTER -->|Check Cache| CACHE
    CACHE -.->|Miss| EMBED
    ROUTER -->|Query Vector + Keywords| RBAC
    RBAC --> HNSW
    RBAC --> GIN
    HNSW --> RRF
    GIN --> RRF
    RRF -->|Top-k Permitted Chunks| ROUTER
    ROUTER -->|Async Probe: Distance <= 0.35| AUDIT
    ROUTER -->|Direct lookup| EXTRACT["Cited policy excerpt"]
    EXTRACT --> SSE
    ROUTER -->|Question and evidence| GEN
    GEN -->|Server-Sent Events| SSE
    SSE --> UI
```

The retriever combines vector and full-text rankings and favors exact identifier
matches. Each request checks access again before reusing an answer. The in-memory
cache holds up to 128 validated responses per process for five minutes. The UI
shows source similarity, which does not measure factual accuracy.

See [architecture](docs/ARCHITECTURE.md) and [design decisions](docs/DECISIONS.md).

## Benchmark

The [68-question comparison](eval/results/phase3_comparison.md) used four sample
documents on an Intel Core i3-1215U. The application answer cache was bypassed
and the query embedding cache was cleared for each question.

| Measure | Previous | Current |
| --- | ---: | ---: |
| Mean completion | 12.59 s | 8.98 s |
| Median completion | 11.35 s | 9.71 s |
| Correct abstentions | 21/21 | 21/21 |
| Citations matching the literal reference hint | 45/47 | 46/47 |

Of 68 responses, 15 used direct extraction and 53 used Qwen. The
[access checks](eval/results/phase3_final_retrieval.json) found no unauthorized
results in 12 restricted queries. This small development corpus does not establish
accuracy or access isolation on other deployments.

## Development and tests

Use Python 3.11 or 3.14 and Node.js 22. Create a virtual environment, activate it
and copy [.env.example](.env.example) to `.env`. Use an isolated development
database for evaluation. The seed script creates demo accounts with a known
password and indexes the sample corpus.

```sh
docker compose up -d postgres
python -m pip install -r requirements.txt pytest
python eval/seed_eval_corpus.py
python -m pytest -q
```

Run the API with `uvicorn app.api.main:app --reload --port 8000`. Stop the
Compose app first if it is already using port 8000. In a separate terminal, start the frontend with the following commands.

```sh
cd frontend
npm ci
npm test
npm run lint
npm run build
npm run dev
```

The development UI runs at [localhost:5173](http://localhost:5173).
For a custom API address, copy [frontend/.env.example](frontend/.env.example)
to `frontend/.env.local` and set `VITE_API_BASE_URL`.

Run these commands from the repository root to evaluate the seeded corpus.
Choose an unused filename for each new timing run.

```sh
python eval/run_eval.py
python eval/bench_first.py eval/results/local.jsonl
python eval/bench_ttft.py
```

Generated local results are ignored. See the [golden questions](eval/golden.jsonl)
and [published responses](eval/results/phase3_final.jsonl) for the comparison data.

## License

MIT License.
