#!/usr/bin/env bash
# FORGE-CANARY-BEGIN
# FORGE-CANARY-SLOT-1: 0000000000000000000000000000000000000000000000000000000000000000
# FORGE-CANARY-SLOT-2: 0000000000000000000000000000000000000000000000000000000000000000
# FORGE-CANARY-SLOT-3: 0000000000000000000000000000000000000000000000000000000000000000
# FORGE-CANARY-END
#
# Reference oracle. Rebuilds the reference tree in /app from the starting
# repository in three steps, without committing and without touching the index:
#   1. reference.ops    positional operations on the starting files. F opens a
#                       file that the following entries assemble: S copies a
#                       line range, T copies a byte span of lines joined by one
#                       space (with an indent), R re-spaces the words of one
#                       line. B copies a whole file, D deletes one;
#   2. reference.patch  a zero-context git patch that adds every line that is
#                       new in the reference (git apply --unidiff-zero);
#   3. a tree check     the result must hash to the reference tree.
# Both carriers open with a five-line comment block. The digests below cover
# each carrier from line 6 on, so the block is excluded by position and its
# content never enters a digest.
set -euo pipefail

app=/app
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
patch="$here/reference.patch"
ops="$here/reference.ops"
head_lines=5
patch_sha=3b9abebe41bd715a6e7dda43ba0da49d5b0feacdc0ec7c35b18061852a35af67
ops_sha=49021db24d23090cb0cfeb40e792c174c0e41594b74ed2f33a49457c263b72ef
base_tree=a4797f4ce38b8a1a1070d683cd6a6091696d8219
target_tree=9778e8fd5c1e01167be6d59f4b68d8c7e0709637

die() { printf 'solve.sh: FAILED: %s\n' "$*" >&2; exit 1; }
body_sha() { tail -n +"$((head_lines + 1))" -- "$1" | sha256sum | cut -d' ' -f1; }
g() { git -c safe.directory="$app" -c core.quotepath=off -C "$app" "$@"; }

command -v git >/dev/null || die "git is not installed"
[ -f "$patch" ] || die "missing $patch"
[ -f "$ops" ] || die "missing $ops"
[ "$(body_sha "$patch")" = "$patch_sha" ] || die "reference.patch digest mismatch (lines after the leading block)"
[ "$(body_sha "$ops")" = "$ops_sha" ] || die "reference.ops digest mismatch (lines after the leading block)"
[ -d "$app/.git" ] || die "$app is not the starting git repository"
[ "$(g rev-parse 'HEAD^{tree}')" = "$base_tree" ] || die "$app HEAD is not the starting tree $base_tree"
[ -z "$(g --no-optional-locks status --porcelain --untracked-files=all)" ] \
    || die "$app has changes against HEAD; this oracle only starts from the clean starting tree"

stage="$(mktemp -d)"
trap 'rm -rf -- "$stage"' EXIT
mkdir -p "$stage/files"
: > "$stage/modes"
: > "$stage/deletes"

# 1a. Stage every assembled or copied file while the starting tree is intact.
cur=
n=0
spaces='function sp(k,  s) { s = ""; while (k-- > 0) s = s " "; return s }'
while IFS=' ' read -r op f1 f2 f3 f4 f5 f6 extra; do
    n=$((n + 1))
    [ -z "${extra:-}" ] || die "reference.ops entry $n has too many fields"
    case "$op" in
        B)  mkdir -p -- "$stage/files/$(dirname -- "$f2")"
            cp -- "$app/$f3" "$stage/files/$f2" || die "reference.ops entry $n: cannot copy $f3"
            printf '%s %s\n' "$f1" "$f2" >> "$stage/modes"
            cur= ;;
        F)  cur="$stage/files/$f2"
            mkdir -p -- "$(dirname -- "$cur")"
            : > "$cur"
            printf '%s %s\n' "$f1" "$f2" >> "$stage/modes" ;;
        S)  [ -n "$cur" ] || die "reference.ops entry $n: line range outside an F entry"
            [ -f "$app/$f1" ] || die "reference.ops entry $n: missing source $f1"
            got=$(sed -n "${f2},${f3}p" -- "$app/$f1" | tee -a -- "$cur" | wc -l)
            [ "$got" -eq $((f3 - f2 + 1)) ] || die "reference.ops entry $n: $f1 has no lines $f2-$f3" ;;
        T)  [ -n "$cur" ] || die "reference.ops entry $n: byte span outside an F entry"
            sed -n "${f2},${f3}p" -- "$app/$f1" | LC_ALL=C awk -v s="$f4" -v len="$f5" -v pad="$f6" "$spaces"'
                { j = (NR > 1) ? j " " $0 : $0 }
                END { if (length(j) < s + len) exit 3; printf "%s%s\n", sp(pad), substr(j, s + 1, len) }' \
                >> "$cur" || die "reference.ops entry $n: $f1 has no span $f2-$f3 +$f4,$f5" ;;
        R)  [ -n "$cur" ] || die "reference.ops entry $n: re-spaced line outside an F entry"
            sed -n "${f2}p" -- "$app/$f1" | LC_ALL=C awk -v runs="$f3" "$spaces"'
                { m = split($0, a, / +/); k = 0
                  for (i = 1; i <= m; i++) if (a[i] != "") w[++k] = a[i]
                  n = split(runs, r, ","); if (n != k + 1) exit 3
                  out = ""; for (i = 1; i <= k; i++) out = out sp(r[i]) w[i]
                  printf "%s%s\n", out, sp(r[n]); done = 1 }
                END { if (!done) exit 3 }' \
                >> "$cur" || die "reference.ops entry $n: $f1 line $f2 does not have the recorded words" ;;
        D)  printf '%s\n' "$f1" >> "$stage/deletes"
            cur= ;;
        *)  die "reference.ops entry $n: unknown operation '$op'" ;;
    esac
done < <(tail -n +"$((head_lines + 1))" -- "$ops")

# 1b. Delete starting files that the reference removes or recreates, then each
#     directory this leaves empty, walking up until one still has entries.
while IFS= read -r p; do
    rm -f -- "$app/$p"
    d="$(dirname -- "$p")"
    while [ "$d" != . ] && [ -d "$app/$d" ] && [ -z "$(ls -A -- "$app/$d")" ]; do
        rmdir -- "$app/$d" || die "cannot remove the emptied directory $d"
        d="$(dirname -- "$d")"
    done
done < "$stage/deletes"

# 1c. Put the staged files in place with their modes.
cp -R -- "$stage/files/." "$app/"
while IFS=' ' read -r mode p; do
    chmod "$mode" -- "$app/$p"
done < "$stage/modes"

# 2. Add the new lines and files.
g apply --unidiff-zero --whitespace=nowarn -- "$patch" || die "git apply of reference.patch failed"

# 3. Hash the working tree into a private index and object store; HEAD, the
#    real index and the repository's object store stay as they were.
mkdir -p "$stage/objects"
got_tree=$(GIT_INDEX_FILE="$stage/index" GIT_OBJECT_DIRECTORY="$stage/objects" \
    GIT_ALTERNATE_OBJECT_DIRECTORIES="$app/.git/objects" \
    sh -c 'git -c safe.directory="$1" -C "$1" add -A && git -c safe.directory="$1" -C "$1" write-tree' _ "$app") \
    || die "cannot hash the rebuilt tree"
[ "$got_tree" = "$target_tree" ] || die "rebuilt tree $got_tree is not the reference tree $target_tree"

if [ "$(id -u)" = 0 ]; then
    chown -R "$(stat -c %u:%g "$app")" -- "$app"
fi
echo "solve.sh: reference tree $target_tree in place in $app"
