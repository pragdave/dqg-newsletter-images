#!/usr/bin/env bash
# Sets up (or reuses) a local virtualenv and runs dqg-newsletter.
#
# Usage:
#   ./run.sh run --input /path/to/heic/photos --config config.yaml
#   ./run.sh convert --input /path/to/heic/photos --config config.yaml
#   ./run.sh select --config config.yaml
#   ./run.sh layout --config config.yaml
#   ./run.sh render --config config.yaml

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

VENV_DIR=".venv"

if [ ! -d "$VENV_DIR" ]; then
    echo "==> Creating virtualenv at $VENV_DIR"
    python3 -m venv "$VENV_DIR"
fi

# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"

echo "==> Installing dependencies"
pip install --quiet --upgrade pip
pip install --quiet -e .

exec dqg-newsletter "$@"
