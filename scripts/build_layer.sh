#!/usr/bin/env bash
# Build the Lambda layer with strands-agents for Python 3.13 on arm64 (no Docker needed).
# Output: infra/layer/python/  (picked up automatically by the CDK stack)
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf infra/layer
uv pip install --target infra/layer/python \
  --python-platform aarch64-manylinux2014 --python-version 3.13 \
  --only-binary :all: strands-agents
du -sh infra/layer
