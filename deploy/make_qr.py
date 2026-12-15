# -*- coding: utf-8 -*-
"""
CRBS 演示二维码生成器（纯 Python 标准库实现，零第三方依赖）
=====================================================================
用途：把演示 URL（Render / Sealos / Zeabur / cloudflared 临时隧道 / 本机演示地址）
      生成二维码 PNG，贴到答辩 PPT、海报或参赛材料中，评审扫码即可打开演示环境。

用法：
    python deploy/make_qr.py --url "https://crbs-demo.onrender.com" --out 参赛材料/演示二维码.png
    python deploy/make_qr.py --url "http://192.168.1.20:8080" --out .tmp/qr-lan.png --scale 10

特性：
  - 纯标准库实现 QR Code（Byte 模式、纠错等级 M、版本 1~10 自动选择、自动选最优掩码、
    Reed-Solomon 纠错、PNG 直写），无需 pip install，离线可用；
  - 最多支持约 213 字节 URL（版本 10-M），演示 URL 远超够用；
  - 输出带 4 模块静区（quiet zone）、默认 8 像素/模块的黑白 PNG；
  - 若已安装 qrcode 库也可用 `--engine qrcode` 走第三方实现（生成结果等价，仅作对照）。

说明：二维码内容就是 `--url` 原文；URL 改了要重新生成（临时隧道地址每次重启都会变）。
"""
import argparse
import os
import struct
import sys
import zlib

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# ---------------------------------------------------------------------------
# QR 规格表（纠错等级 M）：{版本: (每块纠错码字数, [各数据块的数据码字数]), ...}
# 总码字数 = sum(blocks) + ec * len(blocks)；容量与 ISO/IEC 18004 一致。
# ---------------------------------------------------------------------------
ECC_M = {
    1: (10, [16]),
    2: (16, [28]),
    3: (26, [44]),
    4: (18, [32, 32]),
    5: (24, [43, 43]),
    6: (16, [27, 27, 27, 27]),
    7: (18, [31, 31, 31, 31]),
    8: (22, [38, 38, 39, 39]),
    9: (22, [36, 36, 36, 37, 37]),
    10: (26, [43, 43, 43, 43, 44]),
}
ALIGN_POS = {
    1: [],
    2: [6, 18],
    3: [6, 22],
    4: [6, 26],
    5: [6, 30],
    6: [6, 34],
    7: [6, 22, 38],
    8: [6, 24, 42],
    9: [6, 26, 46],
    10: [6, 28, 50],
}
ECC_LEVEL_BITS_M = 0b00  # 纠错等级 M 的格式信息位


def max_payload_bytes(version):
    """版本 version（纠错 M）Byte 模式最大可编码字节数。"""
    total_data = sum(ECC_M[version][1])
    overhead_bits = 4 + (8 if version <= 9 else 16)
    return (total_data * 8 - overhead_bits) // 8


def pick_version(payload_len):
    for v in sorted(ECC_M):
        if payload_len <= max_payload_bytes(v):
            return v
    raise ValueError(
        f"URL 过长：{payload_len} 字节，超出本实现支持的上限（{max_payload_bytes(10)} 字节，版本 10-M）。"
        "请缩短 URL 或改用短链。")


# ---------------------------------------------------------------------------
# GF(256) / Reed-Solomon
# ---------------------------------------------------------------------------
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a, b):
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator(ec_len):
    """生成多项式 ∏(x - α^i)，系数按高次→低次排列，首项为 1。"""
    g = [1]
    for i in range(ec_len):
        a = _GF_EXP[i]
        ng = [0] * (len(g) + 1)
        for j, c in enumerate(g):
            ng[j] ^= c
            ng[j + 1] ^= _gf_mul(c, a)
        g = ng
    return g


def _rs_encode(data, ec_len):
    gen = _rs_generator(ec_len)
    rem = [0] * ec_len
    for b in data:
        factor = b ^ rem[0]
        rem = rem[1:] + [0]
        if factor:
            for i in range(ec_len):
                rem[i] ^= _gf_mul(gen[i + 1], factor)
    return rem


