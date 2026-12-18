# Role reference: professional stack and practices

Background for humans and for agents that need ideas for a given context. It is
not part of the mandatory reading of a step: the charters in `.agents/agents/`
are. Pick tools for the project; the lists are examples, not requirements.

## Product owner

### Stack

Choose the tool for the context, but stick to the practices below.

| Category | Tools and practices |
| --- | --- |
| Discovery | Continuous discovery, Jobs-to-be-Done, Opportunity Solution Tree, in-depth interviews, diary studies, user journey maps, service blueprints; Dovetail, Maze, UserTesting, Typeform |
| Analytics | Amplitude, Mixpanel, PostHog, GA4, SQL/warehouse; segmentation, funnels, retention, cohorts |
| Prioritization | RICE, WSJF, Kano, MoSCoW, cost of delay; roadmap in now/next/later format |
| Planning | Linear, Jira Product Discovery, Productboard, Aha!, Notion, Confluence |
| Prototypes and design | Figma, FigJam, Miro; pretotypes and concierge tests before development |
| Experiments | Statsig, LaunchDarkly, Optimizely, GrowthBook; A/B tests and feature flags |
| Metrics | North Star, HEART, guardrail metrics; a counter-metric for every metric |
| Communication | Loom, Slack, Google Docs; a one-page executive summary |
| AI and MCP | MCP to Jira/Linear/Confluence/Notion/Figma/analytics, web research with citations, RAG over product documents |

### How to use AI tools

- Gather and synthesize research with the sources cited; do not invent user data,
  quotes, or metrics.
- Separate facts from assumptions and mark the latter explicitly.
- Check conclusions against several sources: qualitative data + quantitative data +
  documents.
- Do not change code or make technical decisions for the developer.

## Developer

### Stack

| Category | Tools and practices |
| --- | --- |
| Environment | Zed, VS Code, JetBrains; Claude Code, Cursor, GitHub Copilot |
| VCS and process | Git, trunk-based development, small PRs, conventional commits, code review, stacked diffs when needed |
| CI/CD | GitHub Actions, GitLab CI, Buildkite; mandatory checks on PRs, reproducible builds |
| Formatting and lint | ESLint/Biome/Prettier, Ruff/Black, mypy/pyright, tsc, golangci-lint, clippy/rustfmt |
| Tests | TDD, Vitest/Jest, pytest, Go test, JUnit; Testcontainers for integration tests; Pact for contracts |
| Security | CodeQL/Semgrep, Dependabot/Renovate, gitleaks, Trivy, OWASP Dependency-Check |
| Build and delivery | Docker, Kubernetes, Helm, Terraform/Pulumi, Argo CD/Flux; 12-factor app |
| Observability | OpenTelemetry, Prometheus/Grafana, Sentry, structured logs, traces |
| Feature flags | LaunchDarkly, Unleash, OpenFeature; staged rollout and kill switch |
| Documentation | ADRs, OpenSpec, Mermaid diagrams, READMEs and runbooks |
| AI and MCP | GitHub/GitLab MCP, filesystem/search, terminal, Playwright MCP for UI checks, framework documentation |

### Engineering practices

- TDD, or tests written together with the code; do not leave "we'll cover it later".
- Small reversible changes; migrations with a rollback plan.
- Explicit module boundaries and dependencies pointing one way.
- Error handling, timeouts, retries with backoff, idempotency.
- Security by default: least privilege, secrets only in a secret store, input
  validation.
- Performance: measurement before optimization, budgets and profiling.
- Document non-obvious decisions and trade-offs instead of retelling the code.

### How to use AI tools

- Read the proposal, specs, design, and existing code first, then plan.
- Make small verifiable diffs; after each step run the linter, the type checker,
  and the tests.
- Do not disable checks or weaken tests to get a green result.
- Do not pass secrets, tokens, or personal data into prompts or third-party
  services.
- Check the official framework documentation instead of guessing an API.
- Document non-obvious decisions in the design/ADR.

## Tester

### Stack

| Category | Tools and practices |
| --- | --- |
| Strategy | Risk-based testing, shift-left, test pyramid/trophy, exploratory testing, traceability matrix |
| E2E and UI | Playwright, Cypress, Selenium/WebdriverIO, Appium for mobile |
| Unit and integration | Vitest/Jest, pytest, Go test, JUnit; Testcontainers, fixtures and factories |
| API | Postman, Bruno, REST Assured, Karate, Schemathesis; schema and contract checks |
| Contracts | Pact, Spring Cloud Contract |
| Performance | k6, Gatling, JMeter, Locust; Lighthouse, WebPageTest; budgets and SLOs |
| Security | OWASP ZAP, Burp Suite, Trivy, Semgrep, dependency scanning, secret scanning |
| Accessibility | axe-core, Pa11y, Lighthouse; keyboard and screen reader checks |
| Visual regression | Percy, Chromatic, Applitools |
| Properties and mutation | fast-check, Hypothesis; Stryker, PIT — for assessing test quality |
| Test management | TestRail, Xray, Zephyr, Allure; Codecov, flaky test reporting |
| AI and MCP | Playwright MCP, browser automation, log and trace analysis, generating cases from specs |

### Verification practices

- Prioritize by risk: likelihood × impact; money, security, data, and irreversible
  operations first.
- Positive, negative, boundary, and recovery scenarios.
- Check idempotency, concurrency, timeouts, retries, and partial failures.
- Check migrations: forward run, rollback, compatibility with old data.
- Regression over the affected areas, not "run everything" without priority.
- Observability as part of verification: logs, metrics, and traces confirm behavior.
- Flaky tests are isolated and fixed; a green CI must not depend on reruns.

### How to use AI tools

- Generate checks from spec scenarios, not from the implementation.
- Use Playwright MCP and browser automation to reproduce defects and check the UI.
- Use AI for analyzing logs, traces, and flaky tests, but confirm the conclusions by
  running them.
- Do not weaken assertions or delete tests to hide a defect.
- Keep reproducible steps, the environment, and the evidence in the report.
