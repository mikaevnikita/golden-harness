# Profile worker: Architecture

The same layers as `.claude/gh/profiles/backend/architecture.md`, with the entry points changed:

| Layer | Contains | May import |
|---|---|---|
| `domain` | entities, value objects, domain errors, pure rules | stdlib only |
| `application` | job and message handlers as use cases, ports (repositories, unit of work, publisher, clock, external providers) | `domain` |
| `infrastructure` | DB repositories, outbox, queue consumers and producers, provider adapters, migrations, config | inner layers, approved libs |
| `entrypoints` | the consumer loop, scheduler registration, batch CLI, health endpoint; map a message or tick to a use case | `application`, approved libs |

A message schema (JSON Schema, Avro, Protobuf, or AsyncAPI in `api/asyncapi.yaml`) is the
contract for messages, decided in design like `api/openapi.yaml` and kept under `api/` (e.g.
`api/events/*.json`, `api/proto/*.proto`), where the guard protects it and `gate-contract`
lints it.
