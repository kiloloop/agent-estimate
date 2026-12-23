---
name: estimate
description: Calculate how long AI coding agents will take on software work, instead of guessing. Use when the user asks how long a coding task, a backlog, or a set of GitHub issues will take an agent (even one small task asked as a plain question), wants to size or schedule agent work before starting it, or wants to compare agent time with human time. Gives a best/likely/worst time range, a human-speed comparison, a warning when the work is too long for the chosen model, and a parallel plan for several tasks.
---

# /estimate — AI Agent Effort Estimation

Run PERT three-point estimation with provenance-labeled reliability policies and wave planning for one or more tasks.

## Usage

```
/estimate <task description>
/estimate --file <path>
/estimate --issues <numbers> --repo <owner/name>
/estimate --config <path> <task>
/estimate --format json <task>
/estimate --review-mode none <task>
/estimate --title "My Report" <task>
/estimate validate <observation.yaml>
/estimate calibrate
```

## Instructions

Follow these steps when the user types `/estimate` or asks for an agent-time estimate in their own words. In the second case, treat the work they describe as the task description. Run `validate` or `calibrate` only when the user asks for it. `validate` stores the observation only when `--db` is passed.

### 1. Parse the invocation

Determine which subcommand to run from the shape of the arguments after `/estimate`:

| Invocation pattern              | Subcommand                 |
| ------------------------------- | -------------------------- |
| `validate <path>` — first token is `validate`, rest is one `.yaml`/`.yml` path plus optional `--db <path>` | `agent-estimate validate`  |
| `calibrate` — first token is `calibrate`, rest is empty or only `--db <path>` | `agent-estimate calibrate` |
| anything else                   | `agent-estimate estimate`  |

Shape-match strictly: if the arguments start with `validate` or `calibrate` but the rest does not fit the shapes above, treat the whole argument string as a task description for `agent-estimate estimate` — e.g. `/estimate validate the login flow` is an estimation request, not a malformed validate call.

### 2. Build the CLI command

#### Global flags (all subcommands)

| Flag        | Short | Description                                                 |
| ----------- | ----- | ----------------------------------------------------------- |
| `--verbose` | `-v`  | Enable debug logging — useful when a command exits non-zero |

#### For `/estimate`

Parse these optional flags from user input and pass them through verbatim:

| Flag                   | Short | Description                                          |
| ---------------------- | ----- | ---------------------------------------------------- |
| `--file <path>`        | `-f`  | Path to task file (one task per line)                |
| `--config <path>`      | `-c`  | Path to config YAML with agent definitions           |
| `--format <fmt>`       |       | Output format: `markdown` (default) or `json`        |
| `--type <category>`    |       | Task category: `coding`, `brainstorm`, `research`, `config`, `documentation`, `frontend`, `app_dev`. Omit to auto-detect. |
| `--review-mode <mode>` |       | Review overhead tier: `none` (0 m), `standard` (15 m, default), `complex` (25 m), `3-round` (35 m) |
| `--spec-clarity <n>`   |       | Spec-clarity modifier (`0.3`–`1.3`)                  |
| `--warm-context <n>`   |       | Warm-context modifier (`0.3`–`1.15`)                 |
| `--agent-fit <n>`      |       | Agent-fit modifier (`0.9`–`1.2`)                     |
| `--issues <nums>`      | `-i`  | Comma-separated GitHub issue numbers                 |
| `--repo <owner/name>`  | `-r`  | GitHub repo (required with `--issues`)               |
| `--title <text>`       | `-t`  | Report title                                         |

If none of `--file`, `--issues`, or a task description is provided, prompt the user:
> Please provide a task description, `--file <path>`, or `--issues <nums> --repo <owner/name>`.

**Task categories** (`--type`, or auto-detected when omitted):

- `coding` — feature work, bug fixes, tests, refactors (default tiered PERT model).
- `brainstorm` — pure ideation and design exploration.
- `research` — audits, investigations, OSS comparisons, citation/source-grounded work. Research-grounded brainstorms (citation, OSS, benchmark, source, or landscape signals) route here instead of the flat brainstorm band.
- `config` — deploys, infra, CI/CD, runbooks, monitoring, SRE.
- `documentation` — API docs, guides, README changes, changelogs.
- `frontend` — UI/page work (content patches use 15/25/40; page builds use 40/60/90).
- `app_dev` — app shells and desktop/mobile builds (cold generic L-style prior; use modifiers for warm or highly specified work).

