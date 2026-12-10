#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Apps Script 웹 앱 주소를 앱에 넣고, 새 빌드로 올린다.

사용: python3 set-api-url.py https://script.google.com/macros/s/..../exec

· index.html 의  var API_URL = '';  를 채운다
· app-build(예: 20261210-1)와 sw.js 캐시 이름(zam-budget-v1)을 함께 올려
  홈화면에 설치된 앱이 예전 화면을 물고 있지 않게 한다
"""
import pathlib
import re
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent


def main():
    if len(sys.argv) < 2 or not sys.argv[1].startswith('https://script.google.com/macros/s/'):
        print('사용: python3 set-api-url.py https://script.google.com/macros/s/<배포ID>/exec')
        return 1
    url = sys.argv[1].strip()

    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    html, n = re.subn(r"var API_URL = '[^']*';", "var API_URL = '%s';" % url, html, count=1)
    if n != 1:
        print('API_URL 줄을 찾지 못했습니다')
        return 1

    m = re.search(r'<meta name="app-build" content="(\d{8})-(\d+)">', html)
    if m:
        build = '%s-%d' % (time.strftime('%Y%m%d'), int(m.group(2)) + 1)
        html = html.replace(m.group(0), '<meta name="app-build" content="%s">' % build)
    else:
        build = ''
    (ROOT / 'index.html').write_text(html, encoding='utf-8')

    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    sw, k = re.subn(r"var CACHE = 'zam-budget-v(\d+)';",
                    lambda mm: "var CACHE = 'zam-budget-v%d';" % (int(mm.group(1)) + 1), sw)
    (ROOT / 'sw.js').write_text(sw, encoding='utf-8')

    print('API_URL 넣음 →', url)
    if build:
        print('app-build →', build)
    if k:
        print('sw 캐시 → v%d' % (int(re.search(r"v(\d+)", sw).group(1))))
    return 0


if __name__ == '__main__':
    sys.exit(main())
