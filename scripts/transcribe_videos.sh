#!/bin/sh
# Transcribe the author's tutorial videos (speech to text) with whisper.cpp, for reading what they explain.
#
# Usage:  scripts/transcribe_videos.sh VIDEO_DIR [VIDEO_NAME...]
#
# VIDEO_DIR: the folder with the .mp4 files (see .claude/CLAUDE.md, "Sources outside the repository").
# VIDEO_NAME: e.g. tutorial_02b (without .mp4); default: every .mp4 in VIDEO_DIR whose transcript is missing.
# Needs ffmpeg and whisper.cpp built in build/local/whisper.cpp with the "small" model (how: .claude/CLAUDE.md).
# Writes build/local/video-transcripts/NAME.txt and NAME.srt (gitignored); the 16 kHz audio goes to a temporary
# folder that is removed at the end.
set -eu
case "${1:-}" in
	''|-*) sed -n '2,10p' "$0"; exit 2 ;;
esac
for a in "$@"; do
	case "$a" in -*) sed -n '2,10p' "$0"; exit 2 ;; esac
done
VIDEOS=$1; shift
[ -d "$VIDEOS" ] || { echo "transcribe_videos.sh: $VIDEOS: not a folder" >&2; exit 2; }
ROOT=$(cd "$(dirname "$0")/.." && pwd)
W=$ROOT/build/local/whisper.cpp
CLI=$W/build/bin/whisper-cli
MODEL=$W/models/ggml-small.bin
[ -x "$CLI" ] && [ -f "$MODEL" ] || { echo "transcribe_videos.sh: whisper.cpp not built (see .claude/CLAUDE.md)" >&2; exit 2; }
OUT=$ROOT/build/local/video-transcripts
mkdir -p "$OUT"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
if [ $# -eq 0 ]; then
	set --
	for f in "$VIDEOS"/*.mp4; do
		n=$(basename "$f" .mp4)
		[ -f "$OUT/$n.txt" ] || set -- "$@" "$n"
	done
fi
for n in "$@"; do
	[ -f "$VIDEOS/$n.mp4" ] || { echo "$n: no $n.mp4 in $VIDEOS" >&2; continue; }
	ffmpeg -v error -y -i "$VIDEOS/$n.mp4" -ar 16000 -ac 1 -c:a pcm_s16le "$TMP/$n.wav"
	"$CLI" -m "$MODEL" -l auto -t 8 -otxt -osrt -of "$OUT/$n" -f "$TMP/$n.wav" > "$OUT/$n.log" 2>&1
	echo "$n: $OUT/$n.txt"
done
