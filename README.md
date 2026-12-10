# LLM Benchmark

Tests LLMs in selectable task groups and shows the results as a clear HTML report with a
direct comparison between the tested models:

- **Physics & Animation** – creative single-file HTML/JavaScript animations (springs, rain on
  an umbrella, fractal tree, starling murmuration, melting glacier, ant colony), executed and
  measured in a real headless browser.
- **Coding** – Python and PHP programming tasks checked against hidden acceptance tests:
  build a solution, extend it with a feature, debug complex legacy code, and refactor old
  code into clean, modern code following the SOLID principles.
- **Texting** – six deterministically verified texting tasks: constraint rewrite (exact
  counts + acrostic), cross-thread extraction with relative dates and arithmetic, budgeted
  faithful summary, double-lipogram de-escalation, multi-question thread reply, and
  minimal-diff editing.
- **Reasoning** – six complex, deterministically verified reasoning tasks: constraint
  scheduling, exact knapsack optimization, exact program-output
  prediction, counterexample search, Killer Sudoku (14 sum-cages,
  no givens) and exact permanent counting of an 8×8 matrix. Answers are JSON with
  verifiable intermediate steps; the process quality enters the quality factor like code
  quality does.
- **Agents & Tool Use** – three multi-step tool-calling tasks against deterministic mock
  environments: reorganize a filesystem (move/rename/delete + manifest), repair a record
  store (derive fields, normalize types, deduplicate, write an audit record) and book six
  meetings at the exact cost optimum under capacity/slot/budget constraints. The model
  works through OpenAI-style function calls; the checker verifies the real final
  environment state, call validity and budgets – the model cannot fake the result.
- **Long Context** – three tasks over generated ~62k-token documents that test whether the
  advertised context window holds up in depth: multi-needle retrieval with near-miss
  entities, cross-reference joins over four distant sections, and strict state tracking
  over 700 ordered mutations with checkpoints. Answers are exact-match JSON against
  offline ground truth. Note: every attempt re-sends the full document, so this group
  costs noticeably more input tokens than the others.

Which groups run is chosen per test in the "New test" drawer; results are browsed per group
via tab badges above the report views.

## What the report looks like

Two tested models (here `demo-fast-coder` and `demo-slow-thinker`) side by side.
Above the views, pill badges switch between the tested task groups (e.g. Physics & Animation
and Coding); every view below follows the active group. The interface is organized into five
tabs: Overview, Compare, Tasks, Live, History (Live only exists for browser-based groups).

**Overview** – callouts (best quality, best effective price, fastest output),
a ranking by quality factor and a scatter plot of token usage vs. quality factor:
equal point sizes, total cost in $ and total duration in s as a label at each point,
target zone bottom right (high quality with few tokens):

![Overview with ranking and token scatter](docs/screenshot-uebersicht.png?v=5)

**New test** – the drawer (right) with the attached test-control panel: the configured
providers appear as compact chips (two per row, equal size, balance badge where the provider
offers one), below them the merged model list of all providers, the task groups and the
options; pick up to 4 models, toggle the groups, then start:

![New test drawer with provider chips, model selection, group cards and options](docs/screenshot-test-drawer.png?v=5)

Clicking a provider chip opens its details – masked key, balance, Base URL – with "change"
and "remove"; the key editor (key + Base URL) opens in the same place:

![Provider chip expanded with key, balance and Base URL](docs/screenshot-test-provider.png?v=5)

**Metric comparison** – grouped, collapsible table (Function, Code quality,
Browser & a11y, Economics) with all metrics, best value marked green,
ⓘ icons explain every metric on hover:

![Direct comparison of two models](docs/screenshot-vergleich.png?v=5)

**Task matrix** – screenshot, functional quality, code quality, tokens, time
and effective price per task and model; clicking a cell opens the detail drawer
with frames, metrics, attempt history and code:

![Task matrix with screenshots per model](docs/screenshot-matrix.png?v=5)

**Live comparison** – both animations run sandboxed side by side in the browser,
task selectable via dropdown:

![Live comparison of two animations](docs/screenshot-live.png?v=5)

**Detail drawer** – result (frames + check pills), metrics with ⓘ explanations,
attempts as a timeline with error messages and code, star rating and live preview:

