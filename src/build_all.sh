#!/bin/sh
# 스텝백 전체 빌드 — 순서를 지켜야 events.html·record.html 이 메인과 같은 키(세션)를 씁니다.
set -e
cd "$(dirname "$0")/.."
python3 src/build_data.py
python3 src/build_site.py
python3 src/build_events.py
python3 src/build_record.py
# 세 페이지의 ENC salt 가 모두 같은지 확인 — 다르면 세션(무입장 이동)이 깨집니다.
python3 - <<'PY'
import io, re, sys
salts = {}
for f in ("index.html", "events.html", "record.html"):
    m = re.search(r'"salt":"([A-Za-z0-9+/=]+)"', io.open(f, encoding="utf-8").read())
    salts[f] = m.group(1) if m else None
if len(set(salts.values())) != 1 or None in salts.values():
    sys.exit("빌드 중단 — 페이지별 salt 불일치: %s" % salts)
print("salt 통일 확인:", salts["index.html"])
PY
