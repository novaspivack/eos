# Reference Zero-Trust EOS Metaswarm Sandbox Image (eos-zero-trust-sandbox:0.8)
# Non-root eosuser, root-owned /.eos-sandbox-verified marker, no sudo,
# no host credential mounts, and conservative HOME inside /workspace/.eos-local.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/workspace/.eos-local/sandbox-home

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        bash \
        ca-certificates \
        git \
        openssh-client \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir PyYAML \
    && useradd --create-home --shell /bin/bash eosuser \
    && touch /.eos-sandbox-verified \
    && chmod 0444 /.eos-sandbox-verified \
    && mkdir -p /workspace \
    && chown eosuser:eosuser /workspace

USER eosuser
WORKDIR /workspace
CMD ["/bin/bash"]
