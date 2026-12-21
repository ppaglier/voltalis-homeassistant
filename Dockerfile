## ------------------------------- Python base Stage ------------------------------ ##
ARG PYTHON_VERSION=3.14
FROM python:${PYTHON_VERSION}-slim AS python-base

RUN --mount=type=cache,target=/var/cache/apt \
    apt-get update && apt-get install --no-install-recommends -y \
        build-essential \
        g++ \
        ffmpeg \
        libpcap-dev \
        libturbojpeg0 \
        libjpeg62-turbo-dev \
        curl \
        ca-certificates \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# 2. Téléchargement du binaire go2rtc (aarch64)
RUN curl -L -o /usr/bin/go2rtc https://github.com/AlexxIT/go2rtc/releases/latest/download/go2rtc_linux_arm64 \
    && chmod +x /usr/bin/go2rtc

# uv manages the virtual environment, outside /app: compose.yaml mounts a volume on /app/.venv
# to hide the host's .venv. Home Assistant runs from /opt/venv/bin, added to PATH.
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /uvx /bin/
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    VIRTUAL_ENV=/opt/venv \
    UV_PYTHON_PREFERENCE=only-system \
    UV_PYTHON_DOWNLOADS=never \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy
ENV PATH="${VIRTUAL_ENV}/bin:${PATH}"


## ------------------------------- Base builder Stage ------------------------------ ##
FROM python-base AS builder-base

WORKDIR /app

# Copy Dependencies
COPY uv.lock pyproject.toml README.md .python-version ./

# [OPTIONAL] Validate the lock file matches pyproject.toml
RUN uv lock --check


## ------------------------------- Dev Builder Stage ------------------------------ ##
FROM builder-base AS builder-dev

# Install all dependencies, then packages Home Assistant would otherwise install at runtime:
# zlib_ng & isal speed up compression, and pymicro-vad is built from source.
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project \
    && uv pip install zlib_ng isal \
    && uv pip install --reinstall --no-binary pymicro-vad pymicro-vad


## ------------------------------- Dev Stage ------------------------------ ##
FROM builder-dev AS dev

WORKDIR /app

ENV TZ="Europe/Paris"

# Load libstdc++ globally to garante the export of C++ symbols
ENV LD_PRELOAD="/usr/lib/aarch64-linux-gnu/libstdc++.so.6"

# Enable Python 3.14 experimental JIT for improved performance (5-15% speed increase)
ENV PYTHON_JIT=1


# Copy all files of the application
COPY . .

ENV SETUP_PORT=80
EXPOSE 80

# Run Application
ENTRYPOINT [ "hass", "--config", "/config", "--debug" ]