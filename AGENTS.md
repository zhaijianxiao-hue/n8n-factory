# AGENTS.md

## ⚠️ Knowledge Base

**All agents MUST read these files before working:**

1. `PROJECT_STATUS.md` - 当前阶段、下一行动和阻塞状态
2. `KNOWLEDGE.md` - n8n 核心知识和通用规则（精简版）
3. `LEARNINGS.md` - **踩坑记录和避坑指南**（新增）
4. `workflows/*/KNOWLEDGE.md` - 产品专属知识

### 踩坑记录规则（重要）

**发现新踩坑时，必须登记到 `LEARNINGS.md`：**

格式：
```
### X. [踩坑标题]
**问题**: ...
**根因**: ...
**解决**: ...
**预防规则**: 新会话如何避免
```

**示例踩坑**:
- n8n Docker 调用同机服务不能用 `localhost`，必须用宿主机 IP
- If node V2 字符串比较需 `caseSensitive: true`
- Set node V3.4 数组必须声明 `type: "array"`

If you add new patterns or discoveries, **update appropriate files:**
- 通用知识 → `KNOWLEDGE.md`
- 踩坑记录 → `LEARNINGS.md`
- 产品专属 → `workflows/*/KNOWLEDGE.md`

## 📦 Project Skills

### n8n Workflow Management (REQUIRED)

**For ALL n8n operations, use the `n8n` skill:**

```bash
# List workflows
python -m n8n list-workflows

# Get workflow details
python -m n8n get-workflow --id <workflow-id>

# Validate workflow
python -m n8n validate --id <workflow-id>

# Test workflow
python -m n8n dry-run --id <workflow-id> --data-file test.json

# Analyze performance
python -m n8n analyze --id <workflow-id>

# Activate/Deactivate
python -m n8n activate --id <workflow-id>
python -m n8n deactivate --id <workflow-id>
```

**Skill capabilities:**
- Workflow CRUD via n8n API
- Structure validation and testing
- Execution monitoring
- Performance optimization with scoring
- Test suite execution and reporting

**Documentation:** See skill docs at `~/.agents/skills/n8n/SKILL.md` or run `skill info n8n`

**⚠️ DO NOT:**
- Use manual curl commands for n8n API
- Hand-craft workflow JSON without validation
- Create workflows without testing

**Always use the skill for:**
- Workflow creation and updates
- Execution monitoring
- Performance analysis
- Validation before deployment

## Purpose

- This repository is an `n8n` workflow factory for building, testing, and deploying workflow-based automations.
- The current active product is `workflows/po-parser`, which parses purchase-order PDFs and exposes a small FastAPI service for n8n HTTP nodes.
- Agents should optimize for small, targeted edits and preserve existing repository structure.

## New Session Bootstrap

If you are starting fresh in this repository and need to become productive quickly, do this in order:

1. Read this `AGENTS.md` completely.
2. Read root `PROJECT_STATUS.md` completely.
3. Read root `KNOWLEDGE.md` completely.
4. Read the specific product README before editing product files.
   - For the current primary product, read `workflows/po-parser/README.md`.
5. If the task is about workflow behavior, inspect both:
   - `workflows/po-parser/workflow.json`
   - `workflows/po-parser/service/po_parser_service.py`
6. If the task mentions EVYTRA or customer-specific parsing, also inspect:
   - `workflows/po-parser/tests/test_evytra_profile.py`
   - `workflows/po-parser/tests/fixtures/evytra/extracted-linux.txt`
   - `workflows/po-parser/profiles/evytra.json`
   - `workflows/po-parser/schemas/po-output.schema.json`

Do not start by guessing from old docs or only reading `workflow.json`. The parser service contains customer-profile routing logic and many production issues only make sense when workflow JSON and service code are read together.

## Repository Layout

- `workflows/`: product-specific workflow implementations.
- `workflows/po-parser/workflow.json`: main n8n workflow definition.
- `workflows/po-parser/service/po_parser_service.py`: FastAPI service used by the workflow.
- `workflows/po-parser/tests/`: Python-based test and diagnostic scripts.
- `workflows/po-parser/schemas/`: JSON schema contracts for workflow output.
- `workflows/po-parser/config/`: product metadata and environment-oriented config.
- `scripts/`: documentation for build/deploy scripts; actual JS scripts are not currently present.
- `docs/`: architecture, development, and deployment docs.
- `test-pdfs/`: sample PDF inputs and generated output JSON.

## Instruction Files

- `AGENTS.md` is the canonical project instruction file for Codex and other coding agents.
- `CLAUDE.md` may exist as a Claude Code compatibility entrypoint, but project rules should be maintained here first.
- If `.cursorrules`, `.cursor/rules/`, `.github/copilot-instructions.md`, or product-level instruction files are added later, read them as tool- or scope-specific supplements and keep this file updated.

## Environment Expectations

- Node.js: `>=18` per `package.json`.
- Python: docs mention `>=3.9`; `workflows/po-parser/config/product.json` expects `>=3.10`.
- n8n: docs expect a local or reachable `n8n` instance for workflow import and manual testing.
- Optional local services include Ollama and PDF parsing dependencies.

