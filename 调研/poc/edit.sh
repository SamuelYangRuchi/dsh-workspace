#!/system/bin/sh
# 剪辑能力全流程演示：裁剪 / concat / BGM amix / xfade / 软字幕。用法: sh edit.sh <video>
CACHE=/data/user/0/com.deepseek.harness/cache/video-toolchain
FF="$CACHE/bin/ffmpeg"
OUT="$CACHE/out"
mkdir -p "$OUT"
IN="${1:?用法: edit.sh <video>}"
set -x
# 1) 裁剪（流拷贝，秒级完成）
"$FF" -hide_banner -v error -ss 5 -t 10 -i "$IN" -c copy -avoid_negative_ts make_zero -y "$OUT/demo_trim.mp4"
# 2) concat（list 内路径相对 list 文件所在目录）
"$FF" -hide_banner -v error -ss 2 -t 3 -i "$IN" -c copy -y "$OUT/c1.mp4"
"$FF" -hide_banner -v error -ss 10 -t 3 -i "$IN" -c copy -y "$OUT/c2.mp4"
printf "file 'c1.mp4'\nfile 'c2.mp4'\n" > "$OUT/list.txt"
"$FF" -hide_banner -v error -f concat -safe 0 -i "$OUT/list.txt" -c copy -y "$OUT/demo_concat.mp4"
# 3) BGM 混音（合成 440Hz 作 BGM；aloop 铺满；amix 2 路；正式用加 -ac 2）
"$FF" -hide_banner -v error -ss 5 -t 10 -i "$IN" -f lavfi -t 10 -i "sine=frequency=440:sample_rate=48000" \
  -filter_complex "[1:a]volume=0.15,aloop=loop=0:size=480000[bgm];[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=0[aout]" \
  -map 0:v -map "[aout]" -c:v copy -c:a aac -b:a 160k -ac 2 -y "$OUT/demo_bgm.mp4"
# 4) xfade 转场（需重编码；此处 native mpeg4，快；质量要求高时用 h264_mediacodec 或 x264）
"$FF" -hide_banner -v error -ss 2 -t 5 -i "$IN" -c:v mpeg4 -q:v 4 -an -y "$OUT/x1.mp4"
"$FF" -hide_banner -v error -ss 12 -t 5 -i "$IN" -c:v mpeg4 -q:v 4 -an -y "$OUT/x2.mp4"
"$FF" -hide_banner -v error -i "$OUT/x1.mp4" -i "$OUT/x2.mp4" \
  -filter_complex "[0:v][1:v]xfade=transition=fade:duration=1:offset=4[v]" -map "[v]" -c:v mpeg4 -q:v 4 -y "$OUT/demo_xfade.mp4"
# 5) 软字幕（mov_text 进 MP4，播放器可显示中文；硬字幕见 hard_subtitle.sh）
printf '1\n00:00:03,000 --> 00:00:07,000\n这是一条中文字幕测试\n\n2\n00:00:08,000 --> 00:00:12,000\n第二句：软字幕验证\n' > "$OUT/demo.srt"
"$FF" -hide_banner -v error -ss 5 -t 10 -i "$IN" -i "$OUT/demo.srt" \
  -map 0:v -map 0:a -map 1:s -c:v copy -c:a copy -c:s mov_text -metadata:s:s:0 language=chi -y "$OUT/demo_softsub.mp4"
set +x
echo "-- 产物 --"
ls -l "$OUT"/demo_*.mp4
"$CACHE/bin/ffprobe" -v error -show_entries stream=index,codec_type,codec_name -of csv=p=0 "$OUT/demo_softsub.mp4"
