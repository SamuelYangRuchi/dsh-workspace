#!/system/bin/sh
# 抽帧 PNG + 16k mono wav。用法: sh extract.sh <video> [times如 "2,6,11,18"] [outdir]
CACHE=/data/user/0/com.deepseek.harness/cache/video-toolchain
FF="$CACHE/bin/ffmpeg"
[ -x "$FF" ] || { echo "缺失 $FF（见 调研/媒体工具链.md §1）"; exit 1; }
IN="${1:?用法: extract.sh <video> [times] [outdir]}"
TIMES="${2:-2,6,11,18}"
OUT="${3:-$CACHE/out}"
mkdir -p "$OUT/frames"
for t in $(echo "$TIMES" | tr ',' ' '); do
  "$FF" -hide_banner -v error -ss "$t" -i "$IN" -frames:v 1 \
    -vf "scale=-2:1280,format=rgb24" -y "$OUT/frames/frame_${t}s.png" || echo "frame t=$t FAILED"
done
"$FF" -hide_banner -v error -i "$IN" -vn -ac 1 -ar 16000 -c:a pcm_s16le -y "$OUT/sample16k.wav"
echo "-- 产物 --"
ls -l "$OUT"/frames/frame_*.png "$OUT/sample16k.wav" 2>/dev/null
"$CACHE/bin/ffprobe" -v error -show_entries stream=codec_name,sample_rate,channels,duration -of default=nw=1 "$OUT/sample16k.wav"
