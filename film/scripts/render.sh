#!/bin/sh
# Renders films into out/: <film>.mp4 for posts (1920x1080, with an empty audio track, which some
# sites want) and <film>-web.mp4 for the site (1280x720, no audio track). <film>-raw.mp4 is the
# rendering both are encoded from.
# Usage: npm run render -- [overview-de] [overview-en] [ask]     (no name: all three)
set -eu
mkdir -p out
for film in ${*:-overview-de overview-en ask}; do
  npx remotion render src/index.ts "$film" "out/$film-raw.mp4" --scale=1.5 --crf=14 --log=error
  ffmpeg -y -loglevel error -i "out/$film-raw.mp4" -f lavfi -i anullsrc=r=48000:cl=stereo -shortest \
    -map 0:v -map 1:a -c:v libx264 -preset slow -crf 20 -c:a aac -b:a 64k -movflags +faststart "out/$film.mp4"
  ffmpeg -y -loglevel error -i "out/$film-raw.mp4" -an -vf scale=1280:720:flags=lanczos \
    -c:v libx264 -preset slow -crf 25 -movflags +faststart "out/$film-web.mp4"
done
