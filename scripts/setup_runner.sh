#!/bin/bash
# ServeDiff v1: build the llama.cpp runner from source.
#
# Clones ggml-org/llama.cpp at the pinned commit (e95426f, the commit the
# probe validated against) and builds llama-server and llama-cli.
# Idempotent: if the checkout already exists at the pinned commit, the
# clone/checkout is skipped and only a missing build is (re)built.
# Cost: $0. Requires git, cmake, a C/C++ compiler. No account.
#
# Usage: scripts/setup_runner.sh [dest-dir]   (default: ./llama.cpp)
set -euo pipefail

DEST="${1:-./llama.cpp}"
COMMIT="e95426f"
REPO="https://github.com/ggml-org/llama.cpp"

if [ -d "$DEST/.git" ]; then
  echo "checkout exists at $DEST"
  CURRENT="$(git -C "$DEST" rev-parse --short=7 HEAD)"
  if [ "$CURRENT" != "$COMMIT" ]; then
    echo "checking out pinned commit $COMMIT (was $CURRENT)"
    git -C "$DEST" fetch --quiet origin "$COMMIT"
    git -C "$DEST" checkout --quiet "$COMMIT"
  else
    echo "already at pinned commit $COMMIT"
  fi
else
  echo "cloning $REPO at $COMMIT into $DEST"
  git clone --quiet "$REPO" "$DEST"
  git -C "$DEST" checkout --quiet "$COMMIT"
fi

echo "building llama-server and llama-cli (Release)"
cmake -S "$DEST" -B "$DEST/build" -DCMAKE_BUILD_TYPE=Release > "$DEST/build.log" 2>&1
cmake --build "$DEST/build" --target llama-server llama-cli -j"${JOBS:-$(nproc)}" >> "$DEST/build.log" 2>&1

echo "built:"
echo "  $DEST/build/bin/llama-server"
echo "  $DEST/build/bin/llama-cli"
echo "  commit: $(git -C "$DEST" rev-parse --short=7 HEAD)"