![Detail drawer with metrics](docs/screenshot-drawer.png?v=5)

## What is measured

A complete explanation of all formulas, raw values and limits lives in
[details.md](details.md).

- **Functional quality**: automatic check in a real headless browser (Chromium via CDP)
  - 40% error-free (no JS errors/exceptions)
  - 20% visible content (screenshot is not empty/single-colored)
  - 40% animation (two screenshots seconds apart differ visibly)
  - additionally: FPS, screenshots, live preview and the generated code in the report
- **Coding tasks (Python & PHP)**: hidden acceptance tests instead of a browser check
  - Build + feature chains: phase 2 runs on the model's own phase-1 code; the phase-2 suite
    contains all phase-1 tests as regression plus new feature tests
  - Legacy debugging: six planted defects per language; probe tests measure debug precision
  - Refactoring: behavior-preserving rewrite into modern SOLID code; a heuristic SOLID score
    (0–100) enters code quality 50/50 together with the general static score
  - Python checks: `checks/python/` (AST static analysis: unused imports/locals, mutable
    defaults, `== None`, bare/swallowed excepts, late binding, complexity, duplication,
    security, SOLID structure, type coverage)
  - PHP checks: `checks/php/` (`php -l` + tokenizer: unused `use`, locals, `== null`, empty
    catch, static state, reference closures in loops, complexity, security, SOLID structure)
  - Correction loops are driven by the failed hidden tests (names + tracebacks, never the
    test source); every attempt is logged like browser attempts
  - Functional quality = share of passed hidden tests; the quality factor keeps the same
    60% functional / 40% static weighting, so coding results feed ranking, token scatter
    and comparison exactly like the physics results
- **Reasoning, Texting, Long Context & Agents tasks**: deterministic JSON verification
  (`checks/reasoning/`, `checks/texting/`, `checks/context/`, `checks/agents/`) against
  hidden reference answers or the recorded final environment state; functional quality =
  share of passed checks, and the share of verified intermediate steps (process quality)
  enters the quality factor in place of static code quality (same 60% / 40% weighting).
  Agents tasks run a tool loop (max. 24 API rounds and a per-task tool-call budget);
  invalid calls, budget overruns and a missing final answer cost checks
- **Static code quality**: separate check on the actually executed `candidate.html`
  - ESLint with `@eslint/js`, `eslint-plugin-html`, `eslint-plugin-sonarjs` and
    `eslint-plugin-no-unsanitized`: JS errors, unused variables, complexity,
    nested blocks, unsafe DOM sinks, `eval`/`new Function`
  - HTML-Validate: HTML5 structure, required attributes, WCAG rules
  - Stylelint with `postcss-html`: CSS errors, invalid values, duplicates
  - jscpd: duplicates within the solution
  - Prettier: formatting, informational only
  - Score: errors weighted 4x, warnings 0.5x, security high an additional 8x/medium an
    additional 4x, normalized to 1000 lines of code (minimum basis 60 lines);
    100% = no weighted violations. The raw values (errors, warnings, security,
    complexity, duplication) are also shown in the report.
- **Accessibility**: `axe-core` in the rendered DOM, separated into critical/serious/
  moderate/minor. Canvas content itself cannot be checked.
- **Performance**: long tasks, p50/p95/p99 frame time, JS heap, DOM nodes, layouts and
  script duration from the Chrome DevTools Protocol. Machine-dependent, therefore only
  comparable within the same run.
- **Tokens**: prompt/output tokens per task and in total (from API usage, otherwise
  estimated and marked with `~`)
- **Speed**: API time, browser check, static analysis, total time, output tokens/s
- **Corrections**: if the browser check fails, the model receives the error message and
  must fix it (max. `--max-corrections`, default 3). Every attempt is counted and logged
  with tokens/time/result.
- **True parallelism**: each of up to 4 models runs in its own worker thread with its own
  persistent HTTP keep-alive connection to the API (one TLS handshake per model instead
  of per request). Connections are never shared between threads, there are no common
  locks on the request path – requests do not hinder each other.
  Proof: `python3 tests/parallel_check.py` (mock OpenRouter server measures concurrency,
  connection count, wall time and latency inflation; phase B runs the complete pipeline
  with 4 parallel browser checks).
