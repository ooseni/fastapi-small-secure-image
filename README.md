# FastAPI Small, Secure Image

<img alt="Springer Capital Internship Project" src="https://img.shields.io/badge/Springer%20Capital-Internship%20Project-1F6FEB">

**Type:** Springer Capital Internship Project, local containerization lab | **Status:** complete, verified on 28 December 2026

> **Evaluation project.** A learning task completed for the Springer Capital internship programme. Everything runs locally against a small demo API. It is not a production deployment and contains no company data.

**At a glance**

- **Outcome:** a Docker image 94% smaller than my first version (454 MB down to 28.3 MB compressed) that runs without root, a shell or a package manager.
- **Built:** a FastAPI demo API, five Dockerfile versions measured step by step, a final multi-stage Dockerfile, a hardened Compose file and two break-and-fix demos.
- **Stack:** Python 3.13, FastAPI, Uvicorn, pytest, Docker (BuildKit, Compose), distroless Debian 13, Trivy, hadolint.
- **Proof:** on 28 December 2026 a fresh clone built, passed 5 of 5 tests and turned healthy with one command. Critical vulnerabilities went from 5 to 0.

<img alt="Three build stages produce one tested image, which runs as a non-root, read-only container" src="docs/diagrams/dark/image-build-and-run.png">

To zoom in, right-click the diagram and open the image in a new tab. The editable source is [`docs/diagrams/image-build-and-run.drawio`](docs/diagrams/image-build-and-run.drawio).

1. The **`.dockerignore`** blocks every file in the repository except the few the build needs, so a `.env` in the project root never gets in.
2. The **builder stage** installs the packages in `requirements.txt` into a virtual environment. The app, the tests and the test tools' list go to the **test stage**.
3. The **test stage** starts from the builder, adds pytest and runs the 5 tests. A failure stops the build here.
4. The **runtime stage** takes the app from the test stage, so only tested code can ship.
5. It takes the virtual environment from the **builder stage**, which never had the test tools.
6. **Docker Compose** starts the image as a non-root, read-only container with no Linux capabilities.
7. **curl or a browser** reaches the API on `127.0.0.1:8000`, from the same machine only.
8. The **health probe** calls `/health` every 10 s, and Docker marks the container healthy or unhealthy.

## The task, in my own words

Take a small API and package it in an image that is as small and safe as I can reasonably make it, then justify every choice. That meant picking a suitable base image, copying in only what is needed, running as a non-root user, using a multi-stage build, and recording the image size before and after each step.

## Running it

You need Git and Docker with Compose v2.

```bash
git clone https://github.com/ooseni/fastapi-small-secure-image.git
cd fastapi-small-secure-image
docker compose up --build --wait
```

That one command builds the image, runs the tests, starts the container and waits until it is healthy. Then:

```bash
curl http://127.0.0.1:8000/quotes    # or open http://127.0.0.1:8000/docs
docker compose down
```

| Request | Response |
|---|---|
| `GET /health` | 200 with `{"status":"ok"}` |
| `GET /quotes` | 200 with all three quotes |
| `GET /quotes/{id}` | 200 with one quote, 404 if it doesn't exist, 422 if the ID isn't a number |

## What each step changed

| Version | Compressed | Unpacked | CVEs (high/critical) | Runs as | What changed |
|---|---|---|---|---|---|
| [v0 naive](dockerfiles/Dockerfile.v0-naive) | 454 MB | 1,310 MB | 4,849 (570/5) | root | full Python image, copies everything |
| [v1 slim](dockerfiles/Dockerfile.v1-slim) | 49.7 MB | 156 MB | 205 (52/0) | root | pinned slim base, allowlist `.dockerignore` |
| [v2 non-root](dockerfiles/Dockerfile.v2-nonroot) | 49.7 MB | 156 MB | 205 (52/0) | UID 10001 | its own user, code it can't change |
| [v3 multi-stage](dockerfiles/Dockerfile.v3-multistage) | 49.7 MB | 156 MB | 205 (52/0) | UID 10001 | failing tests stop the build |
| [v4 distroless](dockerfiles/Dockerfile.v4-distroless) | 28.3 MB | 87 MB | 261 (41/0) | UID 65532 | no shell, apt or pip |
| [final](Dockerfile) | 28.3 MB | 87 MB | 261 (41/0) | UID 65532 | bases pinned by digest, health check |

