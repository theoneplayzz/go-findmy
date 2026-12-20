ARG BUILD_FROM=ghcr.io/home-assistant/amd64-base-debian:bookworm

# Local build from this fork (branch with the "Mac OS X;" client-info patch), no prebuilt image.
FROM golang:1.27-bookworm AS build
ARG FORK_BRANCH=claude/project-thread-3nwt6b
# Bump to force a fresh clone (Docker would otherwise reuse the cached clone layer).
ARG BUILD_REV=2
RUN echo "rev ${BUILD_REV}" && git clone --depth 1 --branch "${FORK_BRANCH}" https://github.com/theoneplayzz/go-findmy /build
WORKDIR /build
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /go-findmy ./cmd/go-findmy

FROM $BUILD_FROM AS osfe
RUN apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates python3 python3-venv \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/os-findmy-e
RUN git clone https://github.com/sacca97/os-findmy-e . \
 && git checkout --quiet 374d838 \
 && rm -rf .git \
 && python3 -m venv .venv \
 && .venv/bin/pip install --no-cache-dir -r requirements.txt \
 && .venv/bin/pip uninstall -y pip setuptools

FROM $BUILD_FROM
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl p7zip-full ca-certificates python3 \
 && rm -rf /var/lib/apt/lists/*
COPY --from=osfe /opt/os-findmy-e /opt/os-findmy-e
COPY --from=build /build/sidecar/anisette_sidecar.py /opt/anisette_sidecar.py
COPY --from=build /go-findmy /usr/local/bin/go-findmy
COPY run.sh /run.sh
CMD ["/run.sh"]
