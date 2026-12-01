# -*- coding: utf-8 -*-
"""单独重出 APK 下载二维码 SVG（segno，error=H，矢量可解码）。
上游自动化提交会覆盖 make_apk_qr.py，故 svg 生成独立成此脚本，随时可复跑：
    python3 scripts/make_qr_svg.py daodejing
"""
import re, sys
import segno

SITE = "https://q1z2q3-debug.github.io/runze-daokedao"
src = open('build.py', encoding='utf-8').read()
pat = re.compile(r'dict\(key="([a-z]+)", title="[^"]*", ver="[^"]*", size="[^"]*", file="([^"]+)"')
for key, f in pat.findall(src):
    if key not in (sys.argv[1:] or ['daodejing']):
        continue
    url = f"{SITE}/apk/{f}"
    segno.make(url, error="h").save(f"docs/assets/apk-qr/{key}.svg",
                                    scale=10, border=4, dark="black", light="white")
    print(key, url)
