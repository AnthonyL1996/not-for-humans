# One image per project: tools, Claude Code and the project's dependencies. No project source, no credentials.
# node:22-bookworm-slim exists for arm64 (Apple Silicon) and amd64.
ARG BASE=node:22-bookworm-slim
FROM ${BASE}
ARG APT=""
ARG CLAUDE_VERSION
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends \
      python3 python3-venv git ca-certificates procps ${APT} && rm -rf /var/lib/apt/lists/*
RUN npm install -g --silent @anthropic-ai/claude-code@${CLAUDE_VERSION}
COPY src/ /work/
COPY setup.sh /opt/setup.sh
RUN cd /work && sh -e /opt/setup.sh && mkdir -p /opt/env && chmod -R a+rwX /opt/env \
    && cd / && rm -rf /work /opt/setup.sh /root/.cache /root/.npm /root/.local && mkdir /work
COPY proxy.py gateway.py mock_api.py /opt/bench/
ENV PATH=/opt/env/bin:${PATH}
WORKDIR /work
