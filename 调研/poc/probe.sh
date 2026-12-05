#!/system/bin/sh
# 清环境 ffprobe：关键字段 + 旋转角。用法: sh probe.sh <video>
# 依赖: /data/user/0/com.deepseek.harness/cache/video-toolchain/bin/ffprobe (clean-env wrapper)
CACHE=/data/user/0/com.deepseek.harness/cache/video-toolchain
FFPROBE="$CACHE/bin/ffprobe"
[ -x "$FFPROBE" ] || { echo "缺失 $FFPROBE（见 调研/媒体工具链.md §1）"; exit 1; }
IN="${1:?用法: probe.sh <video>}"
echo "== $IN =="
"$FFPROBE" -hide_banner -v error \
  -show_entries stream=codec_type,codec_name,profile,width,height,pix_fmt,r_frame_rate,avg_frame_rate,bit_rate,duration,channels,sample_rate \
  -of default=nw=1 "$IN"
echo "-- rotation/displaymatrix --"
"$FFPROBE" -v error -select_streams v -show_entries stream_side_data=rotation -of default=nw=1 "$IN"
echo "-- format --"
"$FFPROBE" -v error -show_entries format=format_name,duration,size,bit_rate -of default=nw=1 "$IN"
