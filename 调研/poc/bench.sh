#!/system/bin/sh
# 性能计时（1080p/4K 解码、HW/SW 编码）。用法: sh bench.sh <video>
CACHE=/data/user/0/com.deepseek.harness/cache/video-toolchain
FF="$CACHE/bin/ffmpeg"
OUT="$CACHE/out"
mkdir -p "$OUT"
IN="${1:?用法: bench.sh <video>}"
LOG="$OUT/bench.log"
: > "$LOG"
run() { echo "### $1" | tee -a "$LOG"; shift; { time "$@" ; } 2>&1 | grep -E 'real|user|sys' | tee -a "$LOG"; }
# 1080p HEVC 10s 软解
run "1080p HEVC decode 10s -> null" "$FF" -hide_banner -v error -ss 5 -t 10 -i "$IN" -f null -
# 1080p HW H.264 编码
run "1080p h264_mediacodec HW encode 10s" "$FF" -hide_banner -v error -ss 5 -t 10 -i "$IN" -c:v h264_mediacodec -b:v 6M -an -y "$OUT/bench_hw.mp4"
# 1080p 软编（native mpeg4, 8 线程）
run "1080p mpeg4 SW encode 10s -threads 8" "$FF" -hide_banner -v error -ss 5 -t 10 -i "$IN" -c:v mpeg4 -q:v 5 -threads 8 -an -y "$OUT/bench_sw.mp4"
# 4K：先用 HW 放大生成 5s 4K 素材，再测解码/抽帧
"$FF" -hide_banner -v error -ss 5 -t 5 -i "$IN" -vf scale=2160:3840 -c:v h264_mediacodec -b:v 20M -an -y "$OUT/bench_4k_5s.mp4"
run "4K decode 5s -> null" "$FF" -hide_banner -v error -i "$OUT/bench_4k_5s.mp4" -f null -
run "4K extract 1 frame" "$FF" -hide_banner -v error -ss 2 -i "$OUT/bench_4k_5s.mp4" -frames:v 1 -y "$OUT/bench_4k_frame.png"
echo "日志: $LOG" | tee -a "$LOG"