# ---------------------------------------------------------------------------
# 数据编码 + 分块 + 交织
# ---------------------------------------------------------------------------
def _encode_data(payload, version):
    ec_len, block_sizes = ECC_M[version]
    total_data = sum(block_sizes)
    bits = []

    def add(value, nbits):
        for i in range(nbits - 1, -1, -1):
            bits.append((value >> i) & 1)

    add(0b0100, 4)  # Byte 模式指示符
    add(len(payload), 8 if version <= 9 else 16)  # 字符计数
    for byte in payload:
        add(byte, 8)
    cap = total_data * 8
    if len(bits) > cap:
        raise ValueError("payload 超出该版本容量")
    bits.extend([0] * min(4, cap - len(bits)))  # 终止符（最多 4 个 0）
    while len(bits) % 8:
        bits.append(0)
    data = []
    for i in range(0, len(bits), 8):
        v = 0
        for b in bits[i:i + 8]:
            v = (v << 1) | b
        data.append(v)
    pad = (0xEC, 0x11)
    k = 0
    while len(data) < total_data:
        data.append(pad[k & 1])
        k += 1

    # 分块
    blocks, pos = [], 0
    for sz in block_sizes:
        blocks.append(data[pos:pos + sz])
        pos += sz
    ecs = [_rs_encode(blk, ec_len) for blk in blocks]

    # 交织：先按列交织数据码字，再按列交织纠错码字
    out = []
    for i in range(max(block_sizes)):
        for blk in blocks:
            if i < len(blk):
                out.append(blk[i])
    for i in range(ec_len):
        for ec in ecs:
            out.append(ec[i])
    return out


# ---------------------------------------------------------------------------
# 矩阵绘制
# ---------------------------------------------------------------------------
def _bch_remainder(data, generator, degree):
    rem = data << degree
    gen_deg = generator.bit_length() - 1
    while rem.bit_length() - 1 >= gen_deg:
        rem ^= generator << (rem.bit_length() - 1 - gen_deg)
    return rem


def _format_bits(mask):
    """15 位格式信息：纠错等级 M + 掩码号 + BCH(15,5) + 掩码 0x5412。"""
    data = (ECC_LEVEL_BITS_M << 3) | (mask & 0b111)
    rem = _bch_remainder(data, 0x537, 10)
    return ((data << 10) | rem) ^ 0x5412


def _version_bits(version):
    """18 位版本信息（版本 7+）：版本号 + BCH(18,6)。"""
    rem = _bch_remainder(version, 0x1F25, 12)
    return (version << 12) | rem


