#!/bin/sh
# Install golden-harness on this machine.
#
#   curl -fsSL https://raw.githubusercontent.com/mikaevnikita/golden-harness/main/install.sh | sh
#   curl -fsSL …/install.sh | sh -s -- --ref v3.3.0      a given release
#   ./install.sh --dev                                   use this checkout (for working on it)
#
# What it does: clones the repository at its newest release tag into $GOLDEN_HARNESS_HOME
# (default ~/.golden-harness), links the global skill /gh-setup into
# ${CLAUDE_CONFIG_DIR:-~/.claude}/skills/ and the command `golden-harness` into
# $GOLDEN_HARNESS_BIN (default ~/.local/bin). No repository is touched: run /gh-setup in a
# repository to install the workflow there. Later: `golden-harness update | uninstall`.
set -eu

REPO="${GOLDEN_HARNESS_REPO:-https://github.com/mikaevnikita/golden-harness.git}"
GH_HOME="${GOLDEN_HARNESS_HOME:-$HOME/.golden-harness}"
BIN_DIR="${GOLDEN_HARNESS_BIN:-$HOME/.local/bin}"

die() { echo "install.sh: $*" >&2; exit 1; }

ref="" dev=""
while [ $# -gt 0 ]; do
  case "$1" in
    --ref) [ $# -ge 2 ] || die "--ref needs a value"; ref="$2"; shift 2 ;;
    --dev|--link) dev=1; shift ;;
    *) die "unknown option: $1" ;;
  esac
done

command -v git >/dev/null || die "git is required"
command -v python3 >/dev/null || echo "warning: python3 (3.9+) is required by /gh-setup" >&2
command -v make >/dev/null || echo "warning: make is required by the workflow's gates" >&2

if [ -n "$dev" ]; then
  here="$(cd "$(dirname "$0")" && pwd -P)"
  [ -f "$here/template/.claude/gh/VERSION" ] || die "--dev runs from a golden-harness checkout"
  if [ -e "$GH_HOME" ] && [ ! -L "$GH_HOME" ]; then
    die "$GH_HOME exists; run 'golden-harness uninstall' first"
  fi
  ln -sfn "$here" "$GH_HOME"
elif [ -d "$GH_HOME/.git" ] && [ ! -L "$GH_HOME" ]; then
  echo "golden-harness is already installed in $GH_HOME; updating it."
  if [ -n "$ref" ]; then
    exec "$GH_HOME/bin/golden-harness" update --ref "$ref"
  fi
  exec "$GH_HOME/bin/golden-harness" update
else
  [ -e "$GH_HOME" ] && die "$GH_HOME exists and is not a golden-harness install; move it away"
  git clone --quiet "$REPO" "$GH_HOME"
  if [ -z "$ref" ]; then
    ref="$(git -C "$GH_HOME" tag -l 'v*' --sort=-v:refname | head -n 1)"
  fi
  if [ -n "$ref" ]; then
    git -C "$GH_HOME" checkout --quiet --detach "$ref" || die "no such tag or branch: $ref"
  fi
fi

"$GH_HOME/bin/golden-harness" link
echo "Installed golden-harness $("$GH_HOME/bin/golden-harness" version) in $GH_HOME."
case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) echo "Note: $BIN_DIR is not on your PATH; add it to use the 'golden-harness' command." ;;
esac
echo "Next: open Claude Code in a git repository and run /gh-setup."
