#!/bin/sh
# Preserve upstream configuration; add only missing entries at the default anchor.
set -eu
file="$1"
add_source() {
    id="$1"
    name="$2"
    domain="$3"
    if grep -Eq "^[[:space:]]*-[[:space:]]*id:[[:space:]]*[\"']?$id[\"']?[[:space:]]*($|#)" "$file"; then
        return
    fi
    tmp="$file.socialradar.tmp"
    if awk -v id="$id" -v name="$name" -v domain="$domain" '
        !added && /^[ ]{4}- id: "bilibili-hot-search"/ {
            print "    - id: \"" id "\""
            print "      name: \"" name "\""
            print "      expected_domain: \"" domain "\""
            added=1
        }
        {print}
        END {if (!added) exit 1}
    ' "$file" > "$tmp"; then
        mv "$tmp" "$file"
    else
        rm -f "$tmp"
        echo "Custom TrendRadar config: add $id manually under platforms.sources" >&2
    fi
}
add_source bilibili-hot-video "B站热门视频" bilibili.com
add_source bilibili-ranking "B站排行榜" bilibili.com
add_source steam "Steam在线人数榜" steampowered.com