def _mask_condition(mask, r, c):
    if mask == 0:
        return (r + c) % 2 == 0
    if mask == 1:
        return r % 2 == 0
    if mask == 2:
        return c % 3 == 0
    if mask == 3:
        return (r + c) % 3 == 0
    if mask == 4:
        return (r // 2 + c // 3) % 2 == 0
    if mask == 5:
        return (r * c) % 2 + (r * c) % 3 == 0
    if mask == 6:
        return ((r * c) % 2 + (r * c) % 3) % 2 == 0
    return ((r + c) % 2 + (r * c) % 3) % 2 == 0


def _draw_function_patterns(version):
    size = 21 + 4 * (version - 1)
    mat = [[0] * size for _ in range(size)]
    func = [[False] * size for _ in range(size)]

    def put(r, c, dark):
        if 0 <= r < size and 0 <= c < size:
            mat[r][c] = 1 if dark else 0
            func[r][c] = True

    # 定位图形（7x7）+ 分隔符（四周 1 格白边，标记为功能区）
    for (r0, c0) in ((0, 0), (0, size - 7), (size - 7, 0)):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = r0 + dr, c0 + dc
                if not (0 <= r < size and 0 <= c < size):
                    continue
                if 0 <= dr <= 6 and 0 <= dc <= 6:
                    dark = (dr in (0, 6) or dc in (0, 6)
                            or (2 <= dr <= 4 and 2 <= dc <= 4))
                else:
                    dark = False
                put(r, c, dark)

    # 定时图形（第 6 行 / 第 6 列）
    for i in range(8, size - 8):
        put(6, i, i % 2 == 0)
        put(i, 6, i % 2 == 0)

    # 校正图形（5x5，跳过与定位图形重叠者）
    align = ALIGN_POS[version]
    for ar in align:
        for ac in align:
            if ((ar <= 8 and ac <= 8) or (ar <= 8 and ac >= size - 9)
                    or (ar >= size - 9 and ac <= 8)):
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    dark = max(abs(dr), abs(dc)) != 1
                    put(ar + dr, ac + dc, dark)

    # 版本信息（7+）
    if version >= 7:
        bits = _version_bits(version)
        for i in range(18):
            bit = (bits >> i) & 1
            a = size - 11 + i % 3
            b = i // 3
            put(a, b, bit)  # 左下 3x6
            put(b, a, bit)  # 右上 6x3

    return mat, func


def _draw_format_bits(mat, func, mask):
    size = len(mat)
    bits = _format_bits(mask)

    def put(r, c, bit):
        mat[r][c] = 1 if bit else 0
        func[r][c] = True

    for i in range(6):
        put(i, 8, (bits >> i) & 1)
    put(7, 8, (bits >> 6) & 1)
    put(8, 8, (bits >> 7) & 1)
    put(8, 7, (bits >> 8) & 1)
    for i in range(9, 15):
        put(8, 14 - i, (bits >> i) & 1)

    for i in range(8):
        put(8, size - 1 - i, (bits >> i) & 1)
    for i in range(8, 15):
        put(size - 15 + i, 8, (bits >> i) & 1)

    put(size - 8, 8, 1)  # 固定暗模块


def _reserve_format_cells(func):
    """数据位摆放前先把 30 个格式信息位 + 固定暗模块标记为功能区，避免数据覆盖。"""
    size = len(func)
    for i in range(6):
        func[i][8] = True
    func[7][8] = True
    func[8][8] = True
    func[8][7] = True
    for i in range(9, 15):
        func[8][14 - i] = True
    for i in range(8):
        func[8][size - 1 - i] = True
    for i in range(8, 15):
        func[size - 15 + i][8] = True
    func[size - 8][8] = True


def _place_data(mat, func, codewords):
    size = len(mat)
    total_bits = len(codewords) * 8
    i = 0
    right = size - 1
    while right >= 1:
        if right == 6:
            right = 5  # 跳过第 6 列（定时图形）
        for vert in range(size):
            for j in range(2):
                c = right - j
                upward = ((right + 1) & 2) == 0
                r = (size - 1 - vert) if upward else vert
                if not func[r][c]:
                    if i < total_bits:
                        bit = (codewords[i >> 3] >> (7 - (i & 7))) & 1
                        i += 1
                    else:
                        bit = 0  # 剩余位（remainder bits）填 0
                    mat[r][c] = bit
        right -= 2


def _apply_mask(mat, func, mask):
    size = len(mat)
    for r in range(size):
        row = mat[r]
        frow = func[r]
        for c in range(size):
            if not frow[c] and _mask_condition(mask, r, c):
                row[c] ^= 1


def _run_penalty(line):
    score = 0
    run_color = line[0]
    run_len = 1
    for v in line[1:]:
        if v == run_color:
            run_len += 1
        else:
            if run_len >= 5:
                score += 3 + (run_len - 5)
            run_color = v
            run_len = 1
    if run_len >= 5:
        score += 3 + (run_len - 5)
    return score


def _penalty(mat):
    size = len(mat)
    score = 0
    cols = [[mat[r][c] for r in range(size)] for c in range(size)]
    for row in mat:
        score += _run_penalty(row)
    for col in cols:
        score += _run_penalty(col)
    # 2x2 同色块
    for r in range(size - 1):
        for c in range(size - 1):
            if mat[r][c] == mat[r][c + 1] == mat[r + 1][c] == mat[r + 1][c + 1]:
                score += 3
    # 类似定位图形的 1:1:3:1:1 模式
    pat_a = [1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0]
    pat_b = [0, 0, 0, 0, 1, 0, 1, 1, 1, 0, 1]
    for line in mat + cols:
        for i in range(size - 10):
            seg = line[i:i + 11]
            if seg == pat_a or seg == pat_b:
                score += 40
    # 明暗比例
    dark = sum(sum(row) for row in mat)
    total = size * size
    k = abs(dark * 20 - total * 10) // total
    score += 10 * k
    return score


def make_matrix(text):
    """返回 (matrix, version, mask)：matrix[r][c] ∈ {0,1}。"""
    payload = text.encode("utf-8")
    version = pick_version(len(payload))
    codewords = _encode_data(payload, version)
    mat, func = _draw_function_patterns(version)
    _reserve_format_cells(func)
    _place_data(mat, func, codewords)

    best_mask, best_score = 0, None
    for mask in range(8):
        _apply_mask(mat, func, mask)
        _draw_format_bits(mat, func, mask)
        score = _penalty(mat)
        if best_score is None or score < best_score:
            best_mask, best_score = mask, score
        _apply_mask(mat, func, mask)  # 撤销掩码，恢复数据位
    _apply_mask(mat, func, best_mask)
    _draw_format_bits(mat, func, best_mask)
    return mat, version, best_mask


# ---------------------------------------------------------------------------
# 纯标准库 PNG 写出（RGB 8-bit，无第三方依赖）
# ---------------------------------------------------------------------------
def _png_chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def write_png(path, matrix, scale=8, border=4, dark=(0, 0, 0), light=(255, 255, 255)):
    n = len(matrix)
    size = (n + 2 * border) * scale
    raw = bytearray()
    for y in range(size):
        raw.append(0)  # 每行滤波类型 0
        my = y // scale - border
        for x in range(size):
            mx = x // scale - border
            is_dark = 0 <= my < n and 0 <= mx < n and matrix[my][mx]
            raw.extend(dark if is_dark else light)
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)  # 8bit RGB
    png = (b"\x89PNG\r\n\x1a\n"
           + _png_chunk(b"IHDR", ihdr)
           + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + _png_chunk(b"IEND", b""))
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return size


