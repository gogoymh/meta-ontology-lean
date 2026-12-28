#!/bin/sh
# Also embedded in watch-4, after its three path assignments.
if [ ! -f "$TRILOGY_RESULTS" ] || ! header=$(head -n 1 "$TRILOGY_RESULTS" 2>/dev/null); then
    echo "results.txt missing or unreadable"
    exit 1
fi
case "$header" in
    "commits: "*) ;;
    *) echo "results.txt invalid commits header"; exit 1 ;;
esac

compare_repo() {
    name=$1
    repo=$2
    previous=$(printf '%s\n' "$header" | awk -v name="$name" '
        { for (i = 2; i <= NF; i++) if ($i == name) { count++; value = $(i+1) } }
        END { print (count > 1 ? "duplicate" : value) }
    ')
    if [ -z "$previous" ]; then
        echo "$name missing recorded commit"
    elif ! printf '%s\n' "$previous" | grep -Eq '^[0-9a-f]{8,64}$'; then
        echo "$name invalid recorded commit"
    elif [ -z "$repo" ] || ! current=$(git -C "$repo" rev-parse --short=8 HEAD 2>/dev/null); then
        echo "$name cannot read HEAD"
    elif [ "$previous" != "$current" ]; then
        echo "$name $previous -> $current"
    fi
}

oa=$(compare_repo ontology-anything "$OA_REPO")
aom=$(compare_repo auto-ontology-mcp "$AOM_REPO")
[ -n "$oa$aom" ] || exit 0
printf '%s\n' "$oa${oa:+${aom:+, }}$aom"
exit 1
