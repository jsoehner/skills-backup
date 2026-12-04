# ADR-0017: Export `PIP_CLIENT_CERT` mTLS Bundle and Secret Fallback Guard in `trusted-oss-github-setup` CI Template

* **Status:** Accepted
* **Date:** 2026-12-04
* **Deciders:** Systems Architect, DevSecOps Team

## Context and Problem Statement
Repositories onboarded with the `trusted-oss-github-setup` skill receive a reusable GitHub Actions step from `trusted-oss-github-setup/templates/github-actions-trusted-oss.yml`. Previously, this template:
1. Materialized `~/.oss-tls/client.crt`, `~/.oss-tls/client.key`, and `~/.oss-tls/client.p12` (wired into `MAVEN_OPTS` and `GRADLE_OPTS`), and exported `PIP_INDEX_URL=${CACHE_URL}/pypi/${TRUSTED_OSS_MODE}/simple`, **but did not build a combined PEM client bundle or export `PIP_CLIENT_CERT`**.
2. Only checked `[[ -z "$CACHE_URL" ]]` without checking whether `OSS_MTLS_CLIENT_CERT` / `OSS_MTLS_CLIENT_KEY` secrets were populated (which are unavailable on Dependabot PRs and external forks).

As a result, `python3 -m pip install -r requirements.txt` inside downstream CI workflows (such as `jsoehner/rootCA`'s SBOM/CBOM enrichment job) failed against the mTLS-protected Trusted OSS Harbor endpoint with:
`SSLError(1, '[SSL: TLSV13_ALERT_CERTIFICATE_REQUIRED] tlsv13 alert certificate required')`.

## Decision Visual

```mermaid
flowchart LR
    Step["Configure Trusted OSS Cache (mTLS)"] --> Check{"CACHE_URL & mTLS<br/>Secrets Present?"}
    Check -->|"No (Fork / Dependabot)"| Public["Fallback: Public Upstream<br/>PyPI / Maven / GHCR"]
    Check -->|"Yes"| Build["Materialize Credentials<br/>client.p12 (JVM) + client.pem (0600, pip)"]
    Build --> Env["Export to GITHUB_ENV<br/>MAVEN_OPTS, GRADLE_OPTS,<br/>PIP_INDEX_URL, PIP_CLIENT_CERT"]
    Env --> Pip["pip / Maven / Gradle<br/>Authenticated mTLS Requests"]

    classDef ok fill:#0f766e,color:#f8fafc,stroke:#115e59,stroke-width:2px;
    classDef warn fill:#334155,color:#f8fafc,stroke:#64748b,stroke-width:1.5px;
    class Build,Env,Pip ok;
    class Public warn;
```

## Decision Outcome
Update `trusted-oss-github-setup/templates/github-actions-trusted-oss.yml` to:
1. Guard on `[[ -z "$CACHE_URL" || -z "$OSS_MTLS_CLIENT_CERT" || -z "$OSS_MTLS_CLIENT_KEY" ]]` so forks and Dependabot PRs cleanly fall back to public registries.
2. Combine `client.crt` and `client.key` into `~/.oss-tls/client.pem` (`chmod 0600`) and export `PIP_CLIENT_CERT=$HOME/.oss-tls/client.pem` to `$GITHUB_ENV`.

## Consequences
* **Positive:** Every Python repository onboarded with `trusted-oss-github-setup` authenticates seamlessly to Trusted OSS Harbor over mTLS during `pip` installs and SBOM enrichment.
* **Positive:** Dependabot PRs and external forks continue to pass without secret errors.
* **Trade-off:** Existing repositories onboarded prior to 2026-12-04 must re-apply the updated snippet (already applied to `jsoehner/rootCA` and defensively backported in `jsoehner/jsi-bom-actions`).