# ---------------------------------------------------------------------------
# 可选：第三方 qrcode 库对照实现（--engine qrcode）
# ---------------------------------------------------------------------------
def make_matrix_qrcode_lib(text):
    try:
        import qrcode  # type: ignore
    except ImportError as exc:
        raise SystemExit("未安装 qrcode 库：pip install qrcode（或直接用默认的纯标准库实现）") from exc
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=0)
    qr.add_data(text)
    qr.make(fit=True)
    rows = qr.get_matrix()
    if rows and isinstance(rows[0], (list, tuple)):
        matrix = [[1 if cell else 0 for cell in row] for row in rows]
    else:
        flat = [1 if cell else 0 for cell in rows]
        n = int(len(flat) ** 0.5)
        if n * n != len(flat):
            raise SystemExit("qrcode 库返回的矩阵不是方阵，无法转换")
        matrix = [[flat[r * n + c] for c in range(n)] for r in range(n)]
    return matrix, 0, -1


def main():
    ap = argparse.ArgumentParser(description="生成 CRBS 演示 URL 的二维码 PNG（纯标准库实现）")
    ap.add_argument("--url", default="http://localhost:8080", help="要编码的演示地址（默认 http://localhost:8080）")
    ap.add_argument("--out", default="qr-demo.png", help="输出 PNG 路径（默认 ./qr-demo.png）")
    ap.add_argument("--scale", type=int, default=8, help="每模块像素数（默认 8）")
    ap.add_argument("--border", type=int, default=4, help="静区模块数（默认 4，QR 标准推荐）")
    ap.add_argument("--engine", choices=["pure", "qrcode"], default="pure",
                    help="pure=内置纯标准库实现（默认，零依赖）；qrcode=使用第三方 qrcode 库")
    args = ap.parse_args()

    url = args.url.strip()
    if not url:
        raise SystemExit("--url 不能为空")
    if args.engine == "qrcode":
        matrix, version, mask = make_matrix_qrcode_lib(url)
    else:
        matrix, version, mask = make_matrix(url)
    px = write_png(args.out, matrix, scale=args.scale, border=args.border)
    print(f"URL    : {url}")
    if version:
        print(f"QR     : 版本 {version} / 纠错 M / 掩码 {mask} / 模块 {len(matrix)}x{len(matrix)}")
    print(f"PNG    : {os.path.abspath(args.out)}  ({px}x{px}px，{args.scale}px/模块，静区 {args.border} 模块)")
    print("提示   : 临时隧道或平台分配的 URL 变化后，请重新运行本脚本生成新二维码。")


if __name__ == "__main__":
    main()
