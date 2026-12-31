#!/usr/bin/env bash
# Run ToastFish on Ubuntu 22.04.5 (Python 3 + GTK3).
set -euo pipefail
LINUX_DIR="$(cd "$(dirname "$0")" && pwd)"
export PYTHONPATH="${LINUX_DIR}${PYTHONPATH:+:${PYTHONPATH}}"
cd "$LINUX_DIR"
exec python3 -m toastfish "$@"
