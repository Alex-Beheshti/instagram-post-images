#!/usr/bin/env bash
# Usage: make_reel.sh SPEC.json CAPTION.txt NAME [--publish]
# Renders an animated GamsGo ad from SPEC, adds original music, uploads it to this repo,
# prepares an Instagram Reel and (with --publish) publishes it. Prints the permalink.
set -euo pipefail
SPEC=$(realpath "$1"); CAP=$(realpath "$2"); NAME="$3"; PUB="${4:-}"
TOOLS=$(cd "$(dirname "$0")" && pwd); REPO=$(dirname "$TOOLS")
WORK=$(mktemp -d)
IG=17841404219283621
: "${INSTAGRAM_ACCESS_TOKEN:?missing}"
SEED=$(python3 -c "import json;print(json.load(open('$SPEC')).get('seed',7))")
MODE=$(python3 -c "import json;print(json.load(open('$SPEC')).get('mode','short'))")
DUR=15; [ "$MODE" = "long" ] && DUR=25
cd "$TOOLS"
AD_SPEC="$SPEC" python3 ad.py spec "$WORK/silent.mp4" >/dev/null
python3 music.py "$WORK/music.wav" "$DUR" "$SEED"
mkdir -p "$REPO/videos"
OUT="$REPO/videos/$NAME.mp4"
ffmpeg -v error -y -i "$WORK/silent.mp4" -i "$WORK/music.wav" -map 0:v -map 1:a -c:v copy \
  -af "loudnorm=I=-14:TP=-1.5:LRA=7" -c:a aac -b:a 192k -ar 44100 -shortest -movflags +faststart "$OUT"
cd "$REPO"
git pull -q --rebase --depth 1 origin main || true
git add "videos/$NAME.mp4"
git -c user.name="Al" -c user.email="127322714+Alex-Beheshti@users.noreply.github.com" commit -qm "Add Reel $NAME"
git -c push.negotiate=true push -q origin main
URL="https://raw.githubusercontent.com/Alex-Beheshti/instagram-post-images/main/videos/$NAME.mp4"
for i in $(seq 1 12); do
  [ "$(curl -s -o /dev/null -w '%{http_code}' "$URL")" = "200" ] && break; sleep 5; done
G=https://graph.facebook.com/v23.0
CID=$(curl -sS -m 60 -X POST "$G/$IG/media" --data-urlencode "media_type=REELS" --data-urlencode "video_url=$URL" \
  --data-urlencode "caption@$CAP" --data-urlencode "share_to_feed=true" --data-urlencode "access_token=$INSTAGRAM_ACCESS_TOKEN" \
  | python3 -c "import sys,json;d=json.load(sys.stdin);print(d.get('id') or ('ERR '+json.dumps(d.get('error',d))))")
case "$CID" in ERR*) echo "Container failed: $CID"; exit 1;; esac
ST=""
for i in $(seq 1 40); do
  sleep 6
  ST=$(curl -sS -m 20 -G "$G/$CID" --data-urlencode "fields=status_code" --data-urlencode "access_token=$INSTAGRAM_ACCESS_TOKEN" \
    | python3 -c "import sys,json;print(json.load(sys.stdin).get('status_code',''))")
  [ "$ST" = "FINISHED" ] || [ "$ST" = "ERROR" ] && break
done
echo "Container $CID status: $ST"
[ "$ST" = "FINISHED" ] || exit 1
[ "$PUB" = "--publish" ] || { echo "Dry run: not published. Video: $OUT"; exit 0; }
MID=$(curl -sS -m 60 -X POST "$G/$IG/media_publish" --data-urlencode "creation_id=$CID" --data-urlencode "access_token=$INSTAGRAM_ACCESS_TOKEN" \
  | python3 -c "import sys,json;d=json.load(sys.stdin);print(d.get('id') or ('ERR '+json.dumps(d.get('error',d))))")
case "$MID" in ERR*) echo "Publish failed: $MID"; exit 1;; esac
curl -sS -m 20 -G "$G/$MID" --data-urlencode "fields=permalink" --data-urlencode "access_token=$INSTAGRAM_ACCESS_TOKEN" \
  | python3 -c "import sys,json;print('PUBLISHED', json.load(sys.stdin).get('permalink'))"
