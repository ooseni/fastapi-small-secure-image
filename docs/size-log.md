# Image size log

Every version is built from a Dockerfile in `dockerfiles/` and measured the same way:

- **Content size:** compressed size, what `docker push` and `docker pull` move over the network (`docker image ls`, CONTENT SIZE column).
- **Unpacked size:** what the container's filesystem holds (the `docker history` layer sizes added up).
- **CVEs:** vulnerabilities found by `trivy image --scanners vuln`, all severities, with HIGH and CRITICAL in brackets.
- **Trivy database:** every version is scanned with the same database snapshot (`--skip-db-update`), updated 19 Dec 2026, so new CVE disclosures can't change the comparison between versions.
- **Runs as:** `id` inside the running container.

| Version | Content size | Unpacked size | CVEs (HIGH/CRITICAL) | Runs as | hadolint findings | What changed |
|---|---|---|---|---|---|---|
| v0-naive | 454 MB | 1,310 MB | 4,849 (570/5) | root (uid 0) | 1 (DL3042) | Full `python:3.14`, `COPY . .`, pip cache kept, no `USER` |
| v1-slim | 49.7 MB | 156 MB | 205 (52/0) | root (uid 0) | 0 | Pinned `python:3.14.11-slim-trixie`, allowlist `.dockerignore`, copies only `app/` and `requirements.txt`, `--no-cache-dir` |
| v2-nonroot | 49.7 MB | 156 MB | 205 (52/0) | app (uid 10001) | 0 | v1 plus a fixed-UID system user and `USER 10001:10001`; code stays root-owned |
| v3-multistage | 49.7 MB | 156 MB | 205 (52/0) | app (uid 10001) | 0 | Builder, test and runtime stages; pip-free venv; tests gate the build; only the venv and the tested code ship |
| v4-distroless | 28.3 MB | 87 MB | 261 (41/0) | nonroot (uid 65532) | 0 | Debian 13 builder with its own Python 3.13; runtime `gcr.io/distroless/python3-debian13:nonroot`: no shell, no apt, no pip |
| final | 28.3 MB | 87 MB | 261 (41/0) | nonroot (uid 65532) | 0 | Root `Dockerfile`: v4 with both base images pinned by digest and a `HEALTHCHECK` |

> **Note on v0:** it was measured with a local `.venv/` in the folder. A fresh clone has none, so rebuilding v0 there gives a smaller number. An image that changes with whatever happens to be lying in the folder is exactly the problem `.dockerignore` fixes in v1.

> **Where v0's CVEs come from:** 4,846 are in the base image's Debian packages. The other 3 are in setuptools 70.3.0, which pip 26.3 bundles and lists in its SBOM. None are in the app's 14 pinned dependencies, so a smaller base image, not code changes, is what cuts the count.

> **v0 to v1:** 89% smaller compressed (454 MB to 49.7 MB), 88% smaller unpacked (1,310 MB to 156 MB), 96% fewer CVEs (4,849 to 205), and critical CVEs down from 5 to 0. v2 adds the non-root user at no cost in size or CVEs.

> **v2 to v3:** no change in size or CVEs, as expected. The runtime stage starts from the same slim base, and v2 had no build tools to leave behind. What multi-stage bought is a test gate (a failing test stops the build) and a runtime venv with no pytest, no tests and no pip. The base image's own pip and Debian packages are still there; v4 removes them.

> **v3 to v4:** 43% smaller compressed (49.7 MB to 28.3 MB) and 44% smaller unpacked (156 MB to 87 MB), with 38 Debian packages instead of 87. The CVE total rises from 205 to 261 because the scanner can now see Python itself: distroless uses Debian's `python3.13` packages, and four of them carry 27 CVEs each (108 of the 261). The slim images keep Python in `/usr/local`, outside Debian's package list, and Trivy reported no CVEs against it in v1 to v3. Counted as unique CVE IDs, v3 has 106 (16 high) and v4 has 110 (22 high).

> **v0 to v4:** 94% smaller compressed (454 MB to 28.3 MB), 93% smaller unpacked (1,310 MB to 87 MB), critical CVEs down from 5 to 0, and the app runs as a non-root user with no shell in the image.
