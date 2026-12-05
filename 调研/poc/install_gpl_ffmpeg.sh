#!/system/bin/sh
# 方案 B 获取与落位：GPL 全功能 ffmpeg（johnvansickle 6.1-static，含 libx264/libx265/libass/zscale/tonemap）
# 步骤 1/2 在 App uid 下可跑；步骤 3 需经 shizuku 特权通道（shell uid 2000）。
CACHE=/data/user/0/com.deepseek.harness/cache/video-toolchain
DL="$CACHE/dl"
mkdir -p "$DL"
CURL=/data/user/0/com.deepseek.harness/files/payload/runtime/bin/curl
KEY=/data/user/0/com.deepseek.harness/files/payload/bin/python3

# 1) 下载 + 解压（Python zipfile，Android 无 unzip 命令）
[ -f "$DL/ffmpeg-6.1-linux-arm-64.zip" ] || \
  "$CURL" -sSL -o "$DL/ffmpeg-6.1-linux-arm-64.zip" \
    https://github.com/ffbinaries/ffbinaries-prebuilt/releases/download/v6.1/ffmpeg-6.1-linux-arm-64.zip
[ -x "$DL/ffb/ffmpeg" ] || "$KEY" - "$DL" <<'PY'
import zipfile, sys, os
dl = sys.argv[1]
out = os.path.join(dl, 'ffb'); os.makedirs(out, exist_ok=True)
with zipfile.ZipFile(os.path.join(dl, 'ffmpeg-6.1-linux-arm-64.zip')) as z:
    z.extractall(out)
os.chmod(os.path.join(out, 'ffmpeg'), 0o755)
PY
chmod 755 "$DL/ffb/ffmpeg"
# 2) 转存到 /sdcard（App 可写；shizuku shell 能读）
mkdir -p /sdcard/Download/vtc
cp "$DL/ffb/ffmpeg" /sdcard/Download/vtc/ffmpeg_glibc
echo "staged: /sdcard/Download/vtc/ffmpeg_glibc ($(stat -c%s /sdcard/Download/vtc/ffmpeg_glibc) bytes)"
# 3) 落到 /data/local/tmp 并验证（此步请用 shizuku 特权通道执行下行命令）
cat <<'EOS'
--- 以 shizuku shell 身份执行 ---
cp /sdcard/Download/vtc/ffmpeg_glibc /data/local/tmp/ffmpeg_glibc
chmod 755 /data/local/tmp/ffmpeg_glibc
/data/local/tmp/ffmpeg_glibc -hide_banner -version | head -3
# 期望: ffmpeg version 6.1-static https://johnvansickle.com/ffmpeg/
EOS
