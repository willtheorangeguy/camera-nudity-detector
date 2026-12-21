import argparse
import hashlib
import json
import logging
import os
import re
import shutil
import sqlite3
import stat
import subprocess
import time
from datetime import datetime
from pathlib import Path

import tomllib

from detect import Detector, check, policy, scan


def directory(p, create=False):
    check(p.is_absolute() and ".." not in p.parts, "unsafe directory")
    for part in [*reversed(p.parents), p]:
        if create:
            part.mkdir(exist_ok=True)
        check(
            stat.S_ISDIR(part.lstat().st_mode)
            and not (os.name == "nt" and part.is_junction()),
            "unsafe directory",
        )
    return p


def regular(p):
    directory(p.parent)
    s = p.lstat()
    check(stat.S_ISREG(s.st_mode), "unsafe file")
    return s


def exists(p):
    try:
        regular(p)
    except FileNotFoundError:
        return False
    return True


def digest(p):
    regular(p)
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def identity(p):
    s = regular(p)
    return f"{s.st_dev}:{s.st_ino}:{s.st_size}:{s.st_mtime_ns}"


def sync(p):
    if os.name == "posix":
        fd = os.open(p, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def validate(cam, name):
    check(re.fullmatch("[a-zA-Z0-9_-]+", cam), "bad camera")
    match = re.fullmatch(
        re.escape(cam) + r"_(\d{4}-\d\d-\d\d_\d\d-\d\d-\d\d)(?:_[a-f0-9]{32})?\.mkv",
        name,
    )
    check(match, "bad filename")
    return datetime.strptime(match[1], "%Y-%m-%d_%H-%M-%S").date().isoformat()


class Worker:
    def __init__(self, c):
        self.c = c
        check(
            c["mode"] in ("review", "auto-delete") and c["cameras"],
            "invalid mode or cameras",
        )
        for cam in c["cameras"]:
            validate(cam, cam + "_2026-01-01_00-00-00.mkv")
            policy(c, cam)
        self.root, self.archive, self.transfer = roots = [
            directory(Path(c[k])) for k in ("private", "archive", "transfer")
        ]
        check(
            all(
                a != b and a not in b.parents
                for a in roots
                for b in roots
                if a is not b
            ),
            "overlapping roots",
        )
        check(
            self.transfer.stat().st_dev == self.archive.stat().st_dev,
            "wrong transfer filesystem",
        )
        for name in ("ledger.db", "mutex.db"):
            exists(self.root / name)
        self.db = sqlite3.connect(self.root / "ledger.db", isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS jobs(
        id INTEGER PRIMARY KEY,cam TEXT,name TEXT,identity TEXT,created REAL,
        state TEXT DEFAULT 'pending',attempts INTEGER DEFAULT 0,due REAL DEFAULT 0,
        linked INTEGER DEFAULT 0, action TEXT,source TEXT DEFAULT 'ready',sha TEXT,label TEXT,score REAL,
        error TEXT,elapsed REAL, UNIQUE(cam,name));
        CREATE INDEX IF NOT EXISTS queue ON jobs(state,created,id);
        CREATE TABLE IF NOT EXISTS pulse(id INTEGER PRIMARY KEY,provider TEXT,ts REAL);
        """)

    def lock(self):
        self.mutex = sqlite3.connect(self.root / "mutex.db", timeout=0)
        self.mutex.execute("BEGIN EXCLUSIVE")

    def discover(self):
        for cam in self.c["cameras"]:
            folder = directory(self.root / "ready" / cam, True)
            for p in folder.iterdir():
                if p.suffix != ".mkv":
                    continue
                try:
                    validate(cam, p.name)
                    key = identity(p)
                    self.db.execute(
                        "INSERT OR IGNORE INTO jobs(cam,name,identity,created) VALUES(?,?,?,?)",
                        (cam, p.name, key, min(time.time(), p.stat().st_mtime)),
                    )
                    j = self.db.execute(
                        "SELECT * FROM jobs WHERE cam=? AND name=?", (cam, p.name)
                    ).fetchone()
                    check(
                        j["identity"] == key and j["state"] in ("pending", "failed"),
                        "duplicate filename",
                    )
                except Exception as e:
                    logging.error("rejected %r %s", p.name, e)
                    self.db.execute(
                        "INSERT OR IGNORE INTO jobs(cam,name,created,state,error) VALUES(?,?,?,'failed',?)",
                        (cam, p.name, time.time(), str(e)),
                    )

    def job(self, i):
        return self.db.execute("SELECT * FROM jobs WHERE id=?", (i,)).fetchone()

    def update(self, i, **fields):
        cols = ",".join(f"{k}=?" for k in fields)
        self.db.execute(f"UPDATE jobs SET {cols} WHERE id=?", (*fields.values(), i))

    def path(self, j):
        validate(j["cam"], j["name"])
        check(j["source"] in ("ready", "quarantine"), "bad source")
        return directory(self.root / j["source"] / j["cam"]) / j["name"]

    def finish(self, j):
        src = self.path(j)
        action = j["action"]
        check(action in ("publish", "quarantine", "delete"), "bad action")
        present = exists(src)
        if present:
            check(
                identity(src) == j["identity"] and digest(src) == j["sha"],
                "source changed",
            )
        temp = None
        # Intent was committed before any filesystem change. Keep the original
        # name until the destination is durable and recorded in the ledger.
        if action != "delete":
            destdir = (
                self.archive / j["cam"] / validate(j["cam"], j["name"])
                if action == "publish"
                else self.root / "quarantine" / j["cam"]
            )
            if action == "publish" and not destdir.exists():
                directory(destdir.parent)
                try:
                    destdir.mkdir()
                except FileExistsError:
                    pass
                else:
                    destdir.chmod(0o750)
            dest = directory(destdir, True) / j["name"]
            link = src
            if destdir.stat().st_dev != src.parent.stat().st_dev:
                check(action == "publish", "quarantine must share private filesystem")
                temp = link = directory(self.transfer) / (
                    j["name"] + "." + j["sha"] + ".part"
                )
            if not j["linked"]:
                check(present, "source missing")
                if temp and not exists(dest):
                    if exists(temp):
                        check(regular(temp).st_nlink == 1, "shared temporary file")
                        temp.unlink()
                    with src.open("rb") as f, temp.open("xb") as out:
                        shutil.copyfileobj(f, out)
                        out.flush()
                        os.fsync(out.fileno())
                    shutil.copystat(src, temp)
                    check(digest(temp) == j["sha"], "copy mismatch")
                    sync(temp.parent)
                if action == "publish" and not exists(dest):
                    link.chmod(0o640)
                if not exists(dest):
                    os.link(link, dest, follow_symlinks=False)
                check(exists(link) and link.samefile(dest), "archive collision")
                sync(destdir)
                self.update(j["id"], linked=1)
            check(digest(dest) == j["sha"], "destination changed")
            if temp and exists(temp):
                check(temp.samefile(dest), "wrong temporary file")
                temp.unlink()
        if present:
            check(identity(src) == j["identity"], "source replaced")
            src.unlink()
            sync(src.parent)
        self.update(
            j["id"],
            state={
                "publish": "published",
                "delete": "deleted",
                "quarantine": "quarantined",
            }[action],
            error=None,
        )

    def process(self, i, det, manual=None):
        j = self.job(i)
        check(
            j and j["state"] == ("quarantined" if manual else "pending"),
            "job not eligible",
        )
        start = time.monotonic()
        try:
            if manual:
                check(manual in ("release", "delete"), "bad operation")
                self.update(
                    i,
                    action="publish" if manual == "release" else "delete",
                    source="quarantine",
                    state="pending",
                    attempts=0,
                    linked=0,
                    due=0,
                )
            elif not j["action"]:
                p = self.path(j)
                check(
                    identity(p) == j["identity"] and regular(p).st_nlink == 1,
                    "unexpected source",
                )
                # Bound repeated native crashes or service interruptions too.
                self.update(i, attempts=j["attempts"] + 1, error="scan interrupted")
                sha = digest(p)
                label, score, _, _ = scan(p, det, self.c, j["cam"])
                action = (
                    "publish"
                    if not label
                    else ("delete" if self.c["mode"] == "auto-delete" else "quarantine")
                )
                self.update(
                    i,
                    action=action,
                    sha=sha,
                    label=label,
                    score=score,
                    attempts=0,
                    error=None,
                )
            self.finish(self.job(i))
        except Exception as exc:
            tries = 1 if manual else j["attempts"] + 1
            self.update(
                i,
                state="failed" if tries >= 3 else "pending",
                attempts=tries,
                due=time.time() + 10 * tries,
                error=str(exc),
            )
        self.update(i, elapsed=time.monotonic() - start)
        logging.info(json.dumps(dict(self.job(i))))

    def status(self):
        now = time.time()
        row = self.db.execute(
            "SELECT count(*),min(created) FROM jobs WHERE state='pending'"
        ).fetchone()
        failed = self.db.execute(
            "SELECT count(*) FROM jobs WHERE state='failed'"
        ).fetchone()[0]
        pulse = self.db.execute("SELECT * FROM pulse").fetchone()
        age = max(0, now - (row[1] or now))
        free = shutil.disk_usage(self.root).free
        stale = not pulse or now - pulse["ts"] > 180
        return dict(
            queue=row[0],
            oldest_s=round(age),
            failed=failed,
            free_bytes=free,
            provider=pulse["provider"] if not stale else None,
            last_progress=pulse["ts"] if pulse else None,
            healthy=not stale
            and not failed
            and age < 240
            and row[0] < 16
            and free > 2**30,
        )

    def run(self, det):
        self.db.execute(
            "UPDATE jobs SET state='failed' WHERE state='pending' AND attempts>=3 AND action IS NULL"
        )
        ping = rescan = 0
        while True:
            if time.monotonic() >= rescan:
                self.discover()
                rescan = time.monotonic() + 5
            self.db.execute(
                "INSERT OR REPLACE INTO pulse VALUES(1,?,?)",
                (det.provider, time.time()),
            )
            if time.time() >= ping:
                status = self.status()
                logging.info(json.dumps(status))
                url = self.c.get("healthchecks")
                if url:
                    subprocess.run(
                        [
                            "curl",
                            "-fs",
                            "-m",
                            "5",
                            "-o",
                            os.devnull,
                            url.rstrip("/") + ("" if status["healthy"] else "/fail"),
                        ]
                    )
                ping = time.time() + 60
            row = self.db.execute(
                "SELECT id FROM jobs WHERE state='pending' AND due<=? ORDER BY created,id LIMIT 1",
                (time.time(),),
            ).fetchone()
            if row:
                self.process(row[0], det)
            else:
                time.sleep(3)


def main():
    os.umask(0o077)
    logging.basicConfig(level=logging.INFO)
    p = argparse.ArgumentParser()
    p.add_argument(
        "command",
        choices=[
            "run",
            "smoke",
            "status",
            "list",
            "failures",
            "release",
            "delete",
            "retry",
        ],
    )
    p.add_argument("id", nargs="?", type=int)
    p.add_argument("--config", default="/etc/camera-moderation.toml")
    a = p.parse_args()
    with open(a.config, "rb") as f:
        c = tomllib.load(f)
    cmd = a.command
    if cmd == "smoke":
        print(Detector(c).provider)
        return
    w = Worker(c)
    if cmd == "status":
        print(json.dumps(w.status()))
        return
    if cmd in ("list", "failures"):
        for j in w.db.execute(
            "SELECT * FROM jobs WHERE state=?",
            ("failed" if cmd == "failures" else "quarantined",),
        ):
            print(json.dumps(dict(j)))
        return
    w.lock()
    if cmd == "run":
        w.run(Detector(c))
    elif cmd == "retry":
        check(w.job(a.id)["state"] == "failed", "not failed")
        w.update(a.id, state="pending", attempts=0, due=0)
    else:
        w.process(a.id, None, cmd)
        check(
            w.job(a.id)["state"] in ("published", "deleted"),
            "operation pending, inspect ledger",
        )


if __name__ == "__main__":
    main()
