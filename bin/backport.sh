#!/usr/bin/env bash
#
# Backport a merged GitHub PR onto another branch.
#
# Usage:
#   backport.sh <pr-number> <target-branch>
#   backport.sh --continue        # after resolving cherry-pick conflicts
#
# Env:
#   REMOTE   remote to fetch from (default: origin)
#
# Requires: git >= 2.32 (for `commit --trailer`), gh (authenticated).
#
# The commits are taken from refs/pull/<n>/head, i.e. the PR's commits as
# they were reviewed. This works regardless of how the PR was merged (merge
# commit, squash, or rebase-merge), since GitHub keeps that ref even after
# the source branch is deleted. Merge commits inside the PR are skipped.

set -euo pipefail

REMOTE="${REMOTE:-origin}"

die() { echo "error: $*" >&2; exit 1; }
info() { echo "==> $*" >&2; }

git rev-parse --git-dir >/dev/null 2>&1 || die "not inside a git repository"
STATE_FILE="$(git rev-parse --git-path backport-state)"

add_trailers() {
    local pr="$1" base="$2"
    info "Adding 'Backport-Of: #$pr' trailer to $(git rev-list --count "$base"..HEAD) commit(s)"
    # addIfDifferent makes this idempotent if the trailer is already present.
    git rebase --quiet \
        --exec "git -c trailer.ifexists=addIfDifferent commit --amend --no-edit --no-verify --quiet --trailer 'Backport-Of: #$pr'" \
        "$base"
}

finish() {
    local pr="$1" branch="$2" base="$3" target="$4" title="$5" issues="$6"
    add_trailers "$pr" "$base"
    rm -f "$STATE_FILE"

    local body="Backport of #$pr"
    if [[ -n "$issues" ]]; then
        # Mentioning the issues cross-references the backport on each issue.
        # Closing keywords are ignored for PRs into non-default branches, so
        # the 'Development' sidebar link (if wanted) must be set by hand.
        body+=" (issues: ${issues// /, })"
    fi

    info "Done. Branch '$branch' is ready:"
    git --no-pager log --format='  %h %s' "$base"..HEAD >&2
    cat >&2 <<EOF

Next steps:
  git push -u $REMOTE $branch
  gh pr create --base $target --head $branch \\
      --title "[$target] $title" --body "$body"
EOF
}

# --- continue mode -----------------------------------------------------------
if [[ "${1:-}" == "--continue" ]]; then
    [[ -f "$STATE_FILE" ]] || die "no backport in progress"
    if git rev-parse -q --verify CHERRY_PICK_HEAD >/dev/null \
        || [[ -d "$(git rev-parse --git-path sequencer)" ]]; then
        die "cherry-pick still in progress; resolve and run 'git cherry-pick --continue' first"
    fi
    # shellcheck source=/dev/null
    source "$STATE_FILE"
    [[ "$(git branch --show-current)" == "$BP_BRANCH" ]] \
        || die "expected to be on '$BP_BRANCH'"
    finish "$BP_PR" "$BP_BRANCH" "$BP_BASE" "$BP_TARGET" "$BP_TITLE" "${BP_ISSUES:-}"
    exit 0
fi

# --- normal mode -------------------------------------------------------------
[[ $# -eq 2 ]] || die "usage: $0 <pr-number> <target-branch> | $0 --continue"
PR="$1"
TARGET="$2"
[[ "$PR" =~ ^[0-9]+$ ]] || die "PR number must be numeric"

command -v gh >/dev/null || die "gh CLI not found"
[[ -f "$STATE_FILE" ]] && die "a backport is already in progress (see $STATE_FILE); use --continue or remove it"
git diff --quiet && git diff --cached --quiet || die "working tree has uncommitted changes"

info "Looking up PR #$PR"
STATE="$(gh pr view "$PR" --json state --jq .state)"
[[ "$STATE" == "MERGED" ]] || die "PR #$PR is not merged (state: $STATE)"
HEAD_REF="$(gh pr view "$PR" --json headRefName --jq .headRefName)"
TITLE="$(gh pr view "$PR" --json title --jq .title)"
# Issues of the source PR: those linked to it on GitHub (closing references,
# including ones linked via the sidebar) plus any '[#1234]' in the title.
# Either source may be empty.
REPO="$(gh repo view --json nameWithOwner --jq .nameWithOwner)"
ISSUES="$(
    {
        gh pr view "$PR" --json closingIssuesReferences --jq \
            ".closingIssuesReferences[]
             | (.repository.owner.login + \"/\" + .repository.name) as \$r
             | if \$r == \"$REPO\" then \"#\(.number)\" else \"\(\$r)#\(.number)\" end"
        grep -oE '\[#[0-9]+\]' <<<"$TITLE" | tr -d '[]' || true
    } | awk 'NF && !seen[$0]++' | paste -sd' ' -
)"
[[ -n "$ISSUES" ]] && info "Linked issue(s): $ISSUES"
mapfile -t PR_COMMITS < <(gh pr view "$PR" --json commits --jq '.commits[].oid')
[[ ${#PR_COMMITS[@]} -gt 0 ]] || die "PR #$PR has no commits"
[[ ${#PR_COMMITS[@]} -ge 250 ]] && info "warning: GitHub caps the commit list at 250; PR may be truncated"

BRANCH="backport/$TARGET/$HEAD_REF"
git show-ref --verify --quiet "refs/heads/$BRANCH" && die "branch '$BRANCH' already exists"

info "Fetching PR head and $REMOTE/$TARGET"
git fetch --quiet "$REMOTE" "refs/pull/$PR/head" \
    "+refs/heads/$TARGET:refs/remotes/$REMOTE/$TARGET"

for c in "${PR_COMMITS[@]}"; do
    git cat-file -e "$c^{commit}" 2>/dev/null \
        || die "commit $c not found after fetching refs/pull/$PR/head"
done

# Drop merge commits (e.g. "Merge main into feature"), keep original order.
mapfile -t COMMITS < <(git rev-list --no-walk=unsorted --no-merges "${PR_COMMITS[@]}")
[[ ${#COMMITS[@]} -gt 0 ]] || die "no non-merge commits to backport"

BASE="$(git rev-parse "$REMOTE/$TARGET")"
info "Creating '$BRANCH' from $REMOTE/$TARGET ($(git rev-parse --short "$BASE"))"
git switch --quiet --no-track -c "$BRANCH" "$BASE"

# Save state so --continue can finish after a conflict.
{
    printf 'BP_PR=%q\n' "$PR"
    printf 'BP_BRANCH=%q\n' "$BRANCH"
    printf 'BP_BASE=%q\n' "$BASE"
    printf 'BP_TARGET=%q\n' "$TARGET"
    printf 'BP_TITLE=%q\n' "$TITLE"
    printf 'BP_ISSUES=%q\n' "$ISSUES"
} > "$STATE_FILE"

info "Cherry-picking ${#COMMITS[@]} commit(s)"
if ! git cherry-pick --allow-empty "${COMMITS[@]}"; then
    cat >&2 <<EOF

Cherry-pick stopped on a conflict. To finish:
  1. resolve the conflicts and 'git add' the files
  2. git cherry-pick --continue   (repeat until all commits are applied)
  3. $0 --continue

To give up instead:
  git cherry-pick --abort && git switch - && git branch -D $BRANCH && rm $STATE_FILE
EOF
    exit 1
fi

finish "$PR" "$BRANCH" "$BASE" "$TARGET" "$TITLE" "$ISSUES"
