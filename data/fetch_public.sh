#!/bin/sh
# 라이선스가 허용하는 공개 코드(CC0 / MIT)를 내려받는다. 사용: sh data/fetch_public.sh ../raw
set -e
DEST=${1:-../raw}
mkdir -p "$DEST" && cd "$DEST"
for r in mdn/dom-examples mdn/webgl-examples mdn/learning-area mdn/css-examples mdn/js-examples trekhleb/javascript-algorithms; do
  n=$(basename "$r")
  [ -d "$n" ] || git clone --depth 1 -q "https://github.com/$r.git" "$n"
done