**The CVE total goes up in v4, and that is worth explaining.** Distroless uses Debian's own Python packages, which the scanner can see. The slim images keep Python outside Debian's package list, and Trivy reported nothing against it there. High-severity findings still fell from 52 to 41. The full method and breakdown are in [docs/size-log.md](docs/size-log.md).

## How it is tested

- **On every image build:** 5 pytest tests run inside the build, on the same Python version that ships.
- **By hand, on 28 December 2026:** HTTP responses, the user, the blocked shell, blocked writes, Linux capabilities, a Trivy scan and hadolint, all against a fresh clone.
- **Broken on purpose:** a deleted secret that was still readable in an image layer, and a failing test that stopped the build. See [docs/break-and-fix.md](docs/break-and-fix.md).

Every result is in [docs/testing.md](docs/testing.md). There is no CI pipeline yet (see the roadmap).

## Decisions

The reasoning, alternatives and evidence for each one are in [docs/decisions.md](docs/decisions.md).

- **Distroless instead of slim.** It removes the shell, apt and pip, and cuts the Debian packages from 87 to 38. The cost is using Debian's Python 3.13 instead of 3.14, and having no shell for debugging.
- **An allowlist `.dockerignore`.** A forgotten file is left out instead of leaked in.
- **Tests inside the build.** The app is copied from the test stage, so the tests can't be skipped.
- **Base images pinned by digest.** The base can't change without a commit. The cost is that security updates need a commit too.
- **Hardening in `compose.yaml`.** The read-only filesystem, dropped capabilities and limits are recorded in the repository instead of a long command.

## Mistakes I fixed

1. **Treating a started container as a ready one.** My first `curl` calls to v0 returned HTTP 000, and I moved on without asking why. The container was up, but the app needed about 16 s to start serving. The final image has a health check, and `--wait` returns only once it passes.
2. **Rerunning a failed command unchanged.** Trivy's database download hit its 5-minute limit, and the warning said to raise it, but I ran the same command again first. Downloading the database separately with a longer limit fixed it, and scanning every version against that one copy made the comparison fair.
3. **Developing on one Python and shipping another.** The floating `python:3.14` tag gave me 3.14.11 while my machine had 3.14.4. Versions are now pinned, and the tests run on the Python that ships.
4. **Creating the app outside the repository.** One terminal was still in the parent folder, so `app/` landed there and the project couldn't see it. I moved it, and now check the folder in the prompt before creating files.

## Lab vs production

| Concern | In this project | Before going to production | Well-Architected pillar |
|---|---|---|---|
| Delivery | built and scanned by hand on a laptop | a pipeline builds, scans and publishes the image on every push | Operational Excellence |
| Base image updates | digests changed by hand | Dependabot or Renovate opens the update for review | Security |
| Known vulnerabilities | 41 high findings recorded, none critical | a policy that blocks releases on fixable findings, and regular rescans | Security |
| Image origin | not signed | signed images with a software bill of materials | Security |
| Network exposure | HTTP on `127.0.0.1` only | HTTPS through a load balancer or reverse proxy | Security |
| Recovery | restarts after a crash, one container | an orchestrator runs several copies and replaces unhealthy ones | Reliability |
| Resource limits | 256 MB and 100 processes, not load tested | limits set from load test results | Performance Efficiency |
| Image size | 28.3 MB compressed | the same image, with old versions cleaned out of the registry | Cost Optimization |

## What I learned

- The base image decides most of the size and most of the CVEs. Swapping it removed 96% of the findings without touching the app.
- Deleting a file in a later layer doesn't remove it from the image. A secret has to stay out of the build completely.
- A multi-stage build doesn't always make an image smaller. In v3 it changed nothing in size, but it gave me the test gate.
- A lower CVE count isn't always a safer image. It also depends on what the scanner can see.
- Running and ready are different states, and a health check is what tells them apart.

## Roadmap

- ✅ **Phase 1**: demo API with 5 tests
- ✅ **Phase 2**: naive baseline, then slim, non-root, multi-stage and distroless versions, each measured
- ✅ **Phase 3**: final Dockerfile and a hardened one-command setup
- ✅ **Phase 4**: break-and-fix demos, test results and documentation
- ⬜ **Phase 5**: GitHub Actions running the build, hadolint and Trivy on every push
- ⬜ **Phase 6**: automatic update requests for the pinned base images

## License

Released under the [MIT License](LICENSE).
