#!/bin/sh
# 스텝백 전체 빌드 — 순서를 지켜야 events.html·record.html 이 메인과 같은 키(세션)를 씁니다.
set -e
cd "$(dirname "$0")/.."
python3 src/build_data.py
python3 src/build_site.py
python3 src/build_events.py
python3 src/build_record.py
