# -*- coding: utf-8 -*-
"""스텝백 ✍️ 기록작성 페이지(record.html) 빌드.

index.html 과 **같은 ENC 암호문**을 그대로 넣습니다 — 같은 salt·같은 입장 코드라
메인에서 한 번 입장한 기기(localStorage 의 AES 키)로 record.html 이 바로 열립니다.

    python3 src/build_record.py            # index.html 의 ENC 를 복사해 빌드
    python3 src/build_record.py --code 2015  # index.html 이 없을 때 직접 암호화

배포물: record.html (선수 이름은 암호문으로만 들어갑니다)
"""
import argparse, base64, gzip, hashlib, io, json, os, re, secrets, sys

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ITER = 200000
read = lambda p: io.open(p, encoding="utf-8").read()
write = lambda p, s: io.open(p, "w", encoding="utf-8", newline="\n").write(s)


def enc_from_index():
    p = os.path.join(SITE, "index.html")
    if not os.path.exists(p):
        return None
    m = re.search(r"const ENC = (\{.*?\});\n", read(p), re.S)
    if not m:
        return None
    return m.group(1).strip()


def shared_salt():
    """index.html 과 같은 공용 salt(src/enc_salt.b64) — 없으면 이번에 만들어 고정합니다."""
    sfile = os.path.join(SITE, "src", "enc_salt.b64")
    if os.path.exists(sfile):
        s = read(sfile).strip()
        if s:
            return base64.b64decode(s)
    salt = secrets.token_bytes(16)
    write(sfile, base64.b64encode(salt).decode("ascii"))
    return salt


def build_enc(code):
    data = json.loads(read(os.path.join(SITE, "src", "data.json")))
    plain = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    raw = gzip.compress(plain, 9)
    salt, iv = shared_salt(), secrets.token_bytes(12)
    key = hashlib.pbkdf2_hmac("sha256", code.encode("utf-8"), salt, ITER, dklen=32)
    ct = AESGCM(key).encrypt(iv, raw, None)
    b64 = lambda b: base64.b64encode(b).decode("ascii")
    return json.dumps({"v": 1, "kdf": "PBKDF2-SHA256", "iter": ITER, "cipher": "AES-GCM", "zip": "gzip",
                       "salt": b64(salt), "iv": b64(iv), "ct": b64(ct), "raw": len(plain)},
                      separators=(",", ":"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code")
    args = ap.parse_args()

    enc = enc_from_index()
    if enc is None:
        code = (args.code or os.environ.get("STEPBACK_ENTRY_CODE") or "").strip()
        if not code:
            f = os.path.join(SITE, ".entry-code")
            if os.path.exists(f):
                code = read(f).strip()
        if not code:
            sys.exit("index.html 의 ENC 도, 입장 코드도 없습니다. 먼저 src/build_site.py 로 메인을 빌드하세요.")
        enc = build_enc(code)
        if code in enc:
            sys.exit("빌드 중단 — 입장 코드가 암호문에 그대로 남았습니다")
        print("index.html 없이 data.json 으로 직접 암호화했습니다 (세션 공유는 코드가 같을 때만)")

    tpl = read(os.path.join(SITE, "src", "record.template.html"))
    if "/*__ENC__*/" not in tpl:
        sys.exit("record.template.html 에 /*__ENC__*/ 자리표시자가 없습니다.")
    out = tpl.replace("/*__ENC__*/", enc)

    # 누출 검사 — 선수 이름 평문이 없어야 합니다
    data = json.loads(read(os.path.join(SITE, "src", "data.json")))
    names = set()
    for p in data["members"] + data["outsiders"] + data["guests"] + data["roster"]:
        names.add(p["name"])
    names.update(data["absent"])
    leaks = sorted(n for n in names if n and n in out)
    if leaks:
        sys.exit("빌드 중단 — 평문 이름 노출: " + ", ".join(leaks))

    write(os.path.join(SITE, "record.html"), out)
    print("record.html", f"{len(out.encode('utf-8')):,} bytes", "· 평문 이름 검사 통과", len(names))


if __name__ == "__main__":
    main()