- **Cost per task and model**: prefers the real billing from the API response
  (OpenRouter `usage.cost`), otherwise the `/generation` endpoint (`total_cost`), otherwise an
  estimate from the cached model prices of the provider (prompt/completion per Mtok, marked with `~`).
  Corrections count into the task cost. Displayed in: detail drawer, attempt history,
  matrix, compare (avg per task + sum per model), run row and live comparison.
- **Quality-adjusted cost**: raw price per 1M tokens is offset against the measured
  output quality:
  - Quality factor = 60% functional quality + 40% static code quality,
    minimum 10%, maximum 100%
  - Model value = unweighted mean of the task factors (consistent with the displayed
    metric means)
  - Raw price / 1M tokens = cost / prompt and output tokens
  - Effective price / 1M tokens = raw price / quality factor
  - Surcharge = 1 / quality factor
  - Cost per success = total cost / number of functionally successful tasks
  - A11y and performance do not enter the cost factor. Security is already included in
    the static score. This is a model calculation, not measured labor cost. For old runs
    without static values only functional quality is used, marked with `*`.

## Requirements

- Python ≥ 3.10 (standard library, no packages needed; the Python coding checks use
  `match` statements and modern type syntax)
- PHP CLI for the Coding group's PHP tasks (the Docker image ships PHP 8.5 via the sury
  repository; without a local `php` binary the PHP tasks cannot run, while Physics,
  Python, Reasoning, Texting, Agents and Long Context still work)
- Node.js ≥ 22.22.2 (ESLint 10 and Stylelint 18 require this version)
- npm dependencies: `npm install` (ESLint, HTML-Validate, Stylelint, axe-core, jscpd, Prettier)
- Chromium/Chrome: found automatically (Playwright cache `~/Library/Caches/ms-playwright`,
  `/Applications/Google Chrome.app`, …). If no browser is present, install one with
  `npx playwright install chromium`. Alternatively set `CHROME_PATH=/path/to/binary`.
- CA certificates for HTTPS: the Docker image installs `ca-certificates`. If the trust
  store is still missing (e.g. minimal Python installations), the code automatically
  loads an existing system bundle (`/etc/ssl/cert.pem`, `/etc/ssl/certs/ca-certificates.crt`,
  `/etc/pki/tls/certs/ca-bundle.crt`).

## Docker (recommended)

```bash
docker compose up -d --build
```

Then open **http://127.0.0.1:8790** – everything else happens in the browser.

### Start with automatic browser opening (Windows, macOS, Linux)

```bash
python3 start.py              # like docker compose up (foreground) + browser once ready
./start.sh                    # same via wrapper on macOS/Linux
start.cmd                     # same via wrapper on Windows
python3 start.py --detached   # up -d, open browser, launcher exits
python3 start.py --no-open    # without browser automation
```

The launcher runs `docker-compose up` (or `docker compose up`), waits until
http://127.0.0.1:8790/ responds (including image build, up to 600 s) and then opens the
page in the **system default browser** – via Python's `webbrowser` module on Windows,
macOS and Linux. `--port` and `--timeout` adjust the wait target and patience.

Note: a plain `docker compose up` cannot open the host browser: the container is
isolated from the host's desktop session and Compose has no host hooks. The browser
automation therefore lives in the host-side launcher.

At startup the container prints visibly under which address it runs
(`docker compose logs` or `docker logs`):

```
Server gestartet:
  Bind:            0.0.0.0:8790
  IP (Container/Netz): http://172.18.0.2:8790
  Lokal (Host-Mapping): http://127.0.0.1:8790
  Hostname:        <container-id>
```

The same address is shown in the footer line of the web interface (server info).

1. In the "New test" drawer (right) click the dashed chip of a provider without a key
   (`+ MiniMax`, `+ DeepSeek`, `+ Alibaba Cloud`, `+ Z.ai`, `+ Moonshot AI`, `+ OpenRouter`), enter the key and
   press "Save key". Keys are stored server-side in the volume (chmod 600); configured
   providers show a green chip with their account balance where the provider offers a
   balance endpoint. A click on the chip opens the details (masked key, balance, Base URL)
   with "change" and "remove"; the Base URL can be adjusted in the key editor (needed for
   Token Plan Team Edition, whose Base URL is account-specific).
