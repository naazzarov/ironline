#!/bin/bash
set -e
cd -- "$(dirname -- "$0")"

if [[ ! -x .venv/bin/python ]] || ! .venv/bin/python -c 'import pygame, pgzero' >/dev/null 2>&1; then
    python_bin=""
    candidates=(python3.13 python3.12 python3.11 python3.10 python3
                /Library/Frameworks/Python.framework/Versions/3.13/bin/python3
                /opt/homebrew/bin/python3.13)
    for candidate in "${candidates[@]}"; do
        if command -v "$candidate" >/dev/null 2>&1 &&
            "$candidate" -c 'import sys; sys.exit(not ((3, 10) <= sys.version_info[:2] <= (3, 13)))'; then
            python_bin="$candidate"
            break
        fi
    done
    if [[ -z "$python_bin" ]]; then
        printf '%s\n' "Ironline requires Python 3.10 to 3.13. Install it, then open this launcher again."
        exit 1
    fi
    "$python_bin" -m venv .venv
    .venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
fi

exec .venv/bin/python -B game.py
