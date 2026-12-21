import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import tomllib

import detect
import worker

LABEL = "BUTTOCKS_EXPOSED"
NAME = "living_2026-01-31_23-59-59.mkv"


def fake(*hits):
    sequence = iter(hits)

    def detector(frame):
        s = dict.fromkeys(detect.LABELS, 0)
        s.update(next(sequence, {}))
        return s

    return detector


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "test.mkv"
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "testsrc2=size=320x180:rate=20",
                    "-t",
                    "2",
                    "-c:v",
                    "mpeg4",
                    str(p),
                ],
                check=True,
            )
            cls.clip = p.read_bytes()

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        d = Path(t.name).resolve()
        self.c = tomllib.loads(
            (Path(__file__).resolve().parents[1] / "config/example.toml").read_text()
        )
        for k in ("private", "archive", "transfer"):
            self.c[k] = d / k
            self.c[k].mkdir()
        self.src = d / "private" / "ready" / "living" / NAME
        self.dest = d / "archive" / "living" / "2026-01-31" / NAME
        self.q = d / "private" / "quarantine" / "living" / NAME
        (d / "archive" / "living").mkdir()
        self.src.parent.mkdir(parents=True)
        self.src.write_bytes(self.clip)
        self.w = self.open_worker()

    def open_worker(self):
        w = worker.Worker(self.c)
        self.addCleanup(w.db.close)
        w.discover()
        return w

    def run_job(self, det):
        self.w.process(1, det)
        return self.w.job(1)["state"]

    def test_midnight_and_duplicate(self):
        self.w.discover()
        self.assertEqual(self.w.status()["queue"], 1)
        self.assertEqual(self.run_job(fake({"MALE_BREAST_EXPOSED": 0.99})), "published")
        self.assertEqual(self.dest.read_bytes(), self.clip)
        self.assertFalse(self.src.exists())

    def test_review(self):
        self.assertEqual(
            self.run_job(fake({LABEL: 0.8}, {}, {LABEL: 0.81})), "quarantined"
        )
        self.c["mode"] = "auto-delete"
        w = self.open_worker()
        self.assertTrue(self.q.exists())
        w.process(1, None, "release")
        self.assertEqual(self.dest.read_bytes(), self.clip)

    def test_manual_delete(self):
        self.run_job(fake({LABEL: 0.99}))
        self.w.process(1, None, "delete")
        self.assertFalse(self.q.exists())
        self.assertEqual(self.w.job(1)["state"], "deleted")

    def test_auto(self):
        self.c["mode"] = "auto-delete"
        self.assertEqual(self.run_job(fake({LABEL: 0.98})), "deleted")
        self.assertFalse(any(p.exists() for p in (self.src, self.q, self.dest)))

    def test_temporal(self):
        self.assertEqual(
            self.run_job(fake({LABEL: 0.8}, {LABEL: 0.8}, {"ANUS_EXPOSED": 0.85})),
            "published",
        )

    @unittest.skipUnless(Path("/proc/self/fd").is_dir(), "requires Linux")
    def test_explicit_close(self):
        import sys

        import record

        folder = self.src.parents[2] / "incoming"
        folder.mkdir()
        script = """import time
with open("1712345678.mkv","wb") as f:
    print(f.name,flush=True)
    time.sleep(.2)
    f.write(b"closed")
with open("1712345679.mkv","wb"):
    time.sleep(.1)
"""
        with subprocess.Popen(
            [sys.executable, "-c", script],
            cwd=folder,
            text=True,
            stdout=subprocess.PIPE,
        ) as proc:
            record.handoff(proc, folder, self.src.parent, "living")
        self.assertEqual(
            next(self.src.parent.glob("living_2024*.mkv")).read_bytes(), b"closed"
        )
        self.assertTrue((folder / "1712345679.mkv").exists())

    @unittest.skipUnless(Path("/proc/self/fd").is_dir(), "requires Linux")
    def test_segment_muxer(self):
        import record

        folder = self.src.parents[2] / "incoming"
        folder.mkdir()
        cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(self.src),
            "-c",
            "copy",
            "-f",
            "segment",
            "-segment_time",
            "60",
            "-segment_atclocktime",
            "1",
            "-reset_timestamps",
            "1",
            "-strftime",
            "1",
            "-segment_format",
            "matroska",
            "-segment_list_type",
            "flat",
            "-segment_list",
            "pipe:1",
            str(folder / "%s.mkv"),
        ]
        with subprocess.Popen(cmd, text=True, stdout=subprocess.PIPE) as proc:
            record.handoff(proc, folder, self.src.parent, "living")
            self.assertEqual(proc.wait(), 0)
        self.w.discover()
        self.assertEqual(self.w.status()["queue"], 2)
        self.w.process(2, fake())
        self.assertEqual(self.w.job(2)["state"], "published")

    def test_monitor(self):
        import time

        self.w.db.execute("INSERT INTO pulse VALUES(1,'CPU',?)", (time.time(),))
        self.w.update(1, created=time.time() - 300)
        self.assertFalse(self.w.status()["healthy"])
        self.w.update(1, state="published")
        self.assertEqual(self.w.status()["queue"], 0)
        self.w.db.execute("UPDATE pulse SET ts=0")
        self.assertIsNone(self.w.status()["provider"])

    def test_replaced_quarantine(self):
        self.run_job(fake({LABEL: 0.99}))
        self.q.write_bytes(b"different")
        self.w.process(1, None, "delete")
        self.assertTrue(self.q.exists())
        self.assertEqual(self.w.job(1)["state"], "pending")

    def test_incoming(self):
        p = self.src.parents[2] / "incoming"
        p.mkdir()
        with (p / NAME).open("wb") as f:
            f.write(self.clip)
            self.w.discover()
            self.assertEqual(self.w.status()["queue"], 1)
        self.w.discover()
        self.assertTrue((p / NAME).exists())

    def test_unexpected_eof(self):
        import json

        real = subprocess.run

        def probe(*args, **kwargs):
            result = real(*args, **kwargs)
            info = json.loads(result.stdout)
            info["format"]["duration"] = "12"
            info["streams"][0].pop("tags", None)
            result.stdout = json.dumps(info)
            return result

        with patch.object(subprocess, "run", probe):
            self.assertEqual(self.run_job(fake()), "pending")
        self.assertIn("incomplete scan", self.w.job(1)["error"])
        self.assertTrue(self.src.exists())

    def test_decode(self):
        self.src.write_bytes(self.clip[: len(self.clip) // 2])
        self.w.update(1, identity=worker.identity(self.src))
        self.c["mode"] = "auto-delete"
        self.assertEqual(self.run_job(fake({LABEL: 0.99})), "pending")
        self.assertTrue(self.src.exists())
        self.assertIsNone(self.w.job(1)["action"])

    def test_late_failure(self):
        self.c["mode"] = "auto-delete"
        for _ in range(3):
            self.run_job(fake({LABEL: 0.99}, {LABEL: float("nan")}))
        self.assertEqual(self.w.status()["failed"], 1)
        self.assertTrue(self.src.exists())
        self.assertFalse(self.dest.exists())

    def test_exception(self):
        def broken(frame):
            raise RuntimeError("inference")

        self.assertEqual(self.run_job(broken), "pending")
        self.assertEqual(self.w.job(1)["error"], "inference")
        with self.assertRaises(ValueError):
            detect.scores(np.zeros((1, 22, 2100), dtype="float32"))

    def test_restart_after_unlink(self):
        self.c["mode"] = "auto-delete"
        with patch.object(worker, "sync", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.run_job(fake({LABEL: 0.99}))
        self.assertFalse(self.src.exists())
        w = self.open_worker()
        w.process(1, None)
        self.assertEqual(w.job(1)["state"], "deleted")

    def test_restart_after_link(self):
        with patch.object(worker, "sync", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.run_job(fake())
        self.assertTrue(self.src.samefile(self.dest))
        w = self.open_worker()
        w.process(1, None)
        self.assertEqual(w.job(1)["state"], "published")

    def test_collision(self):
        self.dest.parent.mkdir(parents=True)
        self.dest.write_bytes(b"existing")
        self.assertEqual(self.run_job(fake()), "pending")
        self.assertEqual(self.dest.read_bytes(), b"existing")
        self.assertTrue(self.src.exists())

    def test_lock(self):
        self.w.lock()
        self.addCleanup(self.w.mutex.close)
        w = self.open_worker()
        with self.assertRaises(sqlite3.OperationalError):
            w.lock()
        w.mutex.close()

    def test_paths(self):
        with self.assertRaises(ValueError):
            worker.validate("living", "../" + NAME)
        target = self.src.parents[3] / "other"
        self.src.rename(target)
        try:
            self.src.symlink_to(target)
        except OSError:
            self.skipTest("symlinks unavailable")
        self.c["mode"] = "auto-delete"
        self.assertEqual(self.run_job(fake({LABEL: 0.99})), "pending")
        self.assertTrue(target.exists())

    @unittest.skipUnless(Path("/dev/shm").is_dir(), "needs second filesystem")
    def test_copy(self):
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            for k in ("archive", "transfer"):
                self.c[k] = Path(d) / k
                self.c[k].mkdir()
            (self.c["archive"] / "living").mkdir()
            w = self.open_worker()
            w.process(1, fake())
            self.assertEqual(
                (self.c["archive"] / "living" / "2026-01-31" / NAME).read_bytes(),
                self.clip,
            )
            self.assertFalse(self.src.exists())

    @unittest.skipUnless(detect.MODEL.exists(), "install weights first")
    def test_real(self):
        self.assertEqual(self.run_job(detect.Detector(self.c)), "published")


if __name__ == "__main__":
    unittest.main()