## Server Access

- The n8n server is reachable from this workspace via SSH alias `n8n`.
- Use `ssh n8n` for interactive login from PowerShell.
- SSH key authentication is configured, so normal login does not require a password.
- Verified connectivity command:
  - `ssh n8n "hostname"` -> `prdn8n-virtual-machine`
- Current production parser service path:
  - `/opt/po-parser/po_parser_service.py`
- Current production systemd unit:
  - `po-parser.service`
- Current SMB workflow directories:
  - `/mnt/smb/po_pdfs/incoming`
  - `/mnt/smb/po_pdfs/review`
  - `/mnt/smb/po_pdfs/done`
  - `/mnt/smb/po_pdfs/error`
  - `/mnt/smb/po_pdfs/output`

- Current Exchange/EWS configuration:
  - Server: `mail.tcl.com` (resolves to `10.74.128.200`)
  - Login username: `yanan1.zhai@tcl.com`
  - Mailbox address (primary_smtp_address): `zhaiyanan@tianjin-pcb.com`
  - Password: stored in `po-parser.service` env vars (not committed)
  - EWS endpoint: `https://mail.tcl.com/EWS/Exchange.asmx`
  - exchangelib version: `5.6.0`
  - `/check-email` endpoint: `POST http://10.142.1.135:8765/check-email`
  - Default params: `days_back=1`, `max_emails=10`
  - Email PDF downloads to `/mnt/smb/po_pdfs/incoming`

## Current Production Targets

- Current main workflow ID:
  - `BCPYC0kDhe8s9fVJ`
- Current workflow name:
  - `PO-Parser - 采购订单PDF解析`
- Current parser base URL used by the workflow:
  - `http://10.142.1.135:8765`
- Current n8n base URL:
  - `http://10.142.1.135:5678`

These values are intentionally repeated here so a new session can immediately inspect, validate, or update the production workflow without rediscovering IDs and endpoints.

## Practical Rules For New n8n Work

- For workflow investigation or migration to NexCore, read
  `topics/n8n/workflow-migration.md`. The verified project-local skill is
  `.opencode/skill/n8n/SKILL.md` when the historical global skill path is absent.
- Treat the existing dry-run helper as an execution request with potential side
  effects, not a read-only diagnostic. Use historical execution includeData for
  investigation, redact credential-bearing parameters, and GET-verify lifecycle changes.

- For all real n8n operations, use the `n8n` skill first.
- Root `.env.local` stores the live local-only credentials for this workspace.
- Important environment naming mismatch:
  - the repository env file uses `N8N_URL`
  - some local tooling expects `N8N_BASE_URL`
  - map `N8N_URL` to `N8N_BASE_URL` for commands that require it
- Never commit `.env.local` or secrets.
- When updating workflows through the API, send only:
  - `name`
  - `nodes`
  - `connections`
  - `settings`
- On the current server, workflow updates use `PUT /workflows/{id}`, not `PATCH`.

## Production Debugging Shortcuts

- To inspect parser service health:
  - `ssh n8n "systemctl status po-parser --no-pager -n 30"`
  - `ssh n8n "journalctl -u po-parser --no-pager -n 80"`
  - `ssh n8n "curl -sS http://localhost:8765/health"`
- To inspect live workflow executions, use the n8n API and request `includeData=true` when you need node-level evidence.
- For PO-Parser specifically, many failures are only visible in execution node data, not in the top-level execution status.
- If the parser service works but the workflow still fails, inspect the last failed execution before editing code.

## Known Workflow Pitfalls

- `n8n-nodes-base.if` version 2 on the current n8n server can fail unless string conditions include `conditions.options.caseSensitive`.
- Do not force a single `If` node to route `success`, `review`, and `error` in one ambiguous split. Use a small decision tree instead.
- `n8n-nodes-base.set` version 3.4 is strict about value types:
  - arrays such as `warnings` must use type `array`
  - if typed as `object`, upstream side effects may still happen, but the execution can still end in error on the final node
- For PO-Parser, successful `/parse` does not guarantee successful workflow completion. Always verify file movement and the final output node.

## PO-Parser Working Model

- Keep one shared workflow for all customers.
- Put customer-specific parsing logic in `po_parser_service.py`.
- Detect customer profile from extracted text before extraction.
- Prefer deterministic parsing rules for stable layouts.
- Use `review` when extraction is structurally complete but contains business anomalies.
- EVYTRA is the current reference implementation for customer-profile parsing.

## Primary Commands

- Install Node dependencies: `npm install`
- Run configured linter: `npm run lint`
- Run configured Node test command: `npm test`

**n8n operations** — See 📦 Project Skills section above.

## Python Style

- Follow existing Python conventions in `workflows/po-parser/service/` and `workflows/po-parser/tests/`.
- Use `snake_case` for functions, variables, and module filenames.
- Use `PascalCase` for classes and Pydantic models.
- Prefer explicit type hints on function signatures, especially service-layer functions.
- Keep functions focused; split only when logic becomes hard to read.
- Prefer `Path` from `pathlib` for path composition, while tolerating existing `os.path` usage in touched files.
- Preserve UTF-8 behavior where files already contain Chinese text.

