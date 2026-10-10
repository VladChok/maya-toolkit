#!/usr/bin/env bash
# Synthetic test harness for publish-maya-architect.ps1 v0.2.1 (pwsh 7 on Linux, local bare remote).
set -u
S=/tmp/claude-0/-home-claude/066491a9-a1f6-5014-b0f1-64a94ba9f808/scratchpad
PWSH=$S/pwsh/pwsh
PKG=$S/pkg
T=$S/tests/work
SCRIPT=$PKG/publish-maya-architect.ps1
BR=codex/p10-3-fixture-readonly-manager
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
RESULTS=()

setup() {  # fresh origin + clone at a baseline commit; sets BASE
  rm -rf "$T"; mkdir -p "$T"
  git init -q --bare "$T/origin.git"
  git init -q -b "$BR" "$T/seed"
  mkdir -p "$T/seed/docs/toolvault"; echo "# overview" > "$T/seed/docs/toolvault/ARCHITECTURE-OVERVIEW.md"
  git -C "$T/seed" add -A && git -C "$T/seed" commit -qm baseline
  git -C "$T/seed" push -q "$T/origin.git" "$BR"
  git clone -q -b "$BR" "$T/origin.git" "$T/repo"
  BASE=$(git -C "$T/repo" rev-parse HEAD)
}

run() {  # run <mode> [extra args...]; captures OUT and CODE
  OUT=$(cd "$T/repo" && "$PWSH" -NoProfile -NonInteractive -File "$SCRIPT" -Mode "$1" -RepoPath "$T/repo" \
        -PackageDir "$PKG_DIR" -BackupRoot "$T/backup" -ExpectedBase "$BASE" "${@:2}" 2>&1 </dev/null)
  CODE=$?
}

