# Profile backend: Architecture

Dependencies point inwards only: `interface → application → domain`; `infrastructure`
implements ports declared inside.

| Layer | Contains | May import |
|---|---|---|
| `domain` | entities, value objects, domain errors, pure rules | stdlib only |
| `application` | use cases, ports (repository / unit-of-work interfaces), DTOs | `domain` |
| `infrastructure` | DB repositories, unit of work, migrations, config | inner layers, approved libs |
| `interface` | HTTP handlers, request/response schemas from the contract, error mapping | `application`, approved libs |

API first (WORKFLOW.md rule 7): `api/openapi.yaml` is written and approved in design before
endpoint code. Pinned runtime: the service and tests run in Docker on the pinned version.
