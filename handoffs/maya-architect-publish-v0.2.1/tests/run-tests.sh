#!/usr/bin/env bash
# Synthetic regression harness for publish-maya-architect.ps1 (v0.2.3).
#
# Requirements: bash, git >= 2.28, PowerShell 7+ as `pwsh` on PATH (or PWSH=/path/to/pwsh), mkfifo.
# Usage:        tests/run-tests.sh            (from anywhere; paths are derived from this file)
# Isolation:    every scenario builds a fresh local bare `origin` + clone inside a mktemp directory.
#               No network, no GitHub, nothing outside the temp directory is written.
# Output:       per-scenario log + SUMMARY; exit code = number of failed scenarios.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
PKG=$(cd "$HERE/.." && pwd)
SCRIPT=$PKG/publish-maya-architect.ps1
PWSH=${PWSH:-$(command -v pwsh || true)}
[ -x "$PWSH" ] || { echo "pwsh not found; set PWSH=/path/to/pwsh"; exit 99; }
WORK=$(mktemp -d "${TMPDIR:-/tmp}/maya-publish-tests.XXXXXX")
trap 'rm -rf "$WORK"' EXIT
T=$WORK/case
BR=codex/p10-3-fixture-readonly-manager
export GIT_AUTHOR_NAME=test GIT_AUTHOR_EMAIL=test@example.invalid GIT_COMMITTER_NAME=test GIT_COMMITTER_EMAIL=test@example.invalid
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
RESULTS=(); FAILS=0
echo "pwsh: $("$PWSH" -NoProfile -c '$PSVersionTable.PSVersion.ToString()') | git: $(git --version) | work: <mktemp>"

setup() {  # fresh origin + clone at a baseline commit; sets BASE
  rm -rf "$T"; mkdir -p "$T"
  git init -q --bare "$T/origin.git"
  git init -q -b "$BR" "$T/seed"
  mkdir -p "$T/seed/docs/toolvault"; echo "# overview" > "$T/seed/docs/toolvault/ARCHITECTURE-OVERVIEW.md"
  git -C "$T/seed" add -A && git -C "$T/seed" commit -qm baseline
  git -C "$T/seed" push -q "$T/origin.git" "$BR" 2>/dev/null
  git clone -q -b "$BR" "$T/origin.git" "$T/repo"
  BASE=$(git -C "$T/repo" rev-parse HEAD)
}
foreign_commit() { git -C "$T/seed" commit -q --allow-empty -m "$1" && git -C "$T/seed" push -q "$T/origin.git" "$BR" 2>/dev/null; }

run() {  # run <mode> [extra args...]; sets OUT and CODE
  OUT=$(cd "$T/repo" && "$PWSH" -NoProfile -NonInteractive -File "$SCRIPT" -Mode "$1" -RepoPath "$T/repo" \
        -PackageDir "$PKG_DIR" -BackupRoot "$T/backup" -ExpectedBase "$BASE" "${@:2}" 2>&1 </dev/null)
  CODE=$?
}

# run_paused <shell-cmd>: Publish without -ConfirmPublish; while the script waits at the
# confirmation prompt, run <shell-cmd> (the tampering), then answer PUBLISH.
run_paused() {
  local fifo=$T/stdin.fifo log=$T/paused.log; rm -f "$fifo"; mkfifo "$fifo"
  (cd "$T/repo" && "$PWSH" -NoProfile -File "$SCRIPT" -Mode Publish -RepoPath "$T/repo" -PackageDir "$PKG_DIR" \
      -BackupRoot "$T/backup" -ExpectedBase "$BASE" <"$fifo" >"$log" 2>&1; echo $? >"$T/paused.code") &
  exec 9>"$fifo"
  for _ in $(seq 1 300); do grep -q "Type PUBLISH" "$log" 2>/dev/null && break; sleep 0.1; done
  eval "$1"
  echo PUBLISH >&9; exec 9>&-
  wait; OUT=$(cat "$log"); CODE=$(cat "$T/paused.code")
}

