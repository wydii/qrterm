#!/usr/bin/env bash
set -euo pipefail

ALIAS_NAME="qr"
PYTHON_BIN="${PYTHON_BIN:-python3}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
MODULE_PATH="${REPO_ROOT}/src"

read -r -d '' ALIAS_TEMPLATE <<'EOF' || true
__ALIAS_NAME__() {
  PYTHONPATH="__MODULE_PATH____PYTHONPATH_SUFFIX__" __PYTHON_BIN__ -m qrterm.cli "$@"
}
EOF

ALIAS_SNIPPET="${ALIAS_TEMPLATE//__ALIAS_NAME__/${ALIAS_NAME}}"
ALIAS_SNIPPET="${ALIAS_SNIPPET//__MODULE_PATH__/${MODULE_PATH}}"
ALIAS_SNIPPET="${ALIAS_SNIPPET//__PYTHON_BIN__/${PYTHON_BIN}}"
PYTHONPATH_SUFFIX='${PYTHONPATH:+:${PYTHONPATH}}'
ALIAS_SNIPPET="${ALIAS_SNIPPET//__PYTHONPATH_SUFFIX__/${PYTHONPATH_SUFFIX}}"

usage() {
  cat <<USAGE
Usage: $0 [shell-rc-file]

Append a shell function named '${ALIAS_NAME}' that runs the bundled qrterm CLI
via python, making it available globally (outside virtual environments). When
no file is provided the script attempts to detect the current shell and chooses
~/.zshrc or ~/.bashrc. Run the script again with an explicit path if you want to
target a different rc file.
USAGE
}

ensure_dependency() {
  if "${PYTHON_BIN}" - <<'PY' >/dev/null 2>&1
import importlib
import sys

try:
    importlib.import_module("cv2")
except Exception:
    sys.exit(1)
PY
  then
    echo "opencv-python already available for ${PYTHON_BIN}"
    return
  fi

  echo "Installing opencv-python>=4.8 for ${PYTHON_BIN} (user scope)"
  if ! "${PYTHON_BIN}" -m pip install --user "opencv-python>=4.8"; then
    echo "Failed to install opencv-python. Please install it manually and rerun." >&2
    exit 1
  fi
}

# Determine the rc file target.
TARGET_RC="${1:-}"
if [[ -z "${TARGET_RC}" ]]; then
  CURRENT_SHELL="${SHELL:-}"
  case "${CURRENT_SHELL}" in
    *zsh)
      TARGET_RC="$HOME/.zshrc"
      ;;
    *bash)
      TARGET_RC="$HOME/.bashrc"
      ;;
    *)
      TARGET_RC="$HOME/.bashrc"
      ;;
  esac
fi

if [[ "${TARGET_RC}" == "-h" || "${TARGET_RC}" == "--help" ]]; then
  usage
  exit 0
fi

ensure_dependency

mkdir -p "$(dirname "${TARGET_RC}")"
touch "${TARGET_RC}"

if grep -Fq "qrterm.cli" "${TARGET_RC}"; then
  echo "qr alias already present in ${TARGET_RC}"
else
  printf '\n%s\n' "${ALIAS_SNIPPET}" >> "${TARGET_RC}"
  echo "Added qr() helper to ${TARGET_RC}"
fi

echo "Reload your shell configuration, e.g. by running:"
echo "  source ${TARGET_RC}"
echo "Then use '${ALIAS_NAME}' as a shortcut for the qrterm CLI from any shell."
