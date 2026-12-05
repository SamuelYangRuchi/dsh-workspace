#!/system/bin/sh
# 硬字幕（中文 ASS 烧录）— 方案 B：GPL 构建 + shizuku shell(uid 2000)。
# ⚠ 本脚本必须以 **shell 身份** 运行（经 shizuku 特权通道），因为它 exec 的 glibc 静态二进制
#    在 App uid 下会 SIGSYS（Bad system call）。App uid 只能跑方案 A（无 libass）。
# 前置: /data/local/tmp/ffmpeg_glibc （见 install_gpl_ffmpeg.sh）
# 用法: sh hard_subtitle.sh <input.mp4> [start] [duration] [out.mp4]
FF=/data/local/tmp/ffmpeg_glibc
IN="${1:?用法: hard_subtitle.sh <input.mp4> [start] [duration] [out]}"
START="${2:-5}"
DUR="${3:-10}"
OUT="${4:-/sdcard/Download/vtc/out/hard_sub_${START}s.mp4}"
ASS=/sdcard/Download/vtc/demo.ass
mkdir -p "$(dirname "$OUT")"
cat > "$ASS" <<'EOF'
[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Noto Sans CJK SC,72,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,4,2,2,40,40,120,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.50,0:00:05.00,Default,,0,0,0,,这是一条中文字幕（ASS 烧录）
Dialogue: 0,0:00:05.00,0:00:09.50,Default,,0,0,0,,第二句：中文 OK
EOF
t0=$(date +%s)
"$FF" -hide_banner -v warning -ss "$START" -t "$DUR" -i "$IN" \
  -vf "format=yuv420p,ass=$ASS:fontsdir=/system/fonts" \
  -c:v libx264 -preset veryfast -crf 23 -threads 8 -c:a aac -b:a 128k \
  -movflags +faststart -y "$OUT"
t1=$(date +%s)
echo "[hard_subtitle] out=$OUT  elapsed=$((t1-t0))s"
# 抽 1 帧验证（App 侧可用 read_image 查看）
"$FF" -hide_banner -v error -ss 2 -i "$OUT" -frames:v 1 -vf scale=-2:1280 -y "${OUT%.mp4}_check.png"
ls -l "$OUT" "${OUT%.mp4}_check.png" 2>/dev/null
