#!/bin/sh
set -e
cd "${CLAUDE_PROJECT_DIR:-.}"
make hooks
