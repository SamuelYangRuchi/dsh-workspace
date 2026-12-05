#!/usr/bin/env python3
"""Decompress an LZ4 frame file using the system liblz4.so via ctypes.

Usage: unlz4.py <input.lz4> <output> [max_input_bytes]
If max_input_bytes is given, stop after consuming that many compressed bytes
(used for quick previews / partial extraction).
"""
import ctypes
import sys
import time

LIB = "/system/lib64/liblz4.so"
lz4 = ctypes.CDLL(LIB)

LZ4F_VERSION = 100
lz4.LZ4F_createDecompressionContext.restype = ctypes.c_size_t
lz4.LZ4F_createDecompressionContext.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_uint]
lz4.LZ4F_decompress.restype = ctypes.c_size_t
lz4.LZ4F_decompress.argtypes = [
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.POINTER(ctypes.c_size_t),
    ctypes.c_void_p,
    ctypes.POINTER(ctypes.c_size_t),
    ctypes.c_void_p,
]
lz4.LZ4F_isError.restype = ctypes.c_uint
lz4.LZ4F_isError.argtypes = [ctypes.c_size_t]
lz4.LZ4F_getErrorName.restype = ctypes.c_char_p
lz4.LZ4F_getErrorName.argtypes = [ctypes.c_size_t]
lz4.LZ4F_freeDecompressionContext.restype = ctypes.c_size_t
lz4.LZ4F_freeDecompressionContext.argtypes = [ctypes.c_void_p]


def main():
    src_path, dst_path = sys.argv[1], sys.argv[2]
    max_in = int(sys.argv[3]) if len(sys.argv) > 3 else 0

    ctx = ctypes.c_void_p()
    rc = lz4.LZ4F_createDecompressionContext(ctypes.byref(ctx), LZ4F_VERSION)
    if lz4.LZ4F_isError(rc):
        raise SystemExit("createDecompressionContext: %s" % lz4.LZ4F_getErrorName(rc).decode())

    IN = 8 << 20
    OUT = 8 << 20
    srcbuf = ctypes.create_string_buffer(IN)
    dstbuf = ctypes.create_string_buffer(OUT)

    f = open(src_path, "rb", buffering=0)
    out = open(dst_path, "wb", buffering=1 << 20)
    t0 = time.time()
    total_in = 0
    total_out = 0
    last_log = 0
    frames = 0

    while True:
        want = IN
        if max_in:
            remain = max_in - total_in
            if remain <= 0:
                break
            want = min(IN, remain)
        n = f.readinto(srcbuf)
        if n == 0:
            break
        total_in += n
        pos = 0
        rem = n
        while rem > 0:
            dst_size = ctypes.c_size_t(OUT)
            src_size = ctypes.c_size_t(rem)
            ret = lz4.LZ4F_decompress(
                ctx,
                ctypes.byref(dstbuf, 0),
                ctypes.byref(dst_size),
                ctypes.byref(srcbuf, pos),
                ctypes.byref(src_size),
                None,
            )
            if lz4.LZ4F_isError(ret):
                raise SystemExit(
                    "LZ4F_decompress error at in=%d out=%d: %s"
                    % (total_in, total_out, lz4.LZ4F_getErrorName(ret).decode())
                )
            consumed = src_size.value
            produced = dst_size.value
            if produced:
                out.write(dstbuf.raw[:produced])
                total_out += produced
            pos += consumed
            rem -= consumed
            if ret == 0:
                frames += 1
                if rem > 0:
                    # concatenated frame: reset context for next frame
                    lz4.LZ4F_freeDecompressionContext(ctx)
                    ctx = ctypes.c_void_p()
                    rc = lz4.LZ4F_createDecompressionContext(ctypes.byref(ctx), LZ4F_VERSION)
                    if lz4.LZ4F_isError(rc):
                        raise SystemExit("recreate ctx failed")
                else:
                    break
            if consumed == 0 and produced == 0:
                raise SystemExit("stalled at in=%d out=%d" % (total_in, total_out))
        if total_in - last_log >= (256 << 20):
            last_log = total_in
            el = time.time() - t0
            print(
                "progress in=%.1fMB out=%.1fMB %.1fMB/s" % (total_in / 1e6, total_out / 1e6, total_in / 1e6 / el),
                flush=True,
            )
        if max_in and total_in >= max_in:
            break

    out.flush()
    out.close()
    f.close()
    lz4.LZ4F_freeDecompressionContext(ctx)
    el = time.time() - t0
    print(
        "done frames=%d in=%.1fMB out=%.1fMB %.2fs %.1fMB/s"
        % (frames, total_in / 1e6, total_out / 1e6, el, total_in / 1e6 / max(el, 1e-9)),
        flush=True,
    )


if __name__ == "__main__":
    main()
