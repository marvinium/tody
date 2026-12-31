#!/bin/sh
# Point extension.toml's grammar rev at the last commit that touched the grammar.
# Zed checks the grammar out at that rev, so commit grammar changes first.
#
#   sh editors/zed/sync-grammar-rev.sh           the grammar comes from GitHub; push the commit too
#   sh editors/zed/sync-grammar-rev.sh --local   the grammar comes from this checkout (file:// URL),
#                                                to try a commit that has not been pushed
#
# Do not commit the file:// form: it works on one machine only. Running the
# script again without --local restores the GitHub URL.
set -e
cd "$(dirname "$0")"
repository=https://github.com/marvinium/tody
case "${1:-}" in
    "") ;;
    --local) repository="file://$(cd ../.. && pwd)" ;;
    *) echo "usage: sh editors/zed/sync-grammar-rev.sh [--local]" >&2; exit 2 ;;
esac
rev=$(git log -1 --format=%H -- ../tree-sitter-tody)
[ -n "$rev" ] || { echo "error: editors/tree-sitter-tody has no commit yet" >&2; exit 1; }
sed -i.bak \
    -e "/^\[grammars\.tody\]/,\$s|^repository = \".*\"|repository = \"$repository\"|" \
    -e "s/^rev = \".*\"/rev = \"$rev\"/" extension.toml
rm -f extension.toml.bak
echo "grammar: $repository at $rev"