2. Select up to 4 models in the searchable dropdown – models of all configured providers
   appear in one list, each tagged with its provider – choose the task groups via the group
   cards (Physics & Animation, Coding, …) → "Start test".
   The runs execute in parallel inside the container (including headless Chromium for
   the browser checks), progress is shown live, afterwards the results stand side by side.
3. Running tests can be stopped at any time via **"Cancel test"** in the progress panel:
   open API connections and browser check processes are terminated immediately,
   already finished tasks remain as a partial run with an "Aborted" badge.
4. After successful completion the test drawer closes automatically and the
   **overview** shows the new results; a toast confirms completion.

Results, screenshots, configuration and model cache live in the volume `llmbench-data`
and survive container restarts and updates (`docker compose up -d --build`).

**Security note:** the container server listens on 0.0.0.0, the port mapping in
`docker-compose.yml` exposes it to the host. Whoever reaches the port can set the key
and start tests at your expense. Run locally only or behind an authenticated reverse
proxy; change the mapping to `127.0.0.1:8790:8790` if needed.

## Usage (without Docker)

```bash
npm install                                         install Node dependencies
python3 bench.py config --api-key sk-or-v1-…       store OpenRouter key (config.json, chmod 600)
python3 bench.py config --provider deepseek --api-key sk-…   store DeepSeek key (also: minimax, qwen_tokenplan, glm, kimi)
python3 bench.py config                            show all provider configurations (keys masked)
python3 bench.py models                            load + cache model lists of all configured providers
python3 bench.py serve                             report + test control in browser (port 8790)
python3 bench.py selftest
python3 bench.py demo
python3 bench.py run --model gpt-4o-mini
python3 bench.py run --models openai/gpt-4o,anthropic/claude-sonnet-4,google/gemini-2.5-pro,meta-llama/llama-4-maverick
python3 bench.py run --model llama3.1 --base-url http://localhost:11434/v1 --api-key dummy
python3 bench.py run --model my-model --tasks fractal_tree,murmuration --max-corrections 5
python3 bench.py run --model my-model --tasks py_sheet,py_debug,py_refactor,php_sheet,php_debug,php_refactor
python3 bench.py run --model my-model --tasks r_roster,r_knapsack,t_rewrite,t_extract
python3 bench.py run --model my-model --tasks a_files,a_records,a_booking
python3 bench.py run --model my-model --tasks c_needle,c_crossref,c_statetrack
python3 bench.py run --model my-model --timeout-min 5          skip tasks hanging longer than 5 minutes
python3 bench.py run --provider deepseek --model deepseek-flash
python3 bench.py run --models "deepseek::deepseek-flash,qwen_tokenplan::qwen4-max,minimax::MiniMax-M4"
python3 bench.py run --models "glm::glm-5.4,kimi::kimi-k3.1-pro"
python3 bench.py report
node quality.mjs /path/to/candidate.html                 run the static check manually
```

In serve mode keys can also be set/changed/removed per provider directly in the web UI without CLI.

**Test Export** – the topbar button „Test Export" (next to „Neuer Test", disabled while there are
no results) exports all runs as a single self-contained interactive HTML file that looks exactly
like the benchmark and works offline by double-click. CSS, JS and data are inlined and all
screenshots are embedded as Base64 (`/api/export`). In the exported file the test/export buttons
are replaced by a „Test Export" badge.

**Recommended path (dropdown + parallel tests):**
1. `python3 bench.py config --api-key sk-or-v1-…` (key from openrouter.ai/keys) – or
   `--provider minimax|deepseek|qwen_tokenplan` with the matching key, or add keys in the web UI
2. `python3 bench.py serve`
3. Open http://127.0.0.1:8790 → in the "New test" drawer (right) select up to 4 models in
   the searchable dropdown → "Start test". The runs execute in parallel, progress is
   shown live per model, afterwards the results appear automatically side by side
   (comparison table, screenshot matrix and live comparison of the animations).

Without an API key the drawer offers a "Start demo test" button (simulated models,
real browser and static checks). Double-clicking `web/index.html` remains pure view mode.

