# Design decisions

Each decision records what I chose, what I compared it with, and the evidence. Measurements are in [size-log.md](size-log.md).

## D0: Measure a naive baseline first

- **Context:** The goal is an image that is smaller and safer than a typical first attempt. Without a measured starting point, "smaller" has nothing to compare against.
- **Decision:** Build `v0-naive` the way a first attempt often looks: the full `python:3.14` image, `COPY . .`, pip's default cache, and no `USER`.
- **Evidence:** v0 is 454 MB compressed and 1,310 MB unpacked, runs as root, ships `.git/` and `.venv/` inside the image, and takes about 16 seconds from container start to serving requests. Trivy finds 4,849 CVEs (570 high, 5 critical), and hadolint flags DL3042 (pip's download cache left in the image).
- **Outcome:** nothing in v0 is meant to ship. It is the yardstick for v1 to v4.

## D1: Pinned slim base image

- **Context:** 93% of v0 was the full `python:3.14` base, mostly a 709 MB layer of compilers and build tools that an app installing prebuilt wheels never uses. Its floating tag also gave me Python 3.14.11 while I develop on 3.14.4.
- **Decision:** `python:3.14.11-slim-trixie`: the same Python as v0 without the build tools, on Debian 13 ("trixie"), pinned to the full version.
- **Alternatives:** `python:3.14-alpine` is smaller, but it swaps glibc for musl, which can change behaviour and forces source builds whenever a package has no musl wheel. Keeping the floating `3.14` tag lets the image change without any code change.
- **Evidence:** 454 MB to 49.7 MB compressed (89% smaller), 1,310 MB to 156 MB unpacked (88% smaller), CVEs 4,849 to 205 (96% fewer), critical 5 to 0. Startup to serving took about 16 s on v0 and 3.7 s on v2 (same base as v1); these are single runs on one machine, so indicative only.

## D2: Allowlist `.dockerignore` and copying only what runs

- **Context:** `COPY . .` in v0 put `.git/`, `.venv/` and `.pytest_cache/` into the image, and the 48.36 MB build context was sent to Docker on every build.
- **Decision:** `.dockerignore` ignores everything (`*`), then lets in only `app/` and `requirements.txt`, and strips `__pycache__` everywhere. The Dockerfile copies `requirements.txt` before `app/`, so code edits don't rerun `pip install`.
- **Alternatives:** a denylist naming `.git`, `.venv` and so on leaks any new file nobody remembered to list, such as a `.env`. An allowlist fails safe: a forgotten file is left out, and a needed one that is missing breaks the build loudly.
- **Evidence:** the build context is down to three files, and `ls -la /app` in v2 shows only `app/` and `requirements.txt`.

## D3: Non-root user with a fixed UID

- **Context:** v0 and v1 run as root, so code execution through the app would start with root inside the container.
- **Decision:** a system user and group `app` with UID/GID 10001, no home and no login shell, set with numeric `USER 10001:10001`. The app files stay owned by root.
- **Alternatives:** UID 1000 often matches the first real user on the host. A name-only `USER app` can't be checked by Kubernetes `runAsNonRoot`, which needs a number.
- **Evidence:** `id` prints `uid=10001(app)`, and `touch /app/app/hack.py` fails with `Permission denied`. Size and CVEs are unchanged from v1 (49.7 MB, 205), so the security gain costs nothing.

## D4: Multi-stage build with a test gate

- **Context:** v2 builds and runs in one stage, so anything needed only to build or test would ship too, and nothing checks the code before the image is made.
- **Decision:** three stages. `builder` makes a pip-free venv with only the runtime packages. `test` adds pytest and httpx2 and runs the tests. `runtime` starts again from the slim base and copies in only the venv and the code from the test stage, so every build has to pass the tests. pip's download cache lives in a BuildKit cache mount, outside every layer.
- **Alternatives:** running the tests only outside Docker tests a different environment from the one that ships. `--no-cache-dir` also keeps the cache out of the image, but it re-downloads every package on every build: `pip install` took 375 s for v1 and 344 s for v2 on my connection.
- **Evidence:** the build prints `5 passed`, and `python -m pytest` in the runtime image fails with `No module named pytest`. Size and CVEs match v2 (49.7 MB, 156 MB, 205), so on the same base, multi-stage adds safety rather than savings.

## D5: Distroless runtime on Debian's Python

- **Context:** v3 still shipped a shell, apt, pip and 87 Debian packages the app never uses. Each one is something to patch, or a tool an attacker can use after a break-in.
- **Decision:** a `debian:13-slim` builder installs Debian's own Python and builds the venv. The runtime is `gcr.io/distroless/python3-debian13:nonroot`, which runs as UID 65532. A separate tools venv installs the packages, so no pip ships. The entry point names `/opt/venv/bin/python`, because the distroless default is the system Python, which can't see the venv's packages.
- **Alternatives:** keeping v3 (newer Python 3.14.11, but with a shell, apt and pip), or `python:3.14-alpine` (small, but musl; see D1).
- **Trade-offs:** the runtime is tied to Debian's Python 3.13, so the tests run on 3.13 and the builder must stay on Debian 13. There is no shell for `docker exec`; distroless's `:debug` variant adds one when needed. apt versions aren't pinned (DL3008 ignored on purpose), because Debian replaces a version when a fix lands and an exact pin then breaks the build. The CVE count is higher, for the reason given in the size log.
- **Evidence:** 28.3 MB compressed and 87 MB unpacked; `5 passed` on Python 3.13; `/health` answers; `docker top` shows UID 65532; `sh` fails with `executable file not found`; `python -m pip` fails with `No module named pip`.

## D6: Final image pinned by digest, with a health check

- **Context:** a tag can move to a new image without warning, as v0 showed when `python:3.14` gave me a version I hadn't chosen. A running container also isn't always a ready one: v0 took about 16 s to start serving.
- **Decision:** the root `Dockerfile` is v4 with both base images pinned by `@sha256` digest, plus a `HEALTHCHECK` that calls `/health` with the venv's Python, because distroless has no curl.
- **Alternatives:** pinning tags only, as in v1 to v3. `python:3.14.11-slim-trixie` fixes the Python version, but the tag can still be rebuilt.
- **Trade-offs:** a digest never picks up security fixes by itself, so a real project needs a bot such as Dependabot or Renovate to update it. The apt packages in the builder still aren't pinned, so two builds may not be identical.
- **Evidence:** size and CVEs match v4 (28.3 MB, 87 MB, 261), hadolint reports nothing, and `docker compose ps` shows `healthy`.

## D7: Hardened runtime with one command

- **Context:** a small non-root image still runs with Docker's default permissions: a writable filesystem and a set of Linux capabilities this app never uses.
- **Decision:** `compose.yaml` runs the container read-only, drops every capability, blocks new privileges, limits memory to 256 MB and processes to 100, and publishes the port on `127.0.0.1` only. `docker compose up --build --wait` builds, tests, starts and waits for a healthy app.
- **Alternatives:** a long `docker run` command with the same flags, which is easy to mistype and isn't recorded in the repo.
- **Trade-offs:** an app that needs to write files would need a `tmpfs` or a volume. `restart: unless-stopped` covers crashes, not a container that is running but unhealthy.
- **Evidence:** writing `/app/hack.txt` fails with `Read-only file system`. The capability bounding set drops from `00000000a80425fb` to zero, and `NoNewPrivs` goes from 0 to 1.
