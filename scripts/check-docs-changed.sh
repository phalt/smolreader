#!/bin/sh
changed=$(git diff --name-only "$1"...HEAD)
echo "$changed" | grep -q '^src/' || exit 0
echo "$changed" | grep -q '^docs/' && exit 0
echo "This pull request changes src/ but no page in docs/. Update the page for the feature, or add the no-docs label."
exit 1
