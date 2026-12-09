#!/bin/bash
# Shows the bar on every monitor except the main one, puts each workspace
# item on the bar of its monitor, hides empty workspaces and highlights the
# visible ones. Shows the focused app on the bar of the focused monitor.
# Runs on AeroSpace workspace changes, app switches (windows may have been
# opened or closed) and display changes.
#
# AeroSpace's monitor-appkit-nsscreen-screens-id is the display id that
# sketchybar uses

# See sketchybarrc
export PATH="/opt/homebrew/bin:$PATH"

# Leave the bar as it is if AeroSpace can't be reached, instead of hiding it
monitors=$(aerospace list-monitors --format '%{monitor-appkit-nsscreen-screens-id} %{monitor-is-main}') || exit 1

displays=$(echo "$monitors" | awk '$2 == "false" { print $1 }' | paste -sd , -)

if [ -z "$displays" ]; then
    sketchybar --bar hidden=on
    exit 0
fi

nonempty=" $(aerospace list-workspaces --monitor all --empty no | tr '\n' ' ') "

args=(--bar hidden=off display="$displays")

while IFS='|' read -r workspace display visible focused; do
    case "$nonempty" in
        *" $workspace "*) drawing=on ;;
        *) drawing=$([ "$visible" = true ] && echo on || echo off) ;;
    esac

    if [ "$focused" = true ]; then
        background=0x88ffffff
    else
        background=0x33ffffff
    fi

    args+=(
        --set "space.$workspace"
        display="$display"
        drawing="$drawing"
        background.drawing="$([ "$visible" = true ] && echo on || echo off)"
        background.color="$background"
    )
done < <(aerospace list-workspaces --all --format '%{workspace}|%{monitor-appkit-nsscreen-screens-id}|%{workspace-is-visible}|%{workspace-is-focused}')

# Fails when the focused workspace is empty, which hides the label
focused_display=$(aerospace list-monitors --focused --format '%{monitor-appkit-nsscreen-screens-id}')
if front_app=$(aerospace list-windows --focused --format '%{app-name}' 2>/dev/null); then
    args+=(--set front_app display="$focused_display" drawing=on label="$front_app")
else
    args+=(--set front_app drawing=off)
fi

sketchybar "${args[@]}"
