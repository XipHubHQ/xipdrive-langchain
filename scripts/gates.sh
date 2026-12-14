#!/bin/sh
# The repository's gate, run before every pull request: the package formatted and linted by ruff,
# typechecked by mypy with its specs and example, and built. The specs run by uv run --no-sync
# pytest, in the test workflow and before each release, not here. Nothing is fetched: uv runs
# offline, on the environment uv sync --locked made, and builds with its own backend.
set -eu
cd "$(dirname "$0")/.."
export UV_OFFLINE=1

uv run --no-sync ruff format --check .
uv run --no-sync ruff check .
uv run --no-sync mypy

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
uv build --out-dir "$work"
echo "Gates: GREEN"