- `run`: real LLM via an OpenAI-compatible chat completions API.
  Provider: `--provider openrouter|minimax|deepseek|qwen_tokenplan|glm|kimi` (default openrouter) or per model
  as prefix `provider::model-id` in `--models`.
  Key/base URL for OpenRouter: `--api-key`/`--base-url` > `config.json` > `OPENAI_API_KEY`/`OPENAI_BASE_URL`;
  other providers: `--api-key`/`--base-url` > `config.json` > `MINIMAX_API_KEY`/`DEEPSEEK_API_KEY`/
  `GLM_API_KEY` (or `ZAI_API_KEY`)/`KIMI_API_KEY` (or `MOONSHOT_API_KEY`)
  resp. `TOKEN_PLAN_API_KEY` (or `QWEN_TOKEN_PLAN_API_KEY`).
  Alibaba Cloud requires a key starting with `sk-sp-` and uses
  `https://token-plan.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1` (Personal Edition);
  Team Edition uses an account-specific Base URL from the console, configurable via
  `--base-url` or the Base URL field in the web UI.
  `--models` accepts up to 4 comma-separated IDs and tests them in parallel – also mixed across providers.
- `demo`: two simulated models with real browser checks and a real correction loop,
  but without an API key. Demo runs are marked with a "Demo" badge and always included;
  they cover the physics group only.
- `selftest`: verifies browser and static checker against the six reference animations.
- `report`: rebuilds `data.js` in the project root from all `results/*.json`.
- `serve`: local server (127.0.0.1 only) with report and API (`/api/config`, `/api/models`,
  `/api/run`, `/api/jobs`, `/api/export`). On port collision: `--port 8791`.

## Providers

| Provider | id | Base URL (default) | Key | Balance | Temperature |
| --- | --- | --- | --- | --- | --- |
| OpenRouter | `openrouter` | `https://openrouter.ai/api/v1` | `sk-or-v1-…` | yes (`/credits`) | any |
| MiniMax | `minimax` | `https://api.minimax.io/v1` (chat: `/text/chatcompletion_v2`) | – | no (console only) | (0, 1] |
| DeepSeek | `deepseek` | `https://api.deepseek.com/v1` | `sk-…` | yes (`/user/balance`) | [0, 2] |
| Alibaba Cloud | `qwen_tokenplan` | `https://token-plan.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1` | `sk-sp-…` (required) | no (API needs AccessKey signing) | [0, 2) |
| Z.ai (GLM) | `glm` | `https://api.z.ai/api/paas/v4` | `id.secret…` | no (console only) | [0, 1] |
| Moonshot AI (Kimi) | `kimi` | `https://api.moonshot.ai/v1` | `sk-…` | yes (`/users/me/balance`) | fixed at 1.0 (not sent) |

- **Model lists** are fetched live per provider (`GET /models`) and cached for 24 h;
  "Reload models" in the drawer or `python3 bench.py models --refresh` fetches them again.
  A provider that returns no models or an error shows a warning instead of an empty list.
  Z.ai has no models-list endpoint, so its catalog (glm-5.4, glm-5.3, glm-5.3-flash,
  glm-5.3-flashx, glm-5.2) is built from the documented model list.
- **Costs**: prices come from the provider list when it contains them, otherwise from
  documented defaults (MiniMax, DeepSeek, Z.ai, Moonshot AI). Where no price is known – e.g. Alibaba Cloud Token
  Plan, which bills in Credits – the report shows `–` instead of a wrong `$0.00`.
- **Truncated answers** (`finish_reason: length`) are reported as an explicit error instead of
  being scored as "no code found".
- **Temperature** is validated per provider (CLI and API answer with the allowed range).
  Moonshot AI fixes `temperature` at 1.0 server-side and rejects other values, so the parameter
  is omitted from Moonshot AI requests and the temperature setting has no effect there.