#### For `/estimate validate`

The argument after `validate` is the observation YAML file path. Optionally pass `--db <path>` if provided.

#### For `/estimate calibrate`

Optionally pass `--db <path>` if provided. Default: `~/.agent-estimate/calibration.db`.

### 3. Run the command

Execute the CLI via Bash, passing the task description as one quoted argument:

```bash
agent-estimate estimate "Add login button"
agent-estimate estimate --file tasks.md
agent-estimate estimate --issues 1,2,3 --repo org/name
agent-estimate estimate --config custom.yaml "Add login button"
agent-estimate estimate --format json "Add login button"
agent-estimate validate observation.yaml
agent-estimate validate observation.yaml --db ~/.agent-estimate/calibration.db
agent-estimate calibrate
agent-estimate calibrate --db path/to/db
```

Capture stdout and stderr. If the command exits non-zero, display the error message to the user.

If `agent-estimate` is not installed, say so and point the user to the [install steps](https://github.com/kiloloop/agent-estimate#manual). Do not make up an estimate in its place.

### 4. Display output

Display the CLI output directly to the user. No post-processing — the CLI handles formatting.

JSON output, `validate` and `calibrate` results, and errors: show them first, with no summary above them.

Estimate reports: open your answer with the tool's own expected time and range, even if you would plan for a different number. Put any view of your own after the tool's results, and say that it is yours. If the user asks for your own guess, give it.

## Examples

```
/estimate Add a login page with OAuth
→ agent-estimate estimate "Add a login page with OAuth"

/estimate --file spec.md
→ agent-estimate estimate --file spec.md

/estimate --issues 1,2,3 --repo myorg/myrepo
→ agent-estimate estimate --issues 1,2,3 --repo myorg/myrepo

/estimate --config agents.yaml --format json "Refactor auth module"
→ agent-estimate estimate --config agents.yaml --format json "Refactor auth module"

/estimate validate results/sprint1.yaml
→ agent-estimate validate results/sprint1.yaml

/estimate validate results/sprint1.yaml --db ~/.agent-estimate/calibration.db
→ agent-estimate validate results/sprint1.yaml --db ~/.agent-estimate/calibration.db

/estimate calibrate
→ agent-estimate calibrate
```

## Observation YAML format (for `/estimate validate`)

```yaml
task_type: feature
estimated_minutes: 45.0
actual_work_minutes: 52.0
actual_total_minutes: 60.0
file_count: 3
line_count: 120
test_count: 5
execution_mode: single
review_mode: standard
review_overhead_minutes: 8.0
modifiers:
  spec_clarity: 1.0
  warm_context: 0.9
```

## Notes

- Requires the `agent-estimate` CLI ([install steps](https://github.com/kiloloop/agent-estimate#manual)). `--issues` also requires the GitHub CLI (`gh`), signed in.
- Default config uses bundled `default_agents.yaml`. Pass `--config` to override agent definitions.
- `--review-mode` defaults to `standard` (15 m additive; clean 2x-LGTM). Use `complex` (25 m) for involved or security-sensitive review, `3-round` (35 m) for explicit 3-round cross-agent review, or `none` for self-merge workflows.
- JSON output is available via `--format json`.
- Over-threshold warnings compare friction-adjusted work only against provenance-labeled registry values. The shipped values are local reliability policy (unmeasured), not published METR horizons. Current model keys: `fable_5_2` (90 m), `fable_5_1` (90 m), `opus_5_6` (90 m), `opus_5_5` (90 m), `gpt_6_3_astra` (90 m), `gpt_6_2_astra` (90 m), `gpt_6_astra` (90 m), `gpt_6_2_sol` (60 m), `gpt_6_1_sol` (60 m), `gpt_6_sol` (60 m), `sonnet_5_6` (30 m), `sonnet_5_5` (30 m), `gpt_6_1_terra` (30 m), `gpt_6_luna` (15 m), `haiku_5_5` (15 m), `haiku_4_5` (15 m). Earlier keys (`opus_4_x`, `opus_4_7`, `opus_4_6`, `opus`, `sonnet_4_6`, `gpt_5` through `gpt_5_5`) remain accepted.
- Duration priors draw on 33 internal coding dispatches and 6 brainstorm dispatches; the report states that the estimate pipeline applies no SQLite calibration-store feedback.
