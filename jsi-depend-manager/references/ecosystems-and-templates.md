# Multi-Language Ecosystem Detection Matrix & Dependabot Templates

Complete reference for configuring GitHub Dependabot v2 across all major programming languages, package managers, and infrastructure stacks.

---

## 1. Complete Ecosystem Matrix (18 Ecosystems)

| Language / Stack | `package-ecosystem` | Manifest / Lockfile Indicators | Default Group Key | Key Quirks & Expert Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Python (pip/Poetry/Pipenv)** | `pip` | `requirements*.txt`, `pyproject.toml`, `setup.py`, `setup.cfg`, `Pipfile`, `poetry.lock` | `python-updates` | Do not pair with `uv` on the same directory if `uv.lock` is authoritative. |
| **Python (uv)** | `uv` | `uv.lock` (with `pyproject.toml`) | `python-uv-updates` | Native Dependabot ecosystem for `uv` projects; updates `uv.lock` directly. |
| **JavaScript / TypeScript (npm/Yarn/pnpm)** | `npm` | `package.json`, `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml` | `js-ts-updates` | Handles npm, Yarn (v1–v4), and pnpm automatically. Always apply 4-day `cooldown`. |
| **JavaScript / TypeScript (Bun)** | `bun` | `bun.lock`, `bun.lockb` (with `package.json`) | `bun-updates` | Use `bun` instead of `npm` when `bun.lock`/`bun.lockb` is the active lockfile. |
| **Java / Kotlin / Scala (Maven)** | `maven` | `pom.xml` | `java-maven-updates` | For multi-module Maven repos, point to the parent `pom.xml` directory (`/`). |
| **Java / Kotlin / Android (Gradle)** | `gradle` | `build.gradle`, `build.gradle.kts`, `gradle/libs.versions.toml` | `java-gradle-updates` | Supports Gradle Version Catalogs (`libs.versions.toml`) automatically. |
| **Go** | `gomod` | `go.mod`, `go.sum` | `go-updates` | Keep `go` toolchain directive bumps reviewed carefully; groups indirect deps cleanly. |
| **Rust** | `cargo` | `Cargo.toml`, `Cargo.lock` | `rust-updates` | Workspaces need only the root `Cargo.toml` directory; applies cooldown well. |
| **C# / F# / .NET** | `nuget` | `*.csproj`, `*.fsproj`, `*.vbproj`, `Directory.Packages.props`, `packages.config` | `dotnet-updates` | Supports Central Package Management (`Directory.Packages.props`) out of the box. |
| **Ruby** | `bundler` | `Gemfile`, `Gemfile.lock`, `*.gemspec` | `ruby-updates` | Always include `Gemfile.lock` in repo for deterministic security PRs. |
| **PHP** | `composer` | `composer.json`, `composer.lock` | `php-updates` | Handles Symfony/Laravel lockfiles; pair with CI PHP version matrix checks. |
| **Swift** | `swift` | `Package.swift`, `Package.resolved` | `swift-updates` | SwiftPM only; CocoaPods/Carthage are not native Dependabot ecosystems. |
| **Dart / Flutter** | `pub` | `pubspec.yaml`, `pubspec.lock` | `dart-flutter-updates` | Respects Flutter SDK version constraints in `pubspec.yaml`. |
| **Elixir** | `mix` | `mix.exs`, `mix.lock` | `elixir-updates` | Updates Hex dependencies in `mix.exs` and `mix.lock`. |
| **GitHub Actions** | `github-actions` | `.github/workflows/*.yml`, `.github/workflows/*.yaml`, `action.yml`, `.github/actions/**/action.yml` | `gha-updates` | **Include whenever workflows or `action.yml` exist** (omit on `NO_CI` repos to avoid `dependency_file_not_found`). Auto-updates 40-char SHA pins and preserves version comments. |
| **Docker** | `docker` | `Dockerfile`, `Dockerfile.*`, `*.Dockerfile` | `docker-updates` | Use `directories: ["**/*"]` or explicit paths if Dockerfiles live in `docker/` or service subdirs. |
| **Docker Compose** | `docker-compose` | `docker-compose*.yml`, `docker-compose*.yaml`, `compose*.yml`, `compose*.yaml` | `docker-compose-updates` | Distinct from `docker`; updates `image:` tags inside Compose manifests. |
| **Terraform** | `terraform` | `*.tf`, `.terraform.lock.hcl` | `terraform-updates` | Updates provider constraints and module versions; often lives in `infra/` or `terraform/`. |
| **Helm** | `helm` | `Chart.yaml` | `helm-updates` | Updates Helm chart dependencies; point `directories:` to chart folders (e.g. `charts/*`). |
| **Dev Containers** | `devcontainers` | `.devcontainer/devcontainer.json` | `devcontainer-updates` | Keeps devcontainer images and features patched. |
| **Git Submodules** | `gitsubmodule` | `.gitmodules` | `submodule-updates` | Tracks upstream commit pointers for pinned submodules. |

