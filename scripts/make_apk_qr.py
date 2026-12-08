# -*- coding: utf-8 -*-
"""按 build.py 的 APK 条目生成下载二维码（PNG，qrcode，600×600，border=4）。
SVG 版描边细、扫码器不稳，统一改 PNG。用法: python3 scripts/make_apk_qr.py [key...]"""
import os, re, sys
import qrcode

SITE = "https://q1z2q3-debug.github.io/runze-daokedao"
src = open('build.py', encoding='utf-8').read()
pat = re.compile(r'dict\(key="([a-z]+)", title="[^"]*", ver="[^"]*", size="[^"]*", file="([^"]+)"')
items = pat.findall(src)
# 二进制不入库时，总站 docs/apk 里没有该包：二维码改编码 Release 直链
dl_pat = re.compile(r'dict\(key="([a-z]+)".*?dl="([^"]+)"', re.S)
want = sys.argv[1:] or [k for k, _ in items]
for key, f in items:
    if key not in want:
        continue
    dl = dict(dl_pat.findall(src)).get(key, "")
    tracked = os.popen(f'git ls-files "docs/apk/{f}"').read().strip()
    url = f"{SITE}/apk/{f}" if tracked else (dl or f"{SITE}/apk/{f}")
    # 长链（Release 直链 100+ 字符）模块密，10px/模块 小图解码器读不出；
    # 自适应放大：整图不小于 1000px，静区 8 模块。
    q = qrcode.QRCode(box_size=10, border=8, error_correction=qrcode.constants.ERROR_CORRECT_M)
    q.add_data(url)
    q.make(fit=True)
    n = q.modules_count + 16
    bs = max(10, -(-1000 // n))
    img = q.make_image(fill_color="black", back_color="white")
    img = img.resize((n * bs, n * bs), 0)
    img.save(f"docs/assets/apk-qr/{key}.png")
    print(key, url)
