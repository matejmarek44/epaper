"""Zapisuje teplotu z čidla displeje do zašifrovaného deníku ve větvi "teplota".

Repozitář je veřejný, proto je deník zašifrovaný (AES-256-GCM, klíč z hesla přes PBKDF2).
Heslo je jen v GitHub Secrets jako TEPLOTA_HESLO. Bez něj se nic nezapisuje.
Soubor: sůl 16 B, iv 12 B, šifra. Uvnitř jsou záznamy po 6 B: čas v minutách (uint32) a teplota v setinách °C (int16).
"""
import datetime as dt, os, struct, subprocess, sys, tempfile
from pathlib import Path

import data

SOUBOR, VETEV, KOL = "teplota.bin", "teplota", 600_000


def klic(heslo, sul):
    from cryptography.hazmat.primitives.hashes import SHA256
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    return PBKDF2HMAC(SHA256(), 32, sul, KOL).derive(heslo.encode())


def zasifruj(rows, heslo):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    sul, iv = os.urandom(16), os.urandom(12)
    return sul + iv + AESGCM(klic(heslo, sul)).encrypt(iv, b"".join(struct.pack("<Ih", t, v) for t, v in rows), None)


def rozsifruj(blob, heslo):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    return list(struct.iter_unpack("<Ih", AESGCM(klic(heslo, blob[:16])).decrypt(blob[16:28], blob[28:], None)))


def mereni():
    """(čas posledního kontaktu displeje v minutách, setiny °C), nebo None."""
    r = data.epaper()
    if not r or r.get("temperature") in (None, ""):
        return None
    try:
        t = dt.datetime.fromisoformat(str(r["last_contact"]).strip())
    except (KeyError, ValueError):
        t = dt.datetime.now(data.TZ)
        t = t.replace(minute=t.minute // 5 * 5)          # bez času kontaktu jeden záznam za 5 minut
    t = t if t.tzinfo else t.replace(tzinfo=data.TZ)
    return int(t.timestamp() // 60), round(float(str(r["temperature"]).replace(",", ".")) * 100)


def git(*a, **k):
    return subprocess.run(["git", *a], capture_output=True, **k)


def main():
    heslo = os.environ.get("TEPLOTA_HESLO", "").strip()
    if not heslo:
        return print("[teplota] heslo není nastavené, nezapisuje se")
    m = mereni()
    if not m:
        return print("[teplota] měření není k dispozici")
    ls = git("ls-remote", "--heads", "origin", VETEV)
    if ls.returncode:
        return print("[teplota] GitHub neodpovídá, zkusí se to příště")
    rows = []
    if ls.stdout.strip():
        # deník existuje: když se nepodaří přečíst, nesmí se přepsat
        if git("fetch", "-q", "origin", f"+{VETEV}:refs/remotes/origin/{VETEV}").returncode:
            return print("[teplota] deník se nestáhl, zkusí se to příště")
        blob = git("show", f"origin/{VETEV}:{SOUBOR}")
        try:
            rows = rozsifruj(blob.stdout, heslo)
        except Exception as e:
            print(f"[teplota] deník nejde otevřít ({type(e).__name__}), nejspíš se změnilo heslo. Nic se nepřepsalo.")
            sys.exit(1)
    if rows and m[0] <= rows[-1][0]:
        return print("[teplota] nové měření zatím není")
    rows.append(m)
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, SOUBOR).write_bytes(zasifruj(rows, heslo))
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(tmp, ".index")), "GIT_WORK_TREE": tmp}
        for k in ("AUTHOR", "COMMITTER"):
            env[f"GIT_{k}_NAME"], env[f"GIT_{k}_EMAIL"] = "teplota", "teplota@users.noreply.github.com"
        env["GIT_DIR"] = git("rev-parse", "--absolute-git-dir", text=True).stdout.strip()
        git("add", "-f", SOUBOR, env=env, cwd=tmp)
        tree = git("write-tree", env=env, text=True).stdout.strip()
        commit = git("commit-tree", tree, "-m", "teplota", env=env, text=True).stdout.strip()
        ok = commit and git("push", "-q", "--force", "origin", f"{commit}:refs/heads/{VETEV}").returncode == 0
    print(f"[teplota] {'zapsáno' if ok else 'zápis se nepovedl'}, záznamů {len(rows)}")


if __name__ == "__main__":
    main()