---

## 2. Grouping, Cooldown & Schedule Design Rules

1. **Supply-Chain Cooldown (`cooldown`)**:
   - Set `default-days: 4` on all public package ecosystems (`pip`, `uv`, `npm`, `bun`, `maven`, `gradle`, `gomod`, `cargo`, `nuget`, `bundler`, `composer`, `pub`, `mix`, `swift`).
   - GitHub Dependabot **automatically bypasses cooldown for security updates**, so CVEs are still patched immediately while routine releases age for 96 hours.
   - Omit or shorten cooldown (`default-days: 2`) on `github-actions` if daily action hygiene is required.
2. **Schedule Cadence**:
   - Application ecosystems: `weekly` (via `multi-ecosystem-groups` or per-ecosystem `schedule`).
   - `github-actions`: `daily` (or `weekly` for low-churn repos) with `open-pull-requests-limit: 10`.
3. **Monorepo / Multi-Directory Pattern**:
   - Prefer `directories: ["/", "/packages/*", "/services/*"]` (Dependabot v2 multi-directory glob syntax) over duplicating identical update blocks for every microservice directory.
4. **Major vs. Minor/Patch Separation**:
   - Group only `update-types: ["minor", "patch"]` into auto-mergeable batches.
   - Leave `major` updates ungrouped (one PR per major dependency) so breaking changes are isolated, easy to bisect, and require human review.
5. **Conventional Commits & Preserving Existing Customizations**:
   - On repositories running `commitlint`, include `commit-message: { prefix: "chore(deps)" }` (`ci(deps)` for `github-actions`, `chore(docker)` for `docker`) so Dependabot PR titles pass CI.
   - Always preserve existing custom `ignore:` rules and `assignees:` when standardizing an existing `.github/dependabot.yml`.

---

## 3. Standardized `.github/dependabot.yml` Templates

### Template A: Multi-Language Standard (Select Only Detected Ecosystems)