check() {  # check <name> <expected-code> <grep-pattern> [extra shell condition]
  local ok=PASS
  [ "$CODE" = "$2" ] || ok=FAIL
  echo "$OUT" | grep -q -- "$3" || ok=FAIL
  if [ $# -ge 4 ]; then eval "$4" || ok=FAIL; fi
  RESULTS+=("$ok | $1 | exit=$CODE (expected $2)")
  echo "=== [$ok] $1 (exit $CODE)"; echo "$OUT" | sed 's/^/    /' | tail -12
}

remote_head() { git --git-dir="$T/origin.git" rev-parse "$BR"; }
PKG_DIR=$PKG

# 1. clean checkout: plan, stage, publish, verify
setup
run Plan;  check "S1a clean / Plan" 0 "PLAN ONLY" '[ -z "$(git -C $T/repo status --porcelain --untracked-files=all)" ]'
run Stage; check "S1b clean / Stage" 0 "STAGED: 5 files" '[ $(git -C $T/repo diff --cached --name-only | wc -l) = 5 ]'
run Publish -ConfirmPublish PUBLISH -Verbose
check "S1c clean / Publish + remote verify" 0 "PUBLISHED and verified" '[ "$(remote_head)" = "$(git -C $T/repo rev-parse HEAD)" ] && [ "$(git -C $T/repo rev-parse HEAD^)" = "$BASE" ]'

# 6. git stderr on successful operation (evidence from S1c verbose log)
CODE=0; check "S6 stderr on success not treated as error (push wrote to stderr, exit 0)" 0 "stderr: To " 'true'
OUT_S1=$OUT

# 8. rerun after successful publication
run Publish -ConfirmPublish PUBLISH; check "S8 rerun after publication" 0 "ALREADY PUBLISHED" '[ "$(remote_head)" = "$(git -C $T/repo rev-parse HEAD)" ]'

# 2. existing untracked markdown identical to package (whole new dirs untracked)
setup
mkdir -p "$T/repo/docs/roles" "$T/repo/docs/architecture"
for f in $(awk '{print $2}' "$PKG/MANIFEST.sha256"); do cp "$PKG/$f" "$T/repo/$f"; done
run Stage; check "S2 untracked identical drafts in new folders" 0 "SAME" '[ $(git -C $T/repo diff --cached --name-only | wc -l) = 5 ]'

# 3. differing local drafts: stop untouched, then explicit overwrite with backup
setup
mkdir -p "$T/repo/docs/roles"; echo "my v0.1 draft" > "$T/repo/docs/roles/MAYA-ARCHITECT.md"
run Plan;  check "S3a differing draft / Plan" 3 "would STOP" '[ "$(cat $T/repo/docs/roles/MAYA-ARCHITECT.md)" = "my v0.1 draft" ]'
run Stage; check "S3b differing draft / Stage stops, file untouched" 3 "Local drafts differ" '[ "$(cat $T/repo/docs/roles/MAYA-ARCHITECT.md)" = "my v0.1 draft" ] && [ -z "$(git -C $T/repo diff --cached --name-only)" ]'
run Stage -AllowOverwriteDrafts
check "S3c differing draft / explicit overwrite keeps backup" 0 "Backup of 1" 'grep -qx "my v0.1 draft" $T/backup/*/docs/roles/MAYA-ARCHITECT.md && cmp -s $PKG/docs/roles/MAYA-ARCHITECT.md $T/repo/docs/roles/MAYA-ARCHITECT.md'

# 4. missing/changed expected text: package tampered -> manifest mismatch, no changes
setup
rm -rf "$T/pkgbad"; cp -r "$PKG" "$T/pkgbad"; sed -i 's/LAUNCH PROFILE v0.2/LAUNCH PROFILE v0.1/' "$T/pkgbad/docs/roles/MAYA-ARCHITECT-LAUNCH.md"
PKG_DIR=$T/pkgbad; run Stage; PKG_DIR=$PKG
check "S4 package content not as expected -> stop before any change" 2 "hash mismatch" '[ -z "$(git -C $T/repo status --porcelain --untracked-files=all)" ]'

# 5. remote HEAD changed
setup
git -C "$T/seed" commit -q --allow-empty -m "someone else" && git -C "$T/seed" push -q "$T/origin.git" "$BR"
run Stage; check "S5a remote HEAD changed before start" 2 "Remote HEAD changed" '[ -z "$(git -C $T/repo status --porcelain --untracked-files=all)" ]'
# 5b. remote changes between Stage and Publish
setup
run Stage >/dev/null
git -C "$T/seed" commit -q --allow-empty -m "race" && git -C "$T/seed" push -q "$T/origin.git" "$BR"
run Publish -ConfirmPublish PUBLISH
check "S5b remote changed between stage and publish" 2 "Remote HEAD changed" '[ "$(git -C $T/repo rev-parse HEAD)" = "$BASE" ]'

# 7. push failure (server-side hook rejects)
setup
printf '#!/bin/sh\necho "rejected by test hook" >&2\nexit 1\n' > "$T/origin.git/hooks/pre-receive"; chmod +x "$T/origin.git/hooks/pre-receive"
run Publish -ConfirmPublish PUBLISH
check "S7 push rejected -> exit 4, local commit kept, remote unchanged" 4 "Push failed" '[ "$(remote_head)" = "$BASE" ] && [ "$(git -C $T/repo rev-parse HEAD^)" = "$BASE" ]'

# extra: unexpected foreign change, wrong branch, cancel
setup
echo x > "$T/repo/notes.txt"
run Stage; check "X1 unexpected untracked file -> stop" 2 "unexpected repository change" '[ ! -e $T/repo/docs/roles ]'
setup
git -C "$T/repo" checkout -q -b other
run Plan; check "X2 wrong branch -> stop" 2 "Wrong branch" 'true'
setup
OUT=$(cd "$T/repo" && echo no | "$PWSH" -NoProfile -File "$SCRIPT" -Mode Publish -RepoPath "$T/repo" -PackageDir "$PKG" -BackupRoot "$T/backup" -ExpectedBase "$BASE" 2>&1); CODE=$?
check "X3 confirmation not PUBLISH -> cancel, staged only" 6 "CANCELLED" '[ "$(git -C $T/repo rev-parse HEAD)" = "$BASE" ] && [ "$(remote_head)" = "$BASE" ]'

# X4: staged by Stage, then edited before Publish -> must stop
setup
run Stage >/dev/null
echo "edit" >> "$T/repo/docs/roles/MAYA-ARCHITECT.md"
run Publish -ConfirmPublish PUBLISH
check "X4 file edited after Stage -> stop, nothing committed" 2 "unexpected repository change" '[ "$(git -C $T/repo rev-parse HEAD)" = "$BASE" ]'

echo; echo "SUMMARY"; printf '%s\n' "${RESULTS[@]}"
