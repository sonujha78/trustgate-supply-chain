# TrustGate

Verify, sign and gate container deployments, and find affected services when a vulnerability is announced.

This is a self-built lab with simulated incidents. It is not a production system.

## Why I built it

When a library or build tool is reported as compromised, a team has to answer quickly: which running services use it, can the deployed images be trusted, and how do we stop a bad build from shipping? This project practises those three questions on one Ubuntu machine, without Kubernetes.

## Architecture

```mermaid
flowchart LR
  dev[Commit / PR] --> ci[GitHub Actions]
  ci --> build[Build image]
  build --> sbom[SBOM: Syft]
  sbom --> scan{Critical CVE with a fix?}
  scan -- yes --> fail[Build fails]
  scan -- no, on main --> sign[Cosign signature + SBOM and provenance attestations]
  sign --> ghcr[(GHCR)]
  ghcr --> gate{gate.py checks}
  gate -- any check fails --> block[BLOCKED]
  gate -- all pass --> run[Docker Compose]
  run --> impact[impact.py report]
  dev --> leaks[Gitleaks]
```

```mermaid
sequenceDiagram
  participant O as Operator
  participant G as gate.py
  participant R as GHCR / GitHub
  participant D as Docker
  O->>G: python3 gate/gate.py
  G->>R: latest successful main build and image digests
  G->>R: verify signature, SBOM, provenance
  G->>D: pull, check non-root user
  alt all services pass
    G->>D: compose up
  else any check fails
    G-->>O: BLOCKED, nothing is changed
  end
```

## Components

| Path | What it does |
| --- | --- |
| `services/` | Three small FastAPI services (orders, inventory, notifications), each with `/health` |
| `.github/workflows/build.yaml` | Build, SBOM, scan, publish, sign, attest |
| `.github/workflows/secrets.yaml` | Gitleaks scan of the Git history |
| `gate/gate.py` | Deploys only digest-pinned, signed, attested, non-root images |
| `gate/impact.py` | Reads signed SBOMs of running containers and reports who has a package |
| `compose.yaml` / `compose.prod.yaml` | Local development / gated deployment |

## Step by step

1. **Services:** built as non-root images with health checks.
2. **CI:** every push to `main` publishes images tagged with the commit SHA. Actions are pinned to commit hashes.
3. **SBOM and scan:** Syft lists the packages; the build fails on a critical vulnerability that has a fix.
4. **Signing:** Cosign keyless signing uses the workflow's GitHub identity, so there is no private key to store.
5. **Gate:** verifies identity, attestations and user before deploying.
6. **Impact report:** answers "which running service has this package?"
7. **Drills:** bad inputs, to prove the controls stop them.

## Run it

Needs Docker with Compose and Buildx, `gh` (logged in with `read:packages`), Cosign 3.x and Python 3.

```bash
gh auth token | docker login ghcr.io -u YOUR_USERNAME --password-stdin
python3 gate/gate.py                 # verify and deploy
curl http://127.0.0.1:9001/health
python3 gate/impact.py starlette     # impact report
```

The repository name and owner are set in `gate/gate.py`; change them in a fork.

## Results

| Test | Result |
| --- | --- |
| Deploy verified images | All three deployed and healthy |
| Deploy an image referenced by tag | Blocked: not pinned by digest |
| Deploy an unsigned image | Blocked: no signatures found |
| Pull request adding PyYAML 5.3.1 | `orders` check failed; the other two were cancelled |
| Pull request adding a throwaway private key | Gitleaks check failed |
| Impact report for `starlette` | Version 1.11.2 found in all three services in about 38 s |

![Vulnerable library drill](docs/screenshots/drill-vulnerable-library.png)

![Fake secret drill](docs/screenshots/drill-fake-secret.png)

## Limits

- A signature proves who built an image, not that its code is safe.
- The gate is a script. Someone with Docker access can bypass it.
- Vulnerabilities are scanned at build time only, not again at deploy time.
- The base image `python:3.12-slim` is referenced by tag, and Python dependencies of dependencies are not locked.
- Failing checks do not block merging unless branch protection requires them.
- The impact report matches exact package names.

## Not built yet

Policy as code with Conftest, expiring exceptions, Dependency-Track, Renovate, dashboards and an AI summary of advisories.

## License

MIT, see `LICENSE`.