```yaml
version: 2

multi-ecosystem-groups:
  all-minor-and-patch:
    schedule:
      interval: "weekly"
      day: "monday"
      time: "06:00"
      timezone: "UTC"

updates:
  # --- GitHub Actions (Include when workflows or action.yml exist; omit on NO_CI repos) ---
  - package-ecosystem: "github-actions"
    directory: "/"
    schedule:
      interval: "daily"
    open-pull-requests-limit: 10
    groups:
      gha-minor-and-patch:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  # --- Python (pip / Poetry / Pipenv) ---
  - package-ecosystem: "pip"
    directory: "/"
    multi-ecosystem-group: "all-minor-and-patch"
    open-pull-requests-limit: 10
    cooldown:
      default-days: 4
    groups:
      python-updates:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  # --- Python (uv) ---
  - package-ecosystem: "uv"
    directory: "/"
    multi-ecosystem-group: "all-minor-and-patch"
    open-pull-requests-limit: 10
    cooldown:
      default-days: 4
    groups:
      python-uv-updates:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  # --- JavaScript / TypeScript (npm / Yarn / pnpm) ---
  - package-ecosystem: "npm"
    directory: "/"
    multi-ecosystem-group: "all-minor-and-patch"
    open-pull-requests-limit: 10
    cooldown:
      default-days: 4
    groups:
      js-ts-updates:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  # --- JavaScript / TypeScript (Bun) ---
  - package-ecosystem: "bun"
    directory: "/"
    multi-ecosystem-group: "all-minor-and-patch"
    open-pull-requests-limit: 10
    cooldown:
      default-days: 4
    groups:
      bun-updates:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  # --- Java / Kotlin (Maven) ---
  - package-ecosystem: "maven"
    directory: "/"
    multi-ecosystem-group: "all-minor-and-patch"
    open-pull-requests-limit: 10
    cooldown:
      default-days: 4
    groups:
      java-maven-updates:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  # --- Java / Kotlin / Android (Gradle) ---
  - package-ecosystem: "gradle"
    directory: "/"
    multi-ecosystem-group: "all-minor-and-patch"
    open-pull-requests-limit: 10
    cooldown:
      default-days: 4
    groups:
      java-gradle-updates:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  # --- Go ---
  - package-ecosystem: "gomod"
    directory: "/"
    multi-ecosystem-group: "all-minor-and-patch"
    open-pull-requests-limit: 10
    cooldown:
      default-days: 4
    groups:
      go-updates:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  # --- Rust ---
  - package-ecosystem: "cargo"
    directory: "/"
    multi-ecosystem-group: "all-minor-and-patch"
    open-pull-requests-limit: 10
    cooldown:
      default-days: 4
    groups:
      rust-updates:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  # --- C# / .NET ---
  - package-ecosystem: "nuget"
    directory: "/"
    multi-ecosystem-group: "all-minor-and-patch"
    open-pull-requests-limit: 10
    cooldown:
      default-days: 4
    groups:
      dotnet-updates:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  # --- Ruby ---
  - package-ecosystem: "bundler"
    directory: "/"
    multi-ecosystem-group: "all-minor-and-patch"
    open-pull-requests-limit: 10
    cooldown:
      default-days: 4
    groups:
      ruby-updates:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  # --- PHP ---
  - package-ecosystem: "composer"
    directory: "/"
    multi-ecosystem-group: "all-minor-and-patch"
    open-pull-requests-limit: 10
    cooldown:
      default-days: 4
    groups:
      php-updates:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  # --- Swift ---
  - package-ecosystem: "swift"
    directory: "/"
    multi-ecosystem-group: "all-minor-and-patch"
    open-pull-requests-limit: 10
    cooldown:
      default-days: 4
    groups:
      swift-updates:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  # --- Dart / Flutter ---
  - package-ecosystem: "pub"
    directory: "/"
    multi-ecosystem-group: "all-minor-and-patch"
    open-pull-requests-limit: 10
    cooldown:
      default-days: 4
    groups:
      dart-flutter-updates:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  # --- Elixir ---
  - package-ecosystem: "mix"
    directory: "/"
    multi-ecosystem-group: "all-minor-and-patch"
    open-pull-requests-limit: 10
    cooldown:
      default-days: 4
    groups:
      elixir-updates:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  # --- Docker / Docker Compose ---
  - package-ecosystem: "docker"
    directory: "/"
    schedule:
      interval: "weekly"
    open-pull-requests-limit: 5
    groups:
      docker-updates:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  - package-ecosystem: "docker-compose"
    directory: "/"
    schedule:
      interval: "weekly"
    open-pull-requests-limit: 5

  # --- Terraform / Helm ---
  - package-ecosystem: "terraform"
    directories:
      - "/"
      - "/infra/**"
      - "/terraform/**"
    schedule:
      interval: "weekly"
    open-pull-requests-limit: 5
    groups:
      terraform-updates:
        patterns: ["*"]
        update-types: ["minor", "patch"]

  - package-ecosystem: "helm"
    directories:
      - "/charts/*"
    schedule:
      interval: "weekly"
    open-pull-requests-limit: 5
```

### Template B: Branch PR Rollout Snippet (`gh` CLI)

```bash
# Roll out .github/dependabot.yml to a single eligible repo via PR
repo="org/repo"
default_branch=$(gh repo view "$repo" --json defaultBranchRef --jq '.defaultBranchRef.name')
base_sha=$(gh api "repos/$repo/git/ref/heads/$default_branch" --jq '.object.sha')

# 1. Create branch chore/setup-dependabot
gh api -X POST "repos/$repo/git/refs" \
  -f ref="refs/heads/chore/setup-dependabot" \
  -f sha="$base_sha"

# 2. Upload .github/dependabot.yml (base64 encoded)
content_b64=$(base64 -w 0 dependabot.yml)
existing_sha=$(gh api "repos/$repo/contents/.github/dependabot.yml" --jq '.sha' 2>/dev/null || true)

if [[ -n "$existing_sha" ]]; then
  gh api -X PUT "repos/$repo/contents/.github/dependabot.yml" \
    -f message="chore(deps): standardize dependabot configuration" \
    -f content="$content_b64" \
    -f branch="chore/setup-dependabot" \
    -f sha="$existing_sha"
else
  gh api -X PUT "repos/$repo/contents/.github/dependabot.yml" \
    -f message="chore(deps): add standardized dependabot configuration" \
    -f content="$content_b64" \
    -f branch="chore/setup-dependabot"
fi

# 3. Open Pull Request
gh pr create --repo "$repo" \
  --base "$default_branch" \
  --head "chore/setup-dependabot" \
  --title "chore(deps): standardize Dependabot configuration" \
  --body "Adds/updates standardized multi-ecosystem Dependabot config with 4-day supply-chain cooldown and minor/patch grouping."
```
