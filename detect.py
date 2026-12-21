import ast
import hashlib
import json
import logging
import math
import subprocess
import tempfile
import threading
from pathlib import Path

import numpy as np

SHA = "c15d8273adad2d0a92f014cc69ab2d6c311a06777a55545f2c4eb46f51911f0f"
MODEL = Path(__file__).with_name("320n.onnx")
LABELS = """FEMALE_GENITALIA_COVERED FACE_FEMALE BUTTOCKS_EXPOSED FEMALE_BREAST_EXPOSED
FEMALE_GENITALIA_EXPOSED MALE_BREAST_EXPOSED ANUS_EXPOSED FEET_EXPOSED BELLY_COVERED
FEET_COVERED ARMPITS_COVERED ARMPITS_EXPOSED FACE_MALE
BELLY_EXPOSED MALE_GENITALIA_EXPOSED ANUS_COVERED FEMALE_BREAST_COVERED BUTTOCKS_COVERED""".split()


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def scores(out):
    check(
        out.shape == (1, 22, 2100)
        and out.dtype == np.float32
        and np.isfinite(out).all(),
        "bad model tensor",
    )
    boxes = out[0, :4]
    p = out[0, 4:]
    check(
        (boxes[2:] > 0).all()
        and np.abs(boxes).max() < 2000
        and p.min() >= 0
        and p.max() <= 1,
        "invalid boxes or confidence",
    )
    return dict(zip(LABELS, map(float, p.max(axis=1))))


class Detector:
    def __init__(self, c):
        import onnxruntime as ort

        model = MODEL.read_bytes()
        check(hashlib.sha256(model).hexdigest() == SHA, "wrong model hash")
        want = {"cpu": "CPUExecutionProvider", "cuda": "CUDAExecutionProvider"}[
            c["provider"]
        ]
        try:
            self.start(ort, model, want)
        except Exception:
            if want == "CPUExecutionProvider" or c["cpu_fallback"] is not True:
                raise
            logging.exception("CUDA unavailable, using CPU")
            self.start(ort, model, "CPUExecutionProvider")

    def start(self, ort, model, want):
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 3
        with tempfile.TemporaryDirectory() as d:
            opts.enable_profiling = True
            opts.profile_file_prefix = str(Path(d) / "smoke")
            session = ort.InferenceSession(model, opts, providers=[want])
            session.disable_fallback()
            check(session.get_providers()[0] == want, "provider unavailable")
            check(
                ast.literal_eval(session.get_modelmeta().custom_metadata_map["names"])
                == dict(enumerate(LABELS)),
                "wrong labels",
            )
            self.session = session
            self.name = session.get_inputs()[0].name
            self(bytes(320 * 320 * 3))
            events = json.loads(Path(session.end_profiling()).read_bytes())
            check(
                any(
                    e.get("args", {}).get("provider") == want
                    and "Conv" in e["args"].get("op_name", "")
                    for e in events
                ),
                "no convolution on requested provider",
            )
            self.provider = want

    def __call__(self, frame):
        x = (
            np.frombuffer(frame, np.uint8)
            .reshape(320, 320, 3)
            .transpose(2, 0, 1)[None]
            .astype(np.float32)
            / 255
        )
        (out,) = self.session.run(None, {self.name: x})
        return scores(out)


def policy(c, cam):
    override = c["cameras"][cam]
    fps = override.get("fps", c["fps"])
    thresholds = c["thresholds"] | override.get("thresholds", {})
    check(
        type(fps) is int
        and 1 <= fps <= 30
        and thresholds
        and thresholds.keys() <= set(LABELS),
        "invalid fps or labels",
    )
    check(
        all(0 < t <= c["high"] <= 1 for t in thresholds.values())
        and 0 < c["gap"] <= 60
        and type(c["hits"]) is int
        and c["hits"] >= 2,
        "invalid decision policy",
    )
    return fps, thresholds


def scan(path, det, c, cam):
    fps, thresholds = policy(c, cam)
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-f",
            "matroska",
            "-select_streams",
            "v:0",
            "-show_entries",
            "format=duration:stream=start_time:stream_tags=DURATION",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        timeout=20,
        check=True,
    )
    check(not probe.stderr, "probe errors")
    info = json.loads(probe.stdout)
    stream = info["streams"][0]
    end = float(info["format"]["duration"])
    if tag := stream.get("tags", {}).get("DURATION"):
        h, m, s = map(float, tag.split(":"))
        video_end = h * 3600 + m * 60 + s
        check(abs(end - video_end) < 1, "inconsistent video duration")
        end = video_end
    duration = end - float(stream["start_time"])
    check(0 < duration <= 180, "invalid duration")
    vf = f"setpts=PTS-STARTPTS,fps={fps}:round=up,scale=320:320:force_original_aspect_ratio=decrease,pad=320:320:0:0"
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-err_detect",
        "explode",
        "-protocol_whitelist",
        "file",
        "-f",
        "matroska",
        "-threads",
        "2",
        "-i",
        str(path),
        "-map",
        "0:v:0",
        "-filter_threads",
        "1",
        "-vf",
        vf,
        "-pix_fmt",
        "rgb24",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    n = 0
    hits = {}
    result = (None, None)
    size = 320 * 320 * 3
    with (
        tempfile.TemporaryFile() as errors,
        subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errors) as proc,
    ):
        # Bound a blocked read even if the decoder never exits.
        timer = threading.Timer(150, proc.kill)
        timer.start()
        try:
            while frame := proc.stdout.read(size):
                check(
                    len(frame) == size and n < 181 * fps, "incomplete or excess frames"
                )
                values = det(frame)
                for label, t in thresholds.items():
                    s = values[label]
                    check(0 <= s <= 1, "invalid score")
                    if s < t:
                        continue
                    count, last, peak = hits.get(label, (0, -math.inf, 0))
                    if n / fps - last >= c["gap"]:
                        count, last = count + 1, n / fps
                    peak = max(peak, s)
                    hits[label] = (count, last, peak)
                    if (s >= c["high"] or count >= c["hits"]) and peak > (
                        result[1] or 0
                    ):
                        result = (label, peak)
                n += 1
            check(proc.wait(timeout=10) == 0 and errors.tell() == 0, "decode error")
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
    check(
        n >= 1
        and math.ceil(duration * fps - 0.001) <= n <= math.ceil(duration * fps) + 1,
        f"incomplete scan {n} frames for {duration}s",
    )
    return *result, n, duration