check() {  # check <name> <expected-code> <grep-pattern> [extra shell condition]
  local ok=PASS
  [ "$CODE" = "$2" ] || ok=FAIL
  printf '%s' "$OUT" | grep -q -- "$3" || ok=FAIL
  if [ $# -ge 4 ]; then eval "$4" || ok=FAIL; fi
  [ $ok = PASS ] || FAILS=$((FAILS+1))
  RESULTS+=("$ok | $1 | exit=$CODE (expected $2)")
  echo "=== [$ok] $1 (exit $CODE)"; printf '%s\n' "$OUT" | sed 's/^/    /' | tail -8
}
remote_head() { git --git-dir="$T/origin.git" rev-parse "$BR"; }
clean() { [ -z "$(git -C "$T/repo" status --porcelain --untracked-files=all)" ]; }
PKG_DIR=$PKG

# ---- v0.2.1 regression set -------------------------------------------------------------
setup
run Plan;  check "S1a clean / Plan" 0 "PLAN ONLY" 'clean'
run Stage; check "S1b clean / Stage" 0 "STAGED: 5 files" '[ $(git -C $T/repo diff --cached --name-only | wc -l) = 5 ]'
run Publish -ConfirmPublish PUBLISH -Verbose
check "S1c clean / Publish + remote verify" 0 "PUBLISHED and verified" '[ "$(remote_head)" = "$(git -C $T/repo rev-parse HEAD)" ] && [ "$(git -C $T/repo rev-parse HEAD^)" = "$BASE" ]'
check "S6 git stderr on successful push is not an error" 0 "stderr: To " 'true'
run Publish -ConfirmPublish PUBLISH
check "S8/B1 rerun after publication -> ALREADY PUBLISHED / CLEAN" 0 "ALREADY PUBLISHED / CLEAN" 'clean'

setup
mkdir -p "$T/repo/docs/roles" "$T/repo/docs/architecture"
for f in $(awk '{print $2}' "$PKG/MANIFEST.sha256"); do cp "$PKG/$f" "$T/repo/$f"; done
run Stage; check "S2 untracked identical drafts in new folders" 0 "SAME" '[ $(git -C $T/repo diff --cached --name-only | wc -l) = 5 ]'

setup
mkdir -p "$T/repo/docs/roles"; echo "my v0.1 draft" > "$T/repo/docs/roles/MAYA-ARCHITECT.md"
run Plan;  check "S3a differing draft / Plan" 3 "would STOP" '[ "$(cat $T/repo/docs/roles/MAYA-ARCHITECT.md)" = "my v0.1 draft" ]'
run Stage; check "S3b differing draft / Stage stops, file untouched" 3 "Local drafts differ" '[ "$(cat $T/repo/docs/roles/MAYA-ARCHITECT.md)" = "my v0.1 draft" ] && [ -z "$(git -C $T/repo diff --cached --name-only)" ]'
run Stage -AllowOverwriteDrafts
check "S3c differing draft / explicit overwrite keeps backup" 0 "Backup of 1" 'grep -qx "my v0.1 draft" $T/backup/*/docs/roles/MAYA-ARCHITECT.md && cmp -s $PKG/docs/roles/MAYA-ARCHITECT.md $T/repo/docs/roles/MAYA-ARCHITECT.md'

setup
rm -rf "$WORK/pkgbad"; mkdir -p "$WORK/pkgbad"; cp -r "$PKG/docs" "$PKG/MANIFEST.sha256" "$SCRIPT" "$WORK/pkgbad/"
sed -i 's/LAUNCH PROFILE v0.2/LAUNCH PROFILE v0.1/' "$WORK/pkgbad/docs/roles/MAYA-ARCHITECT-LAUNCH.md"
PKG_DIR=$WORK/pkgbad; run Stage; PKG_DIR=$PKG
check "S4 package content not as expected -> stop before any change" 2 "hash mismatch" 'clean'

setup; foreign_commit "someone else"
run Stage; check "S5a remote HEAD changed before start" 2 "Remote HEAD changed" 'clean'
setup; run Stage >/dev/null; foreign_commit "race"
run Publish -ConfirmPublish PUBLISH
check "S5b remote changed between Stage and Publish" 2 "Remote HEAD changed" '[ "$(git -C $T/repo rev-parse HEAD)" = "$BASE" ]'

setup
printf '#!/bin/sh\necho "rejected by test hook" >&2\nexit 1\n' > "$T/origin.git/hooks/pre-receive"; chmod +x "$T/origin.git/hooks/pre-receive"
run Publish -ConfirmPublish PUBLISH
check "S7 push rejected -> exit 4, local commit kept, remote unchanged" 4 "Push failed" '[ "$(remote_head)" = "$BASE" ] && [ "$(git -C $T/repo rev-parse HEAD^)" = "$BASE" ]'

setup; echo x > "$T/repo/notes.txt"
run Stage; check "X1 unexpected untracked file -> stop" 2 "unexpected repository change" '[ ! -e $T/repo/docs/roles ]'
setup; git -C "$T/repo" checkout -q -b other
run Plan; check "X2 wrong branch -> stop" 2 "Wrong branch" 'true'
setup
OUT=$(cd "$T/repo" && echo no | "$PWSH" -NoProfile -File "$SCRIPT" -Mode Publish -RepoPath "$T/repo" -PackageDir "$PKG" -BackupRoot "$T/backup" -ExpectedBase "$BASE" 2>&1); CODE=$?
check "X3 confirmation not PUBLISH -> cancel, staged only" 6 "CANCELLED" '[ "$(git -C $T/repo rev-parse HEAD)" = "$BASE" ] && [ "$(remote_head)" = "$BASE" ]'
setup; run Stage >/dev/null; echo "edit" >> "$T/repo/docs/roles/MAYA-ARCHITECT.md"
run Publish -ConfirmPublish PUBLISH
check "X4 file edited after Stage -> stop, nothing committed" 2 "unexpected repository change" '[ "$(git -C $T/repo rev-parse HEAD)" = "$BASE" ]'

# ---- FIX A: pre-commit integrity (tampering during the confirmation pause) ---------------
setup
run_paused 'echo "replaced content" > "$T/repo/docs/roles/MAYA-ARCHITECT-LESSONS.md" && git -C "$T/repo" add -- docs/roles/MAYA-ARCHITECT-LESSONS.md'
check "A1 staged doc replaced AND re-staged before commit -> STOP, no commit" 2 "\[pre-commit\] index blob for docs/roles/MAYA-ARCHITECT-LESSONS.md" '[ "$(git -C $T/repo rev-parse HEAD)" = "$BASE" ] && [ "$(remote_head)" = "$BASE" ] && grep -qx "replaced content" $T/repo/docs/roles/MAYA-ARCHITECT-LESSONS.md'
setup
run_paused 'echo "worktree only" >> "$T/repo/docs/roles/MAYA-ARCHITECT.md"'
check "A2 working-tree doc edited (not re-staged) before commit -> STOP" 2 "\[pre-commit\] unexpected repository change" '[ "$(git -C $T/repo rev-parse HEAD)" = "$BASE" ] && [ "$(remote_head)" = "$BASE" ]'
setup
run_paused 'printf "x" | git -C "$T/repo" hash-object -w --stdin > "$T/blob" && git -C "$T/repo" update-index --cacheinfo "100644,$(cat "$T/blob"),docs/roles/MAYA-ARCHITECT.md"'
check "A3 index blob swapped while working tree still matches -> STOP" 2 "\[pre-commit\]" '[ "$(git -C $T/repo rev-parse HEAD)" = "$BASE" ] && [ "$(remote_head)" = "$BASE" ]'
setup
rm -rf "$WORK/pkgmut"; mkdir -p "$WORK/pkgmut"; cp -r "$PKG/docs" "$PKG/MANIFEST.sha256" "$SCRIPT" "$WORK/pkgmut/"
PKG_DIR=$WORK/pkgmut
run_paused 'echo tampered >> "$WORK/pkgmut/docs/roles/MAYA-ARCHITECT-LAUNCH.md"'
PKG_DIR=$PKG
check "A4 package file modified during pause -> STOP on manifest" 2 "\[pre-commit\] package file hash mismatch" '[ "$(git -C $T/repo rev-parse HEAD)" = "$BASE" ] && [ "$(remote_head)" = "$BASE" ]'

# ---- FIX B: already published, dirty checkout --------------------------------------------
setup; run Publish -ConfirmPublish PUBLISH >/dev/null; PUB=$(git -C "$T/repo" rev-parse HEAD)
echo "scratch" > "$T/repo/notes-local.txt"
run Plan
check "B2 already published + untracked file -> LOCAL CHANGES (exit 7), file kept" 7 "ALREADY PUBLISHED / LOCAL CHANGES" '[ "$(cat $T/repo/notes-local.txt)" = scratch ] && [ "$(git -C $T/repo rev-parse HEAD)" = "$PUB" ] && ! printf "%s" "$OUT" | grep -q "/ CLEAN"'
rm -f "$T/repo/notes-local.txt"; echo "local edit" >> "$T/repo/docs/roles/MAYA-ARCHITECT.md"
run Publish -ConfirmPublish PUBLISH
check "B3 already published + modified tracked doc -> LOCAL CHANGES (exit 7), edit kept, nothing pushed" 7 " M docs/roles/MAYA-ARCHITECT.md" 'tail -1 $T/repo/docs/roles/MAYA-ARCHITECT.md | grep -qx "local edit" && [ "$(remote_head)" = "$PUB" ] && [ "$(git -C $T/repo rev-parse HEAD)" = "$PUB" ]'
git -C "$T/repo" add -- docs/roles/MAYA-ARCHITECT.md
run Stage
check "B4 already published + staged change -> LOCAL CHANGES (exit 7), index kept" 7 "M  docs/roles/MAYA-ARCHITECT.md" '[ -n "$(git -C $T/repo diff --cached --name-only)" ] && [ "$(remote_head)" = "$PUB" ]'

# ---- v0.2.3: non-interactive confirmation -----------------------------------------------
staged5() { [ "$(git -C "$T/repo" diff --cached --name-only | wc -l)" = 5 ]; }
unchanged() { [ "$(git -C "$T/repo" rev-parse HEAD)" = "$BASE" ] && [ "$(remote_head)" = "$BASE" ]; }
setup; run Stage >/dev/null
run Publish
check "N1 -NonInteractive, no -ConfirmPublish -> CANCELLED (6), HEAD/remote unchanged, staged kept" 6 "CANCELLED: no interactive input" 'unchanged && staged5'
setup
run Publish -ConfirmPublish nope
check "N2 wrong -ConfirmPublish -> CANCELLED (6) without prompting, HEAD/remote unchanged, staged kept" 6 "CANCELLED: -ConfirmPublish is not PUBLISH" 'unchanged && staged5 && ! printf "%s" "$OUT" | grep -q "Type PUBLISH"'
setup
OUT=$(cd "$T/repo" && "$PWSH" -NoProfile -File "$SCRIPT" -Mode Publish -RepoPath "$T/repo" -PackageDir "$PKG" -BackupRoot "$T/backup" -ExpectedBase "$BASE" 2>&1 </dev/null); CODE=$?
check "N3 interactive host, stdin at EOF -> CANCELLED (6), staged kept" 6 "CANCELLED: confirmation was not PUBLISH" 'unchanged && staged5'
setup
run Publish -ConfirmPublish PUBLISH
check "N4 explicit -ConfirmPublish PUBLISH -> normal publish to local bare remote" 0 "PUBLISHED and verified" '[ "$(remote_head)" = "$(git -C $T/repo rev-parse HEAD)" ] && [ "$(git -C $T/repo rev-parse HEAD^)" = "$BASE" ]'

# ---- v0.2.3: core.autocrlf=true byte integrity --------------------------------------------
manifest_vs_ref() {  # every package doc at <ref> in origin has exactly the manifest SHA-256 bytes
  local ok=0; while read -r h f; do
    [ "$(git --git-dir="$T/origin.git" cat-file blob "$1:$f" | sha256sum | cut -d' ' -f1)" = "$h" ] || ok=1
  done < "$PKG/MANIFEST.sha256"; return $ok; }
setup; git -C "$T/repo" config core.autocrlf true
run Publish -ConfirmPublish PUBLISH
check "C1 target repo core.autocrlf=true -> published blobs byte-identical to MANIFEST" 0 "PUBLISHED and verified" 'manifest_vs_ref "$BR"'
SRC=$(git -C "$PKG" rev-parse --show-toplevel 2>/dev/null || true)
REL=${PKG#"$SRC"/}
if [ -n "$SRC" ] && git -C "$SRC" cat-file -e "HEAD:$REL/.gitattributes" 2>/dev/null; then
  rm -rf "$WORK/crlf"; git -c core.autocrlf=true clone -q --no-hardlinks "$SRC" "$WORK/crlf" 2>/dev/null
  git -C "$WORK/crlf" config core.autocrlf true
  OUT=$(cd "$WORK/crlf/$REL" && sha256sum -c MANIFEST.sha256 2>&1); CODE=$?
  check "C2 package checkout with core.autocrlf=true (committed .gitattributes) -> manifest OK" 0 "MAYA-ARCHITECT.md: OK" 'true'
  printf '* text\n' > "$WORK/crlf/.git/info/attributes"; rm -f "$WORK/crlf/.git/index"
  git -C "$WORK/crlf" checkout -q -f HEAD -- . 2>/dev/null
  OUT=$(cd "$WORK/crlf/$REL" && sha256sum -c MANIFEST.sha256 2>&1); CODE=$?
  check "C3 negative control: same checkout with text conversion forced -> manifest FAILS" 1 "FAILED" 'true'
else
  RESULTS+=("SKIP | C2/C3 package-checkout autocrlf tests | harness not run from a git checkout with committed .gitattributes")
fi

echo; echo "SUMMARY ($(( ${#RESULTS[@]} - FAILS ))/${#RESULTS[@]} PASS)"; printf '%s\n' "${RESULTS[@]}"
exit $FAILS
