# -*- coding: utf-8 -*-
"""单独重出 APK 下载二维码 SVG（segno，error=H，矢量可解码）。
用法：python3 scripts/make_qr_svg.py daodejing
"""
import re, sys
import segno

SITE = "https://q1z2q3-debug.github.io/runze-daokedao"
src = open('build.py', encoding='utf-8').read()
pat = re.compile(r'dict\(key="([a-z]+)", title="[^"]*", ver="[^"]*", size="[^"]*", file="([^"]+)"')
want = sys.argv[1:] or ['daodejing']
for key, f in pat.findall(src):
    if key in want:
        url = f"{SITE}/apk/{f}"
        segno.make(url, error="h").save(f"docs/assets/apk-qr/{key}.svg",
                                        scale=10, border=4, dark="black", light="white")
        print(key, url)
