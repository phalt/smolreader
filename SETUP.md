---
title: Set up the smolreader repository
description: One-time setup for the rules of the main branch on GitHub, and for the docs site.
---

# Setting up smolreader

Do this one time, after you make the repository public. Run this runbook with [rundot](https://github.com/phalt/rundot):

```sh
rundot SETUP.md
```

You can also copy the commands. They need the [GitHub CLI](https://cli.github.com), signed in as an admin of the repository.

## Set the branch rules

This step copies the `main-protection` ruleset from phalt/smolscribe to phalt/smolreader. If smolreader already has a ruleset with that name, the step replaces it, so you can run it again.

- No deletion and no force push.
- Changes come in a pull request with 1 approval. All review threads are resolved. Squash or rebase merge only.
- Linear history.
- Signed commits.
- The `test` check passes on a branch that is up to date with `main`. The `ci` workflow in both repositories has a job with that name.
- Repository admins can bypass the ruleset.

```sh run
set -eu
from=repos/phalt/smolscribe/rulesets
to=repos/phalt/smolreader/rulesets
find='.[] | select(.name == "main-protection") | .id'
fields='{name, target, enforcement, bypass_actors, conditions, rules}'

source_id=$(gh api "$from" --jq "$find")
ruleset=$(gh api "$from/$source_id" --jq "$fields")
target_id=$(gh api "$to" --jq "$find")

if [ -n "$target_id" ]; then
  printf '%s' "$ruleset" | gh api -X PUT "$to/$target_id" --input - --silent
else
  printf '%s' "$ruleset" | gh api -X POST "$to" --input - --silent
fi
```

## Check the branch rules

This step prints `The rules are the same`, or it shows the difference and fails.

```sh run
set -eu
show() {
  id=$(gh api "repos/phalt/$1/rulesets" --jq '.[] | select(.name == "main-protection") | .id')
  gh api "repos/phalt/$1/rulesets/$id" \
    --jq '{name, target, enforcement, bypass_actors, conditions}, (.rules | sort_by(.type) | .[])'
}
want=$(show smolscribe)
have=$(show smolreader)

if [ "$want" = "$have" ]; then
  echo "The rules are the same"
else
  printf 'smolscribe:\n%s\n\nsmolreader:\n%s\n' "$want" "$have"
  exit 1
fi
```

## Turn on the docs site

The `deploy-docs` workflow runs `make deploy-docs` on each push to `main`. It pushes the built docs to the `gh-pages` branch. This step tells GitHub Pages to serve that branch at `https://phalt.github.io/smolreader/`. You can run it again.

The site is public. GitHub Pages on a private repository needs GitHub Pro.

```sh run
set -eu
pages=repos/phalt/smolreader/pages

if ! gh api repos/phalt/smolreader/branches/gh-pages --silent; then
  echo "No gh-pages branch. Wait for the deploy-docs workflow, then run this step again."
  exit 1
fi
if gh api "$pages" --silent 2>/dev/null; then
  gh api -X PUT "$pages" -f 'source[branch]=gh-pages' -f 'source[path]=/'
else
  gh api -X POST "$pages" -f 'source[branch]=gh-pages' -f 'source[path]=/' --silent
fi
```

The first build takes some minutes. This step waits for the site for up to 10 minutes:

```sh run
site=https://phalt.github.io/smolreader/
for _ in $(seq 60); do
  if curl -fsSI -o /dev/null "$site" 2>/dev/null; then
    echo "The site is live: $site"
    exit 0
  fi
  sleep 10
done
echo "The site is not live after 10 minutes. See https://github.com/phalt/smolreader/actions"
exit 1
```
