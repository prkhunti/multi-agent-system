# Supplier Assurance Copilot

Governed multi-agent supplier-risk review with evidence-backed recommendations,
durable human approval, and deterministic enterprise actions.

[![CI](https://github.com/prkhunti/multi-agent-system/actions/workflows/ci.yaml/badge.svg)](https://github.com/prkhunti/multi-agent-system/actions/workflows/ci.yaml)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](infra/docker-compose.yaml)
[![AWS CDK](https://img.shields.io/badge/AWS-CDK-FF9900?logo=amazonwebservices&logoColor=white)](infra/iac)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Supplier Assurance Copilot is a portfolio/reference implementation of a third-party risk-review
system. It coordinates security, legal, and financial reviewers, produces typed findings with
source evidence, pauses for analyst confirmation, and turns the final recommendation into an
immutable action proposal.

The central design rule is simple: **the AI recommends; deterministic services authorize and
execute**. A separate human approver controls consequential actions, and the MCP execution tool
reloads approved arguments from PostgreSQL instead of accepting model-supplied write parameters.

Try the [free local Qwen demo](#run-local-qwen) with Docker or
[choose another model](#configure-live-providers). The default uses offline rules.

The repository includes:

- a deterministic, credential-free backend for local development and CI;
- local Qwen through Ollama with no API key or per-request fees;
- native OpenAI Responses and Amazon Bedrock Converse adapters;
- an isolated LiteLLM gateway option for centrally managed model routing;
- separate AWS demo and production CDK stacks with explicit cost and durability boundaries.

> Supplier Assurance Copilot demonstrates production-oriented controls and architecture
> tradeoffs. It is not a deployed production supplier-management system, and its deterministic
> fixtures are not evidence that a live model or supplier should be trusted.

## Why Supplier Assurance Copilot

Supplier onboarding is document-heavy and crosses several specialist teams. Reviewers need to
understand security questionnaires, contracts, financial evidence, and internal policy while
preserving a clear record of what was found, who approved the outcome, and what changed in an
enterprise system.

This project makes those responsibilities inspectable:

- run security, legal, and financial analysis in parallel;
- require structured findings with evidence, severity, confidence, and remediation;
- treat document content as untrusted evidence rather than agent instructions;
- checkpoint analyst clarification and resume it after a process restart;
- separate probabilistic recommendations from deterministic approval and execution;
- preserve tenant boundaries, append-only audit events, and idempotent retries;
- deliver long-running approval work through Step Functions without keeping an AI runtime alive.

## Key Features

- **Bounded multi-agent review**: LangGraph coordinates three narrow specialists and one synthesis
  step rather than an open-ended agent conversation.
- **Durable human-in-the-loop state**: PostgreSQL checkpoints preserve analyst interrupts and
  completed specialist work across runtime restarts.
- **Governed enterprise actions**: model output becomes an immutable proposal; a different human
  approves it; MCP accepts only the action ID and reloads approved arguments server-side.
- **Failure-safe delivery**: a transactional outbox, leased retries, stable workflow names, and
  stored execution receipts make at-least-once delivery safe.
- **Evidence retrieval**: structural chunking, deterministic or Bedrock embeddings, case-local
  pgvector search, and Docling parsing boundaries support source-grounded review.
- **Identity and tenancy controls**: development headers support local demos while production
  configuration validates OIDC access tokens and tenant-scopes business state.
- **Credential-free verification**: deterministic generation, in-memory defaults, safety tests,
  and a complete Docker smoke path run without a paid model API.
- **Two honest AWS paths**: an ephemeral, guarded demo stack is isolated from the intentionally
  billable and durable production architecture.

## Architecture

```mermaid
flowchart LR
    Analyst["Analyst"] -->|"case + evidence"| API["FastAPI API"]
    API --> Graph["LangGraph review workflow"]
    Graph --> Security["Security reviewer"]
    Graph --> Legal["Legal reviewer"]
    Graph --> Finance["Financial reviewer"]
    Security --> Synthesis["Typed synthesis"]
    Legal --> Synthesis
    Finance --> Synthesis
    Synthesis --> Proposal["Immutable action proposal"]
    Proposal --> Approval["Independent human approval"]
    Approval --> MCP["Approval-gated MCP tool"]
    MCP --> Supplier["Supplier system adapter"]

    API <--> Postgres[("PostgreSQL + pgvector")]
    Graph <--> Postgres
    Proposal --> Outbox["Transactional outbox"]
    Outbox --> StepFunctions["Step Functions approval lifecycle"]
    StepFunctions --> Approval
```

LangGraph owns cognitive review state, parallel specialists, analyst clarification, and
checkpoints. Step Functions owns the outer business lifecycle and formal approval wait.
PostgreSQL remains authoritative for cases, reviews, proposals, approvals, audit events, outbox
messages, and checkpoints.

## Supported Providers

| Provider | Credential | Intended use |
| --- | --- | --- |
| Deterministic | None | Offline development, tests, CI, and repeatable demonstrations |
| Ollama | None | Qwen or another local instruction model that supports JSON schema output |
| OpenAI Responses | `OPENAI_API_KEY` | Native hosted model generation |
| Amazon Bedrock | AWS credentials | Converse generation and Titan embeddings |
| LiteLLM | Gateway configuration | Isolated logical-model routing through a trusted proxy |

A demo can select its own provider and model. The API uses the operator's configuration
for all cases. Live models are opt-in. A failed request stops the review without switching providers.

## Quick Start: Credential-Free Docker Stack

Install Docker Desktop or Docker Engine with Docker Compose v2 and Make. On Windows,
use WSL with Docker integration. The application and its dependencies run in containers.

[Download the ZIP](https://github.com/prkhunti/multi-agent-system/archive/refs/heads/main.zip)
and open `multi-agent-system-main`, or clone the project.

```bash
git clone https://github.com/prkhunti/multi-agent-system.git
cd multi-agent-system
```

Use Compose v2 with `--wait` support. This checkout uses the `supplier-assurance`
Compose project name. When upgrading, set `COMPOSE_PROJECT_NAME` to the previous
project name if you need to reuse existing volumes.

For a synthetic draft with offline rules, run `make demo`. It creates `.env` from
[the example](.env.example) if missing and prints JSON marked `requires_human_review`.
This command needs no database. For a live local model, skip ahead to [Run Local Qwen](#run-local-qwen).

To explore the API with hot reload, run the following commands.

```bash
make env
make dev-build
```

Once the services are ready, open these URLs.

| Service | URL |
| --- | --- |
| API documentation | <http://localhost:8000/docs> |
| API health | <http://localhost:8000/health> |

The API, PostgreSQL, Redis, and outbox worker run in containers. The API uses hot reload while the
source tree is bind-mounted. The default model remains deterministic, so this path makes no live
model or cloud calls. Stop it with `Ctrl+C`, or use `make dev-down` from another terminal.

## Run Local Qwen

From the [downloaded or cloned project](#quick-start-credential-free-docker-stack),
start Docker and stop any existing Supplier Assurance stack. The first run downloads
the Docker images and about 1 GB of model weights. Allow a few minutes for CPU inference.
No host Ollama installation, API key or paid model service is required.

### Try a draft

```bash
make demo PROVIDER=ollama MODEL=qwen2.5:1.5b-instruct
```

The demo sends three synthetic passages to the local model and prints a draft.
Check the `model`, the evidence for each finding and the suggested decision. The demo
cannot approve a supplier or execute tools. Substitute another local Ollama tag in
`MODEL` to compare results. This override applies only to the demo.

### Run the full review

```bash
make qwen-smoke
```

This starts the [governed stack](#complete-governed-docker-flow) with Ollama, local
approval and deterministic embeddings. It creates a synthetic case, checks the selected
tag and the cited passages, simulates analyst confirmation and independent approval,
then retries the approved MCP call. The test verifies that exactly one execution was
recorded. The supplier adapter simulates the external write.

Successful output includes `"status": "ok"`, `"model_backend": "ollama"`,
`"model": "qwen2.5:1.5b-instruct"` and `"action_status": "executed"` with default settings.
The model's wording, severity and recommendation can vary.

Use `make qwen-up` to start the API without creating a case. Open
[the API documentation](http://localhost:8000/docs) to [review your own case](#review-and-approve-a-supplier).
Set `OLLAMA_MODEL` in `.env` or pass `OLLAMA_MODEL=<local-tag>` to `make qwen-up`
or `make qwen-smoke` to change the service model. The bundled Ollama server uses the
internal Docker network with cloud inference disabled. Stop it after either example with
`make qwen-down`. This stops the project stack and retains the model cache and database.

## Complete Governed Docker Flow

Use the default example settings for the offline workflow. If the Qwen stack is running, stop it first with `make qwen-down`.

```bash
make smoke
```

`make smoke` starts the governed profile and prints `"status": "ok"` on success.
It also retries the approved call and checks that only one execution was recorded.
The governed profile starts FastAPI, PostgreSQL with pgvector, Redis, the transactional outbox
worker, and the approval-gated MCP server. The smoke verifies migrations, retrieval, durable
pause/resume, review persistence, independent approval, MCP execution, and audit history without
requiring model credentials.

| Service | URL |
| --- | --- |
| API documentation | <http://localhost:8000/docs> |
| API health | <http://localhost:8000/health> |
| MCP endpoint | <http://localhost:8001/mcp> |

Stop the stack while preserving local volumes:

```bash
make governance-down
```

Docker publishes PostgreSQL on host port 55432 by default to avoid colliding with a local
PostgreSQL installation. Override it with `POSTGRES_HOST_PORT` if needed. Use `make down-v` only
when you also want to remove local volumes.

Business endpoints require explicit local identity headers when `AUTH_MODE=dev`:

```text
X-Actor-ID: analyst@example.com
X-Tenant-ID: tenant-demo
X-Roles: analyst
```

## Review And Approve A Supplier

Create a case:

```bash
curl -X POST http://localhost:8000/api/v1/cases \
  -H 'content-type: application/json' \
  -H 'X-Actor-ID: analyst@example.com' \
  -H 'X-Tenant-ID: tenant-demo' \
  -H 'X-Roles: analyst' \
  -d '{
    "supplier_name": "Northstar Analytics",
    "description": "Critical analytics processor",
    "documents": [
      {
        "title": "Security questionnaire",
        "content": "Administrators may use shared credentials."
      },
      {
        "title": "Master services agreement",
        "content": "The customer accepts unlimited liability."
      }
    ]
  }'
```

The simple synchronous path is `POST /api/v1/cases/{case_id}/reviews`. To demonstrate a durable
human-in-the-loop execution, start a review with a client idempotency key:

```text
POST /api/v1/cases/{case_id}/review-executions
{
  "idempotency_key": "<uuid>",
  "require_evidence_confirmation": true
}
```

The response contains an `execution_id` and an `awaiting_input` interrupt. Inspect
`interrupt.findings`, including the source titles and quotations, before confirming.
Use `GET /api/v1/cases/{case_id}/review-executions/{execution_id}` to reload the pause.
Use `reject` to cancel if the evidence is insufficient. To confirm, send the following request.

```text
POST /api/v1/cases/{case_id}/review-executions/{execution_id}/resume
{
  "decision": "confirm",
  "comment": "Evidence checked against the source documents."
}
```

Repeating the start request with the same idempotency key or redelivering a terminal resume does
not rerun completed graph nodes or create another persisted review.

After review, POST `/api/v1/cases/{case_id}/actions` with an idempotency UUID. A different
principal carrying the `approver` role must POST a decision to
`/api/v1/actions/{action_id}/decision`. Only then can the MCP
`execute_supplier_decision(action_id)` tool apply the immutable stored arguments.

## Configure Live Providers

For a one-off draft use `make demo PROVIDER=... MODEL=...`. The demo defaults to
`deterministic` even when the API has a live provider configured. Omit `MODEL` to
use the provider's configured model. Set credentials only in your untracked `.env`
or through the appropriate credential provider.

| Provider | Demo command | Model setting |
| --- | --- | --- |
| Offline rules | `make demo` | None |
| Local Ollama | `make demo PROVIDER=ollama MODEL=qwen2.5:1.5b-instruct` | `OLLAMA_MODEL` |
| OpenAI Responses | `make demo PROVIDER=openai` | `OPENAI_MODEL` |
| Bedrock Converse | `make demo PROVIDER=bedrock` | `BEDROCK_MODEL_ID` |
| LiteLLM proxy | `make demo PROVIDER=litellm MODEL=supplier-review` | `MODEL_ALIAS` |

For the API, run `make env`, edit `MODEL_BACKEND` and its model setting in `.env`,
then run `make governance-up` to apply the configuration. Use `make qwen-up` for
bundled Ollama. That command sets the provider and internal endpoint for you.
[Health](http://localhost:8000/health) reports the configured backend and, for
Ollama, the model tag. Run a review to verify that the model responds.

- **Ollama** supports local tags. To use your own server, set `MODEL_BACKEND=ollama`
  and `OLLAMA_BASE_URL` to a trusted address reachable from the API container.
  Inside Docker, `127.0.0.1` points to the container itself.
- **OpenAI** requires `OPENAI_API_KEY` and a model available to your account with
  structured output support through the Responses API.
- **Bedrock** requires AWS credentials available to the container, `AWS_REGION` and
  a model ID enabled for Converse in that region.
- **LiteLLM** requires a reachable Responses-compatible proxy, an alias and a proxy key.
  For the included proxy, set `LITELLM_MASTER_KEY`, `LITELLM_BEDROCK_MODEL` and AWS
  credentials, then run `make gateway-up`. Set `LITELLM_BASE_URL=http://litellm:4000/v1`
  and `LITELLM_API_KEY` to a valid proxy key before starting the API.

The selected endpoint receives case details, document passages and titles during review,
then specialist findings and any analyst confirmation during synthesis. Check data-sharing
rules and charges before enabling external inference. A paused review cannot be confirmed
after switching provider or model ID. Restore the original settings or start a fresh review.

## Environment Variables

| Variable | Required | Purpose |
| --- | --- | --- |
| `MODEL_BACKEND` | No | `deterministic` by default, or `ollama`, `openai`, `bedrock` or `litellm` |
| `OLLAMA_MODEL` | No | Defaults to `qwen2.5:1.5b-instruct` |
| `OLLAMA_BASE_URL` | Custom server | Ollama base URL without `/api/chat` |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | For OpenAI | Server-side credential and model ID |
| `BEDROCK_MODEL_ID` | For Bedrock | Bedrock Converse model identifier |
| `LITELLM_BASE_URL`, `LITELLM_API_KEY`, `MODEL_ALIAS` | For LiteLLM | Trusted gateway endpoint, key and alias |
| `DATABASE_URL` | For PostgreSQL | SQLAlchemy async database URL |
| `CHECKPOINT_BACKEND` | No | `memory` or `postgres` LangGraph checkpoints |
| `AUTH_MODE` | Yes | Development headers or OIDC token validation |
| `OIDC_ISSUER`, `OIDC_AUDIENCE` | For OIDC | Production identity validation |
| `APPROVAL_WORKFLOW_BACKEND` | Yes | Local approval or Step Functions |
| `EMBEDDING_BACKEND` | Yes | Deterministic or Bedrock embeddings |

Never commit `.env`, API keys, AWS credentials, private endpoints, supplier documents, or
generated review outputs containing sensitive information.

## Development And Quality Checks

Run the credential-free quality suite through Docker:

```bash
make test
make test-unit
make test-integration
make test-eval
make lint
make typecheck
make iac-test
```

Use `make test-checkpoint` for the focused two-runtime PostgreSQL recovery test and `make test-mcp`
for the transport-free MCP protocol test. `make iac-test` executes CDK assertions and TypeScript
checks in the Node tooling container. Migrations, formatting, smoke checks, and CDK commands also
run in containers.

Regular CI runs the offline draft and governed smoke test. The manual
[Local Qwen review workflow](https://github.com/prkhunti/multi-agent-system/actions/workflows/qwen.yaml)
runs the live Docker demo and approval flow with synthetic data. Run `make help` for the command list.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Port conflict | Stop other stacks using ports 8000, 8001, 6379 or 55432 before starting the service. |
| Ollama pull or startup fails | Check disk space and the model tag. Run `docker compose --env-file .env -f infra/docker-compose.yaml -f infra/docker-compose.qwen.yaml logs ollama`. |
| Review returns HTTP 502 | Check provider availability, credentials and schema support. Use shorter excerpts if the prompt is too large. |
| Resume returns HTTP 409 after switching models | Restore the original provider and model, or restart the review with a new idempotency key. |

## Repository Structure

```text
multi-agent-system/
├── apps/
│   ├── api/                    # FastAPI routes, dependencies, migrations
│   ├── agent_runtime/          # AgentCore-compatible LangGraph entry point
│   ├── approval_status/        # private Step Functions polling Lambda
│   ├── mcp_server/             # approval-gated MCP execution service
│   ├── outbox_worker/          # transactional outbox dispatcher
│   └── worker/                 # document-ingestion worker boundary
├── configs/                    # prompts, routing, and LiteLLM configuration
├── docs/
│   ├── adr/                    # architecture decision records
│   ├── architecture/           # system boundaries and request flow
│   ├── runbooks/               # local and AWS operating instructions
│   └── threat-model/           # assets, trust boundaries, and invariants
├── infra/
│   ├── iac/                    # isolated demo and production AWS CDK stacks
│   ├── docker-compose.yaml     # base PostgreSQL, Redis, API, and profiles
│   └── docker-compose.dev.yaml # hot-reload overlay
├── packages/
│   ├── governance/             # proposal, approval, and execution lifecycle
│   ├── graphs/                 # bounded supplier-review workflow
│   ├── identity/               # development and OIDC authentication
│   ├── model_gateway/          # deterministic and live-provider adapters
│   ├── outbox/                 # leased delivery and retry policy
│   ├── persistence/            # SQLAlchemy models and repositories
│   ├── retrieval/              # parsing, chunking, embeddings, and search
│   ├── schemas/                # shared typed contracts
│   └── workflows/              # approval workflow adapters
├── scripts/                    # Docker-backed startup wrappers and smoke checks
├── tests/                      # unit, integration, evaluation, and safety tests
├── Makefile                    # Docker-backed runtime, test, and CDK commands
└── pyproject.toml              # dependencies and tool configuration
```

## Architecture Notes

- [System architecture](docs/architecture/overview.md)
- [Cognitive and business orchestration boundary](docs/adr/0001-orchestration-boundaries.md)
- [Provider access decision](docs/adr/0002-model-access.md)
- [Governed enterprise actions](docs/adr/0003-governed-actions.md)
- [Transactional outbox](docs/adr/0004-transactional-outbox.md)
- [PostgreSQL LangGraph checkpoints](docs/adr/0005-langgraph-postgres-checkpoints.md)
- [Production approval polling](docs/adr/0006-production-approval-status-polling.md)
- [Threat model](docs/threat-model/initial.md)

## AWS Deployment

The diagrams below reflect the resources and runtime boundaries currently created by the two
isolated AWS CDK stacks. Roadmap components that are not yet deployed are deliberately omitted.

### Mandatory Demo Architecture

The demo stays inside the explicit Free Plan / Free Tier allowlist. It uses synthetic data, a
deterministic model adapter, and process memory; a Lambda cold start or redeployment can erase all
state.

```mermaid
flowchart LR
    Analyst["Portfolio reviewer / analyst"] -->|"HTTPS + development identity headers"| HttpApi["Amazon API Gateway<br/>HTTP API"]
    HttpApi -->|"Lambda proxy integration"| Api["AWS Lambda container<br/>FastAPI API"]

    subgraph Runtime["Single ephemeral Lambda runtime"]
        Api --> Graph["LangGraph supervisor"]
        Graph --> Security["Security reviewer"]
        Graph --> Legal["Legal reviewer"]
        Graph --> Finance["Financial reviewer"]
        Security --> Synthesis["Typed synthesis + recommendation"]
        Legal --> Synthesis
        Finance --> Synthesis
        Model["Deterministic model adapter<br/>no external model calls"]
        Memory["In-memory cases, checkpoints<br/>retrieval, approvals"]
        Graph <--> Model
        Api <--> Memory
        Graph <--> Memory
        Synthesis -->|"typed response"| Api
    end

    Api -.->|"application logs"| Logs["Amazon CloudWatch Logs<br/>7-day retention"]
    Budget["AWS Budgets<br/>USD 1 alert"] -.-> Account["AWS account billing"]

    Guard["CDK synthesis guard"] -.->|"rejects Bedrock, AgentCore, VPC,<br/>RDS, ECS, OpenSearch and Step Functions"| Runtime
```

### Production Architecture

Production is intentionally billable and durable. Public traffic terminates at a protected load
balancer; application workloads run in private subnets, and PostgreSQL runs in isolated Multi-AZ
database subnets. Human approval is outside the cognitive agent loop.

```mermaid
flowchart TB
    Analyst["Enterprise analyst"] -->|"sign in"| IdP["Enterprise OIDC provider"]
    IdP -->|"short-lived access token"| Analyst
    Analyst -->|"HTTPS + bearer token"| DNS["Amazon Route 53"]
    AgentClient["Authorized agent client"]

    subgraph AwsAccount["Production AWS account"]
        DNS --> WAF["AWS WAF<br/>managed rule groups"]

        subgraph VPC["VPC across three Availability Zones"]
            subgraph Public["Public subnets"]
                ALB["Application Load Balancer<br/>TLS certificate"]
                NAT["Three NAT gateways"]
            end

            subgraph Application["Private application subnets"]
                API["ECS Fargate API<br/>FastAPI, 2-10 tasks"]
                Outbox["ECS Fargate outbox workers<br/>two tasks"]
                MCP["ECS Fargate MCP server<br/>two tasks + Cloud Map"]
                ApprovalLambda["Approval-status Lambda"]
                AgentRuntime["Bedrock AgentCore Runtime<br/>LangGraph multi-agent workflow"]
            end

            subgraph Database["Private isolated database subnets"]
                Postgres["Amazon RDS PostgreSQL 16<br/>Multi-AZ + pgvector"]
            end

            S3Endpoint["S3 gateway endpoint"]

            ALB -->|"OIDC-protected API requests"| API
            API -->|"cases, reviews, checkpoints,<br/>actions and transactional outbox"| Postgres
            Outbox <-->|"leased outbox records"| Postgres
            MCP <-->|"approved immutable actions"| Postgres
            ApprovalLambda -->|"read committed action status"| Postgres
            AgentRuntime <-->|"durable LangGraph checkpoints"| Postgres
            API -->|"private service discovery"| MCP
            API --> S3Endpoint
        end

        WAF --> ALB

        AgentClient -->|"invoke stable endpoint"| AgentEndpoint["AgentCore Runtime endpoint"]
        AgentEndpoint --> AgentRuntime

        API -->|"Bedrock Converse"| Bedrock["Amazon Bedrock<br/>approved foundation model"]
        AgentRuntime -->|"model invocation"| Bedrock
        S3Endpoint --> Evidence["Amazon S3 evidence bucket<br/>KMS, versioning, Object Lock"]

        Outbox -->|"idempotent start execution"| StepFunctions["AWS Step Functions Standard<br/>formal human-approval workflow"]
        StepFunctions -->|"poll every five minutes"| ApprovalLambda

        API -.-> Telemetry["CloudWatch Logs, metrics and alarms"]
        Outbox -.-> Telemetry
        MCP -.-> Telemetry
        StepFunctions -.-> Telemetry
        AgentRuntime -.-> Observability["AgentCore telemetry<br/>CloudWatch + AWS X-Ray"]

        KMS["AWS KMS customer-managed key"] -.->|"encrypts"| Postgres
        KMS -.->|"encrypts"| Evidence
        KMS -.->|"encrypts"| Telemetry
        BudgetProd["AWS Budgets<br/>monthly production alert"] -.-> Billing["Production AWS account spend"]
    end

    API -.->|"validate issuer, audience and JWKS"| IdP
    MCP -->|"narrow idempotent write<br/>only after approval"| SupplierSystem["Enterprise supplier system"]
```

Follow the strict deployment instructions in
[docs/runbooks/aws-deployment.md](docs/runbooks/aws-deployment.md):

- mandatory demo: Free Plan / Free Tier eligible services only, deterministic, and ephemeral;
- production: intentionally billable, durable, private, Multi-AZ, and AgentCore-enabled.

## Status And Limitations

- Each live specialist reports at most one risk. Vendor documents are split into
  passages of up to 1,000 characters and ranked by domain keywords. The application
  copies the selected passage directly from the source. A person must still check
  relevance and look for omitted risks. High or critical findings block a live
  `approve` recommendation.
- Ollama accepts up to 6,000 UTF-8 bytes per serialized user prompt, including case
  metadata. Use short excerpts. Larger requests fail explicitly.

- Supplier Assurance Copilot is a portfolio/reference implementation, not a deployed production
  supplier-management or third-party-risk service.
- The deterministic provider proves workflow behavior and safety rules; it does not measure live
  model quality.
- The demo CDK stack is intentionally ephemeral and excludes durable, billable production
  services. A Lambda cold start or redeployment can erase its in-memory state.
- The production CDK stack is an implemented architecture and deployment definition, not evidence
  of a live production deployment or operational readiness.
- Original-document upload to S3, queued Docling ingestion, and page-level citation coordinates
  remain roadmap work.
- The enterprise supplier adapter is an in-memory demonstration boundary rather than a real
  external-system integration.
- The production approval workflow polls committed state every five minutes; a callback bridge is
  a future latency optimization, not the current deployed path.
- Live-provider behavior depends on exact model versions, prompts, quotas, regional availability,
  data-classification controls, and release evaluation.
- Performance, disaster recovery, penetration, model-quality, and operational-readiness testing
  are still required before describing the whole platform as production-ready.

## Roadmap

1. Add S3 upload handling, a Docling worker queue, and citation coordinates.
2. Route API review execution through the stable AgentCore Runtime endpoint and expose the MCP
   service through AgentCore Gateway.
3. Add an actual supplier sandbox API and Step Functions callback-token ingestion.
4. Add OpenSearch hybrid retrieval, OpenTelemetry, Langfuse, Ragas, Promptfoo, and SentinelEval.

See docs/architecture/overview.md for system boundaries and delivery sequencing.

## Project Policies

This repository is published primarily as a portfolio and reference implementation. External
issues and pull requests are not currently accepted.

- [Contributing policy](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [MIT License](LICENSE)

## Maintainer

Maintained by [Prakash Khunti](https://github.com/prkhunti).
