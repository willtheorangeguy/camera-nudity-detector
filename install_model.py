"""Extract only the pinned model, without executing NudeNet package code."""

import hashlib
import sys
import zipfile
from pathlib import Path

from detect import MODEL, SHA, check


def install(path):
    wheel_sha = (
        Path(__file__).with_name("model.txt").read_text().strip().split("sha256:")[1]
    )
    with path.open("rb") as f:
        check(
            hashlib.file_digest(f, "sha256").hexdigest() == wheel_sha,
            "wrong wheel hash",
        )
        with zipfile.ZipFile(f) as package:
            model = package.read("nudenet/320n.onnx")
    check(hashlib.sha256(model).hexdigest() == SHA, "wrong model hash")
    with MODEL.open("xb") as output:
        output.write(model)
    print(SHA, MODEL)


if __name__ == "__main__":
    install(Path(sys.argv[1]))
