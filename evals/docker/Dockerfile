# One image for the agent and the grader: libcsp build tools are preinstalled,
# so neither spends turns or time installing dependencies.
FROM debian:bookworm
RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential clang cmake ninja-build pkg-config check libzmq3-dev \
      cppcheck python3 git ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
ARG NODE_MAJOR=22
RUN curl -fsSL https://deb.nodesource.com/setup_${NODE_MAJOR}.x | bash - \
    && apt-get install -y --no-install-recommends nodejs && rm -rf /var/lib/apt/lists/*
ARG CLAUDE_CODE_VERSION=2.1.341
RUN npm install -g @anthropic-ai/claude-code@${CLAUDE_CODE_VERSION}
RUN useradd -m -u 1000 agent
USER agent
RUN git config --global user.name agent && git config --global user.email agent@localhost \
    && git config --global --add safe.directory '*'
WORKDIR /work
