# Capacity test

Run under a private unprivileged account. The benchmark reads its input
without touching the ledger. A single configured camera is repeated four
times. With four configured each uses its own settings. Rounds simulate
synchronized bursts one clip duration apart using measured service times.

```sh
d=$(mktemp -d)
ffmpeg -v error -f lavfi -i testsrc2=size=1920x1080:rate=25 -t 60 -c:v libx264 -preset ultrafast -crf 27 "$d/test.mkv"
/opt/moderation/.venv/bin/python /opt/moderation/benchmark.py /opt/moderation/example.toml "$d/test.mkv" --rounds 2
```

Windows, Ryzen 5 9600X, ORT 1.20.1 CPUExecutionProvider, pinned real model.
1,920 samples across eight H.264 1080p clips took 12.81 seconds, 149.9
sampled fps against 16 required. Mean/max service time 1.60/1.75 seconds,
maximum simulated queue wait 4.73 seconds and ending backlog zero. Decode
and inference used 10.7% of the simulated arrival interval. This excludes
hashing, SQLite and archive I/O. Repeat on assigned cores with actual codecs,
night scenes and concurrent recording. Aim for utilization below 0.75 and
check live queue age over several bursts. GTX, LXC and RTSP remain untested.

The same Windows fixture on an RTX 3090 Ti with ORT 1.20.2 and CPU fallback
disabled reached 181.6 sampled fps in 10.57 seconds for eight clips. Mean
service time was 1.32 seconds with no simulated ending backlog. The smoke
profile confirmed CUDA convolution. Some auxiliary operations ran on CPU.