## Imports

- Group imports in this order: standard library, third-party, local modules.
- Keep one import per line unless the imported names are tightly related.
- Prefer direct imports over wildcard imports.
- Avoid introducing unused imports; this repository already has a few, so clean up only when touching the file.
- For typing imports, prefer explicit names such as `Optional` and `List` to match current style.

## Formatting

- Use 4 spaces for Python indentation.
- Use 2 spaces for JSON indentation.
- Keep line lengths readable; there is no enforced formatter config, so match surrounding style.
- Preserve existing docstring style when editing an existing file.
- Avoid reformatting entire files unless required for correctness or clarity.

## Naming

- Name workflow nodes by business action, not implementation detail.
- Name schema properties to match business payloads and workflow JSON keys.
- Prefer descriptive names such as `output_dir`, `source_file`, `customer_name`, `scan_directory`.
- Avoid abbreviations unless they are established domain terms like `PDF`, `PO`, `SAP`, `RFC`, or `LLM`.

## Types And Data Contracts

- Preserve schema compatibility with `workflows/po-parser/schemas/po-output.schema.json` unless the task explicitly changes the contract.
- When changing payload shape, update workflow JSON, service code, and schema together.
- In FastAPI code, prefer Pydantic models for request and response contracts.
- When returning JSON-like dicts, keep keys stable and predictable for n8n downstream nodes.

## Error Handling

- Fail fast for missing files, missing directories, and empty PDF content.
- In API code, prefer `HTTPException` with an appropriate status code for request failures.
- In scripts, it is acceptable to print diagnostics and exit early.
- When catching broad exceptions, include enough context for debugging and avoid silently swallowing errors.
- Prefer returning structured error details when a downstream n8n node needs to branch on status.
- Keep warnings separate from hard errors when partial extraction is acceptable.

## Behavioral Guidelines

These guidelines reduce common LLM coding mistakes. They bias toward caution over speed. For trivial tasks, use judgment.

### 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

### 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

### 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

### 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" -> "Write tests for invalid inputs, then make them pass"
- "Fix the bug" -> "Write a test that reproduces it, then make it pass"
- "Refactor X" -> "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] -> verify: [check]
2. [Step] -> verify: [check]
3. [Step] -> verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

## External Services

- `OLLAMA_URL` and `OLLAMA_MODEL` are environment-sensitive and should not be hardcoded in new code unless matching an existing local-only script pattern.
- Treat network calls to Ollama, SAP, SMB-backed paths, and n8n as integration points that may be unavailable during local verification.
- If a change depends on external connectivity, state clearly what could not be verified.

## File Safety

- Do not commit secrets, tokens, or private URLs into tracked files unless the user explicitly requests it.
- Prefer environment variables or n8n credentials for sensitive values.
- Sample outputs under `test-pdfs/output/` may contain business data; avoid rewriting them unless needed.

## Documentation Expectations

- Update docs when behavior, commands, or workflow structure materially changes.
- Correct mismatches between docs and code when they are in the area you are touching.
- If you discover a documented script that does not exist, call that out explicitly in your summary.

## Verification Expectations

- Verify the smallest meaningful scope first.
- For workflow-only edits, validate JSON structure and inspect node connections carefully.
- For service edits, run the narrowest relevant Python script or service startup command available.
- For schema-related edits, ensure keys and required fields remain aligned across JSON examples, schema, and code.
- Never claim lint/test/build success unless you actually ran the relevant command.

## Agent Working Style

- Start by reading the specific product directory you are changing.
- Prefer minimal diffs over speculative refactors.
- Preserve unrelated user changes in a dirty worktree.
- If repository instructions and runtime reality conflict, follow runtime reality and mention the discrepancy.
- When in doubt, leave a concise note in your final summary describing assumptions and verification gaps.

## Git workflow

- Default/base branch: `master`, tracking `origin/master` on GitHub.
- Prefer one independent task per worktree and task branch. Use `codex/<description>` for Codex-created branches.
- Do not commit directly to `master`; create a task branch and merge only after relevant verification. Direct pushes to `master` require explicit user authorization.
- Keep each commit coherent and limited to one product, service, or documentation concern. Do not combine unrelated concurrent work merely to make the tree clean.
- Autonomous local commits are not allowed unless the user explicitly requests a commit or publish operation.
- Do not push, merge, create a remote branch, or open a pull request unless the user explicitly authorizes that external action.
- Treat `master`, release branches, and any shared integration branch as protected/shared. Never force-push or rewrite their history.
- Before commit, run the narrowest relevant tests plus structural checks for changed workflow JSON. Before push, review the staged diff, confirm no secrets or customer business data are included, and verify the target branch and remote SHA.
- Concurrent chats and worktrees own their changes separately. Never stage, commit, reset, stash, or clean unrelated changes without explicit scope confirmation.
- When no commit is authorized, leave verified changes in the working tree and report staged, unstaged, and untracked state precisely.
