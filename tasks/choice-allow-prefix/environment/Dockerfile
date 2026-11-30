FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates less\
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN git init -q \
    && git fetch -q --depth 1 https://github.com/pallets/click cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 \
    && git checkout -q FETCH_HEAD \
    && pip install -e . pytest==9.2.0

# Non-root agent user (Harbor lint: root-agent). /app must be writable by it; git must trust /app
# even when the oracle/verifier touches it as another user.
RUN useradd --create-home --uid 1000 agent \
    && chown -R agent:agent /app \
    && git config --system --add safe.directory /app
