## Tests

<!-- The minimal set. Lowest level that proves the scenario; higher only with a reason. -->

| Scenario ID | Level | What is checked | Why this level |
|---|---|---|---|
| `<capability>/<requirement>/<scenario>` | domain | | |

### Mandatory groups
<!-- From WORKFLOW.md section 3 and the enabled rule packs, mapped to rows above. -->

## Quality decisions

<!-- All nine keys, decided at G2b before any code. Start from the project defaults
     (`python3 .claude/gh/scripts/gh_quality.py table`); the first change sets them. A value looser than
     the project default is named on the G2b card and its reason is written here. -->

| Key | Value | Why |
|---|---|---|
| process.tdd_cycle | task | |
| tests.scope | domain | |
| tests.coverage_domain | 100 | |
| tests.coverage_other | 0 | |
| tests.mutation | 60 | |
| tests.integration | yes | |
| stages.security | yes | |
| stages.autotests | yes | |
| stages.load | no | |

## Build mode

<!-- iteratively (recommended: one task through RED → GREEN → gate at a time) or at-once. -->

## Status
<!-- accepted by owner, <date>, G2b (or G2s) -->
