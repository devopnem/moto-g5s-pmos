#!/usr/bin/env bash
# Pre-flight patch check: try every patch in <patch_dir> (sorted) against an
# extracted latest-mainline kernel tree in <kernel_src>.
#
# Prints one line per patch to stdout (also written to <report_file>):
#   APPLIES          <name>   git apply --check succeeds
#   ALREADY-UPSTREAM <name>   reverse-apply succeeds -> already in the tree,
#                             prune it from patches/latest-kernel/
#   FAIL             <name>   neither -> conflict or missing prerequisite
#                             (e.g. the montana base DTS only exists in the
#                             msm89x7-mainline fork, not in mainline yet)
#
# Exit code: 0 if no FAIL, 1 if any FAIL. ALREADY-UPSTREAM is not a failure:
# that is exactly the "patch landed upstream, delete it" signal.
set -u

KERNEL_SRC=$(realpath "${1:?usage: check-patches.sh <kernel_src> <patch_dir> <report_file>}")
PATCH_DIR=$(realpath "${2:?usage: check-patches.sh <kernel_src> <patch_dir> <report_file>}")
REPORT_FILE=$(realpath -m "${3:?usage: check-patches.sh <kernel_src> <patch_dir> <report_file>}")

cd "$KERNEL_SRC" || exit 2
: > "$REPORT_FILE"
fail=0
applicable_list="${REPORT_FILE}.applicable"
: > "$applicable_list"

for patch in "$PATCH_DIR"/*.patch; do
    [ -e "$patch" ] || continue
    name="$(basename "$patch")"
    if git apply --check "$patch" 2>/dev/null; then
        echo "APPLIES           $name" | tee -a "$REPORT_FILE"
        echo "$name" >> "$applicable_list"
    elif git apply --check --reverse "$patch" 2>/dev/null; then
        echo "ALREADY-UPSTREAM  $name" | tee -a "$REPORT_FILE"
    else
        echo "FAIL              $name" | tee -a "$REPORT_FILE"
        git apply --check "$patch" 2>&1 | head -n 5 | sed 's/^/    /' | tee -a "$REPORT_FILE" || true
        fail=1
    fi
done

echo "---" | tee -a "$REPORT_FILE"
echo "Applicable patches written to $applicable_list (report mode uses only these)" | tee -a "$REPORT_FILE"
exit "$fail"
