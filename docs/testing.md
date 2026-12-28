# Testing and verification results

The results below come from a fresh clone of commit `b3dabce`, built and checked on 28 December 2026 on Ubuntu 26.04 (WSL2) with Docker Engine 29.10.2, Compose 5.8.1, Trivy 0.77.0 and hadolint 2.15.1. The screenshots were taken as each step was finished, between 18 and 28 December.

## 1. Automated tests (pytest)

The `test` stage of the [Dockerfile](../Dockerfile) runs the suite on Python 3.13, the same version the final image uses: **5 passed**.

| Test | What it proves |
|---|---|
| `test_health_returns_ok` | `/health` answers 200 with `{"status": "ok"}` |
| `test_list_quotes_returns_all_three` | `/quotes` returns every quote |
| `test_get_quote_by_id` | one quote can be fetched by its ID |
| `test_unknown_quote_returns_404` | a missing quote is a clear 404, not an empty 200 |
| `test_non_numeric_id_returns_422` | a wrong type is refused before the code runs |

The final stage copies the app from the test stage, so an image can only be built if all 5 pass. Docker skips the test step when nothing has changed, which hides the `5 passed` line. This forces it to run again:

```bash
docker build --progress=plain --no-cache-filter test -t quotes-api:final .
```

<img alt="pytest output with 5 passing tests" src="screenshots/02-tests-passing.png">

## 2. One command from a fresh clone

`docker compose up --build --wait` builds the image, runs the tests, starts the container and returns once it is healthy. With the image already built, starting and turning healthy took 6.8 s (one run).

<img alt="A fresh clone started with one command, healthy, with /health returning HTTP 200" src="screenshots/11-fresh-clone-one-command.png">

## 3. HTTP responses from the running container

| Request | Status | Meaning |
|---|---|---|
| `GET /health` | 200 | `{"status":"ok"}` |
| `GET /quotes` | 200 | all three quotes |
| `GET /quotes/1` | 200 | one quote |
| `GET /quotes/999` | 404 | `Quote not found` |
| `GET /quotes/abc` | 422 | the ID must be a whole number |
| `POST /quotes` | 405 | the API is read-only |
| `GET /health` on the machine's network address | no connection | the port is published on `127.0.0.1` only |

## 4. The image

| Check | Result |
|---|---|
| Compressed size | 28.3 MB |
| Unpacked size | 87 MB |
| Trivy, all severities | 261 findings: 0 critical, 41 high, 159 medium, 57 low, 4 unknown |
| Unique CVE IDs | 110 |
| CVEs in the app's Python packages | 0 |
| hadolint, final Dockerfile and v1 to v4 | no findings |
| hadolint, v0 | 1 finding (DL3042), expected in the baseline |
| Files in `/app` | `app/main.py` and `app/__init__.py` only |

Trivy used the vulnerability database of 19 December 2026 for every version, so anything disclosed later is not counted. Sizes and CVEs for all versions, and why the final total is higher than the slim image's, are in [size-log.md](size-log.md).

## 5. The running container

| Check | Result |
|---|---|
| User | UID 65532, not root |
| Start a shell (`sh`) | `executable file not found` |
| `python -m pip` | `No module named pip` |
| `python -m pytest` | `No module named pytest` |
| Write to `/app/hack.txt` | `Read-only file system` |
| Linux capabilities (`CapBnd`) | `0000000000000000`, none available |
| `NoNewPrivs` | 1, so a process can't gain extra privileges |
| Limits | 256 MB of memory (about 45 MB in use) and 100 processes (2 in use) |
| `docker stop` | exits with code 0, a clean shutdown |

<img alt="The final container is healthy, can't write to its filesystem and has no Linux capabilities" src="screenshots/10-final-compose-hardening.png">

## 6. Failures caused on purpose

Both demos in [break-and-fix.md](break-and-fix.md) were run again on the fresh clone, with the same results:

| Demo | Result |
|---|---|
| A fake token copied in, then deleted | not visible in the container, but still readable in an image layer |
| The same Dockerfile with the allowlist `.dockerignore` | nothing found in any layer |
| `/health` changed to return `broken` | `1 failed, 4 passed`, the build stops, and the image ID stays the same |

## What is not covered

- The checks run by hand on one machine. There is no CI pipeline yet.
- There was no load test, so the memory and process limits are sized for a small demo.
