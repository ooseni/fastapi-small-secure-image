# Break and fix

Two failures I caused on purpose, what they looked like, and what stops them.

## 1. A secret that survives being deleted

- **Break:** `break-fix/Dockerfile.leaky` runs `COPY . .` and then `rm -f .env`. Its own ignore file is a denylist that forgets to name `.env`. The token is fake.
- **Symptom:** the container looks clean, because `ls -a /app` shows no `.env`. Searching the exported image layers still prints `API_TOKEN=fake-demo-token-not-real`.
- **Cause:** every instruction adds a layer. `rm` hides the file in a later layer, but the layer that copied it still ships, and anyone who can pull the image can read it.
- **Fix:** build the same Dockerfile with the root allowlist `.dockerignore`. `.env` never enters the build, and the same search finds nothing.
- **In real life:** a secret that reached a pushed image is leaked. Rotate it first, then rebuild.

![The deleted secret is still in a layer until the allowlist keeps it out](screenshots/12-break-fix-secret-in-layer.png)

## 2. Broken code that can't become an image

- **Break:** I changed the `/health` response in `app/main.py` from `ok` to `broken`.
- **Symptom:** the build stops in the test stage with `1 failed, 4 passed`.
- **Cause:** the final stage copies the code from the test stage, so Docker has to run the tests first.
- **Fix:** `git restore app/main.py`, then rebuild. The `quotes-api:final` image ID was the same before and after the failed build, so the last good image was never replaced.

![A failing test stops the build and the old image stays](screenshots/13-break-fix-test-gate.png)