- **Z.ai** keys are created as "Standard API Key" at
  [z.ai/manage-apikey/apikey-list](https://z.ai/manage-apikey/apikey-list) (pay-as-you-go,
  format `id.secret`); Coding Plan keys use a different endpoint and are not meant for this
  API. China alternative: Base URL `https://open.bigmodel.cn/api/paas/v4` with a key from
  [open.bigmodel.cn/usercenter/apikeys](https://open.bigmodel.cn/usercenter/apikeys).
- **Moonshot AI** keys come from [platform.kimi.ai/console/api-keys](https://platform.kimi.ai/console/api-keys).
  China alternative: Base URL `https://api.moonshot.cn/v1` with a key from platform.kimi.com
  (keys are not interchangeable between the two platforms).
- **Alibaba Cloud** requires a key starting with `sk-sp-`; Personal Edition uses the
  Base URL above, Team Edition an account-specific Base URL from the console (set it in the
  key editor or via `--base-url`). Note: Alibaba documents Token Plan keys for AI coding
  tools – custom applications and automated scripts are outside the permitted scope and can
  lead to a key ban.

## Languages

The report supports **German, English, Spanish and French**. The language can be switched in the
top right menu and is stored in the browser. On first visit the browser language is used
if supported; otherwise the report starts in German. All static texts, info boxes, status
messages and dynamic labels are translated. Technical linter messages and generated code
remain unchanged.

## Report features

- Five tabs: Overview, Compare, Tasks, Live, History; model chips in the toolbar select
  any number of tested LLMs for all views, selection is persisted
- Task group badges above the views (Physics & Animation, Coding, …): switch the active
  group; ranking, scatter, compare, matrix and history follow it; Live is hidden for
  non-browser groups
- "New test" drawer: group cards with on/off switches, task list tooltips and a rough runtime
  guide in rounded-up minutes (measured average per task × tasks × selected models, or a
  documented fallback); only selected groups run
- Attached "Test control" side panel left of the drawer: selected model chips, options,
  start button and live job progress at a glance; while a job runs the key buttons, model
  selection, group switches and options are locked and unlock after completion/cancel
- Overview: callouts, ranking by quality factor and token scatter
  (tokens sum vs. factor, total cost and total duration as label at the point,
  equal point sizes, target zone)
- Test drawer ("New test", right) with compact key management for OpenRouter, MiniMax,
  DeepSeek, Alibaba Cloud, Z.ai and Moonshot AI: every provider is one chip, two per row, all chips the
  same size with the balance badge and the `⋯` at identical positions; providers without a
  key are dashed. A click on a chip opens the details (masked key, balance, Base URL) with
  "change"/"remove", the key editor (key + Base URL) opens in the same place. The chip layout
  never shifts, whether the details or the key editor are open or closed
- Balance badges: OpenRouter (`/credits`), DeepSeek (`/user/balance`, shown with `$` for
  USD accounts) and Moonshot AI (`/users/me/balance`, USD) display the account balance; MiniMax,
  Alibaba Cloud and Z.ai have no
  balance endpoint for regular API keys, so no badge is shown there
- Searchable model dropdown with the merged catalog of all configured providers, each model
  tagged with its provider, max. 4 at once; "Reload models" fetches all lists again
  (otherwise cached for 24 h); a provider whose list request fails shows a warning instead of
  an empty list; the selected models stay visible as removable chips regardless of search
  filter or scroll position
- Options (quick check, max corrections, temperature, per-task timeout in minutes – each with
  an ⓘ explanation), live progress per model (pulsing dot, animated bar) and automatic
  reloading of results; after successful completion the drawer closes and the overview shows
  the new results
- Per-task timeout (default 15 min, `0` = off): a watchdog aborts a hanging task –
  including its running API request – after the limit, marks it as a timeout error and
  continues with the next task; also available as `--timeout-min` (CLI) and `timeout_min`
  (API). Applies to physics and coding tasks alike. Timeout/errored tasks count as 0 % in
  the quality factor, so a model with one passed task and five timeouts cannot take rank 1;
  manually cancelled (aborted) runs stay excluded from the factor entirely
- Test options (quick check, max corrections, temperature, timeout) persist across runs,
  drawer reopens and page reloads (localStorage); while a job runs they are disabled but
  remain visible with their configured values
- Compare: grouped, collapsible table with all metrics, including the tool metrics
  (lint errors/warnings per 1000 lines, security high, complexity hints, duplication);
  best value marked green
- Task matrix with screenshots per model and task; click opens the detail drawer
- Detail drawer with tabs: Result (two frames + check pills + errors/warnings),
  Metrics (grouped, incl. a11y and performance values, static/a11y findings),
  Attempts (timeline with error messages and code per attempt), Code (final solution);
  plus star rating and a jump into the live preview
- Live comparison: up to 4 animations side by side in sandboxed iframes, task selectable
  via dropdown. The iframes are only rendered while the Live tab is active: this saves
  CPU (no hidden animations) and avoids Firefox DevTools security messages
  ("may not load or link to file:///") that Firefox emits when attaching to a page
  that already contains sandboxed null-principal frames
- History: compact run table (time, model, avg quality, avg code, raw cost, effective
  $/Mtok, status); expanding a row shows the run's tasks and opens the drawer
- Own 1–5 star rating per task in the drawer (stored locally in the browser);
  subjective addition, does not enter formulas or the comparison
- ⓘ info icons on all metrics (compare table, ranking, drawer, history columns,
  matrix meta) and on the test options: hover or keyboard focus shows an explanation;
  the boxes are aligned to the viewport and never clipped
- Cancel button in the job panel stops running tests immediately (incl. browser
  processes); partial results are stored with an "Aborted" badge; on cancel the drawer
  stays open
- Server address (IP/port/bind/hostname) at startup in the log and in the footer line
  of the interface
- "Delete tests" in the main page toolbar (right-aligned with the "New test" button)
  and in the test drawer, with confirmation right next to it: removes all runs,
  screenshots and ratings and restores the first-start state – the API key is kept.
  While a test is running the reset is rejected (cancel first).
- Without an API key the test drawer shows per-provider rows with "Add key" and a link to
  the provider's key page explaining that real tests need a key
- Language top right (DE/EN/ES/FR), persisted; on first visit browser language, else German

## First checkout (without data)

`data.js`, `results/`, `web/shots/`, `config.json` and `models_cache.json` are excluded
via `.gitignore` and do not land in the repository. The application also starts without
these files: it shows the empty state ("No results yet").
`serve` or the Docker container generate `data.js` at startup automatically from the
(existing or new) runs; in `file://` mode the notice with the start commands appears
until the first `python3 bench.py report`/`demo`/`run`.

## Files

```
bench.py        runner, API connection, correction loop, parallel tests, server, costs, result management
checker.mjs     headless browser check via CDP (errors, content, animation, FPS, a11y, performance, screenshots)
quality.mjs     static check (ESLint, HTML-Validate, Stylelint, security, jscpd, Prettier)
eslint.config.mjs  ESLint rules for generated HTML/JS solutions
package.json    Node dependencies and start scripts
package-lock.json  pinned Node dependencies
tasks.py        task prompts: six physics animations + six coding tasks (Python/PHP build,
                feature, debug, refactor) + six reasoning + six texting + three agents
                + three long-context tasks
                + reference/demo animations
checks/         hidden acceptance tests and static analyzers for Python and PHP,
                deterministic JSON verifiers + reference answers for Reasoning/Texting/Context,
                mock environments + state verifiers for Agents (agents/environment.py)
config.json     provider configuration (OpenRouter api_key/base_url, providers.{minimax,deepseek,qwen_tokenplan,glm,kimi}), local with chmod 600
models_cache.json  cached model lists per provider (24 h, versioned)
results/        one JSON per run (raw data)
data.js         generated report data (rebuilt by report/serve/run from results/)
web/            report (index.html, style.css, app.js, i18n.js, shots/)
tests/parallel_check.py  proof of independent parallelism (4 concurrent API requests)
start.py        cross-platform launcher: docker compose up + default browser once ready
start.sh / start.cmd  wrappers for macOS/Linux and Windows
docs/           screenshots for this README
Dockerfile      node:22.22.2 + python3 + php8.5-cli (sury) + chromium, server on 0.0.0.0:8790
docker-compose.yml  port mapping + volume llmbench-data for persistence
LICENSE         MIT license
details.md      detailed explanation of all metrics and formulas
```

Delete everything and start over: `rm -rf results web/shots data.js && python3 bench.py report`

## License

This project is licensed under the MIT license. Copyright (c) 2026 Panagiotis Michailidis.
The full license text is in [LICENSE](LICENSE).
