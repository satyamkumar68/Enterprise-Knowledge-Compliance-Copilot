![Knowledge Copilot — permission-aware hybrid RAG](docs/cover.svg)

**Knowledge Copilot** is a local retrieval-augmented generation (RAG) application for private documents. It searches only the documents a reader can access, shows the source behind an answer and can decline questions the documents don’t cover.

[Try live policy search](https://satyam-knowledge-copilot.vercel.app/) · [Interactive case study](https://satyamkumar68.github.io/satyamkumar68/knowledge-copilot.html) · [Run locally](#run-locally) · [Reproduce results](docs/CHUNKING.md) · [Architecture](docs/ARCHITECTURE.md) · [CI](https://github.com/satyamkumar68/Enterprise-Knowledge-Compliance-Copilot/actions/workflows/ci.yml)

**Try a comparison** — ask “How quickly must we respond to Sev-0 and Sev-1 incidents?” Open each citation and check the deadline against the policy. The live workspace uses a fixed public corpus. Use the local application for private documents.

![Hosted Knowledge Copilot workspace](docs/guest-workspace.jpg)

## One incident, two different deadlines

> What is the response SLA for a Sev-1 incident?

The [incident playbook](eval/corpus/incident_response_playbook.md) gives the response team **30 minutes** to react and **60 minutes** between status updates. Both numbers describe the same incident. The answer needs the right field, and the reader needs a way to check it.

![Knowledge Copilot showing a 30-minute response SLA and the expanded incident policy](docs/incident.jpg)

*React interface replaying [recorded answer 15](eval/results/phase3_final.jsonl) with a demo session and a source excerpt from the test corpus.*

<details>
<summary>What happens when a policy is missing?</summary>

The test documents contain no annual gym reimbursement allowance. The assistant declines to give a number. This screenshot replays question 36 using a local test fixture.

![Knowledge Copilot declining an unsupported benefits question](docs/abstention.jpg)

</details>

## How the RAG pipeline works

```mermaid
flowchart TD
  D[Documents] --> C[Section-aware chunks] --> I[(PostgreSQL + pgvector)]
  Q[Question and reader ID] --> P[Restrict both queries by document permissions]
  I --> P
  P --> V[Vector search]
  P --> T[Full-text search]
  V --> F[Reciprocal rank fusion]
  T --> F
  F --> R[Optional reranking] --> E{Evidence}
  E -->|Clear field| A[Cited excerpt]
  E -->|Synthesis| G[Local Qwen via Ollama]
  E -->|Insufficient| N[Decline]
```

| Decision | Why it matters | Implementation |
| --- | --- | --- |
| Keep section context | A deadline should travel with its severity label. | [Chunking](app/ingestion/chunking.py) · [Ingestion](app/ingestion/pipeline.py) |
| Authorize during search | Both search branches join the reader’s permissions before returning passages. | [Retrieval SQL](app/retrieval/retriever.py) |
| Combine ranks | Vector distance and text scores use different scales. Each matching list contributes `1 / (60 + rank)`. | [Design decisions](docs/DECISIONS.md) |
| Rerank selectively | A second pass can move a relevant passage higher. Reranking is off by default. | [Reranker](app/retrieval/reranker.py) |
| Show the source | The reader can inspect the passage. Similarity alone cannot verify an answer. | [React UI](frontend/src/App.jsx) · [Generation](app/generation) |

## What the evaluation found

The [68-question comparison](eval/results/phase3_comparison.md) uses four development documents, 47 answerable questions and 21 unsupported questions. These are local results on an Intel Core i3-1215U. Both runs bypassed the answer cache and cleared query embeddings between questions.

| Measure | Earlier | Updated |
| --- | ---: | ---: |
| Mean completion | 12.59 s | **8.98 s** |
| Median completion | 11.35 s | 9.71 s |
| Correct abstentions | 21/21 | 21/21 |
| Literal citation hint matches | 45/47 | 46/47 |
| Mean reference token F1 | 62.67% | 69.79% |

Mean time fell **28.7%**, but 33 of 68 questions became slower. The updated run used direct extraction for 15 questions and Qwen for 53.

### Did hybrid retrieval beat vector search?

[Recorded retrieval results](eval/results/phase3_final_retrieval.json) show a tie at the top three. Reranking moved the expected evidence a little closer to first place.

| Search mode | Recall@3 | Mean reciprocal rank |
| --- | ---: | ---: |
| Full-text | 14.89% | 0.1489 |
| Vector | 100% | 0.9787 |
| Hybrid | 100% | 0.9787 |
| Hybrid with reranking | 100% | 0.9894 |

No unauthorized results appeared in 12 restricted-query tests. This small, known corpus cannot establish accuracy or access isolation on other deployments.

### Try an experiment without a model

From a checkout with Python 3.11+, run `python -m eval.audit_snapshot`. It reads the recorded timings and runs five chunking configurations against the Markdown corpus.

At the same 500-character target and 75-character overlap, fixed windows preserved **2 of 4** complete severity records. Section-aware chunks preserved **4 of 4**. Both retained all 47 short reference hints. [Inspect the experiment and its limits →](docs/CHUNKING.md)

## Run locally

Install Docker Compose and start Ollama on the host. The standard model and
embedding model are required. Pull `qwen2.5-coder:1.5b` separately for the compact profile.

```sh
git clone https://github.com/satyamkumar68/Enterprise-Knowledge-Compliance-Copilot.git
cd Enterprise-Knowledge-Compliance-Copilot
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

To try the screenshot example, upload [the incident playbook](eval/corpus/incident_response_playbook.md) and ask the question above. Use a fresh demo account. Local answers and timings can vary.

## Public demo

The [guest deployment](public_demo/) uses a separate FastAPI entry point with a fixed public corpus, PostgreSQL full-text search, BGE embeddings and reciprocal rank fusion. Cloudflare Workers AI handles generation. It excludes private uploads, accounts and the local admin surface. Use synthetic questions only. The local evaluation in this repository describes the original Ollama pipeline, not the cloud model.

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
