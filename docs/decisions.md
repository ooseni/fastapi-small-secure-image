# Design decisions

Each decision records what I chose, what I compared it with, and the evidence. Measurements are in [size-log.md](size-log.md).

## D0: Measure a naive baseline first

- **Context:** The goal is an image that is smaller and safer than a typical first attempt. Without a measured starting point, "smaller" has nothing to compare against.
- **Decision:** Build `v0-naive` the way a first attempt often looks: the full `python:3.14` image, `COPY . .`, pip's default cache, and no `USER`.
- **Evidence:** v0 is 454 MB compressed and 1,310 MB unpacked, runs as root, ships `.git/` and `.venv/` inside the image, and takes about 16 seconds from container start to serving requests. Trivy finds 4,849 CVEs (570 high, 5 critical), and hadolint flags DL3042 (pip's download cache left in the image).
- **Outcome:** nothing in v0 is meant to ship. It is the yardstick for v1 to v4.
