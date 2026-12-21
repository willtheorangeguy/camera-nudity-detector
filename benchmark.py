import argparse
import json
import platform
import statistics
import time

import tomllib

from detect import Detector, scan


def main():
    p = argparse.ArgumentParser()
    p.add_argument("config")
    p.add_argument("clip")
    p.add_argument("--rounds", type=int, default=1)
    a = p.parse_args()
    with open(a.config, "rb") as f:
        c = tomllib.load(f)
    detector = Detector(c)
    cameras = list(c["cameras"])
    if len(cameras) == 1:
        cameras *= 4
    start = time.perf_counter()

    def elapsed():
        return time.perf_counter() - start

    latencies = []
    wait = []
    frames = 0
    period = 0
    for i in range(a.rounds):
        for cam in cameras:
            now = elapsed()
            wait.append(max(0, now - i * period))
            _, _, n, period = scan(a.clip, detector, c, cam)
            frames += n
            latencies.append(elapsed() - now)
    total = elapsed()
    print(
        json.dumps(
            dict(
                provider=detector.provider,
                host=platform.processor(),
                clips=len(wait),
                frames=frames,
                seconds=total,
                sampled_fps=frames / total,
                required_fps=frames / (period * a.rounds),
                mean_latency_s=statistics.mean(latencies),
                max_latency_s=max(latencies),
                max_simulated_queue_wait_s=max(wait),
                ending_backlog_s=max(0, total - period * a.rounds),
                utilization=total / (a.rounds * period),
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
