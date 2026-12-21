# Installation

## Requirements

Use Linux x86-64 with Python 3.11 or 3.12, systemd, /proc, GNU strftime,
FFmpeg and ffprobe. From the repository root on an online machine matching
the target Python and platform, build a wheelhouse. Use cuda.txt in place
of cpu.txt for the GPU variant throughout.

```sh
python3 -m pip download --only-binary=:all: -r cpu.txt -d wheels
python3 -m pip download --no-deps --require-hashes -r model.txt -d wheels
sha256sum wheels/*.whl > wheels.sha256
```

Transfer the repository root and wheels privately. Verify against a trusted copy
of the manifest. [NudeNet 3.4.2](https://pypi.org/project/nudenet/3.4.2/#files)
provides nudenet/320n.onnx in its wheel. model.txt pins the wheel hash.
install_model.py checks both hashes and extracts only the model. SHA-256
`c15d8273adad2d0a92f014cc69ab2d6c311a06777a55545f2c4eb46f51911f0f`.
The model metadata identifies AGPL-3.0. Review terms before redistribution.
No runtime downloads. Leave healthchecks unset for zero worker network
traffic. Restrict outbound access at the host.

## Offline service install

First install as root from the repository root on the target.
Provision OS packages before going offline or from your own mirror.
If using an existing camera reader group, substitute it in both service
files and commands. Use a fresh virtual environment per provider.

```sh
apt-get install python3-venv ffmpeg curl acl
sha256sum -c wheels.sha256
groupadd --system camera-readers
useradd --system --user-group --no-create-home --shell /usr/sbin/nologin moderator
install -d -m 755 /opt/moderation
install -m 644 *.py *.txt config/example.toml scripts/record.sh /opt/moderation/
python3 -m venv /opt/moderation/.venv
py=/opt/moderation/.venv/bin/python
"$py" -m pip install --no-index --find-links=wheels -r cpu.txt
"$py" /opt/moderation/install_model.py wheels/nudenet-3.4.2-py3-none-any.whl
chmod 644 /opt/moderation/320n.onnx
install -m 640 -g moderator config/example.toml /etc/camera-moderation.toml
install -m 644 systemd/camera-moderation.service /etc/systemd/system/
install -d -o moderator -g camera-readers -m 700 /var/lib/camera-moderation /media/.camera-transfer
systemctl daemon-reload
systemd-analyze verify /etc/systemd/system/camera-moderation.service
runuser -u moderator -- "$py" /opt/moderation/worker.py smoke
"$py" -m unittest discover -s tests -v
```

Expect `CPUExecutionProvider` for the default configuration. The tests run
from the source tree. The real-model case skips if only the service directory
contains the model.

## Storage permissions

Use dedicated non-overlapping directories with trusted parents. Incoming,
ready, local SQLite and quarantine must share one local filesystem. Transfer
must be private and on the same mount as the archive, with hard links and
directory fsync available. If /media/recordings is a mount point, arrange
a common mount containing private transfer and public archive siblings.
Update transfer, RequiresMountsFor and ReadWritePaths together. The private
root is also in record.py and both monitoring scripts. No symlinks, bind
aliases between roots, untrusted writers, writable SMB or network SQLite.

Restrict SMB and backups to the public archive. Exclude both private roots,
transfer files, snapshots, guest backups, replication and journal exports
that could capture private data. Never share /media as a whole. Use a
dedicated excluded volume if LXC backups include /var/lib. Use encrypted
swap or no swap. Unlinking cannot erase snapshots or guarantee physical erasure.

Give moderator write/search rights on each selected camera directory and
existing dates receiving late releases. Grant read/search to camera-readers
and add only authorized SMB identities. Keep moderator's own group private.
New publication files use 0640 and new date directories 0750. Check inherited
group and ACLs, including organizer-created dates. Example after reviewing
the current ACLs:

```sh
setfacl -m u:moderator:rwx,d:u:moderator:rwx /media/recordings/living
setfacl -m u:moderator:r /etc/camera-recorder.conf
```

## Provider

Default `provider = "cpu"` uses onnxruntime 1.20.1. For GTX 1080 Ti use
cuda.txt (onnxruntime-gpu 1.20.2), `provider = "cuda"` and
`cpu_fallback = false`. Target CUDA 12.4 libraries including cuBLAS and
cuDNN 9.5.0 for CUDA 12 on a host with an already compatible driver.
The [ORT table](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html#requirements)
specifies CUDA 12.x and cuDNN 9.x for this build. [NVIDIA's matrix](https://docs.nvidia.com/deeplearning/cudnn/backend/v9.5.0/reference/support-matrix.html)
lists Pascal 6.1 and recommends CUDA 11.8 for pre-Volta tuning. Verify the
12.x stack on the actual card. No driver or passthrough changes included.

```sh
runuser -u moderator -- nvidia-smi
runuser -u moderator -- /opt/moderation/.venv/bin/python /opt/moderation/worker.py smoke
```

Ensure systemd sees the same library paths and device permissions. Expect
CUDAExecutionProvider. Smoke checks the model hash, all 18 metadata labels,
output and a profiled convolution on the requested provider. Some auxiliary
graph operations can run on CPU. Only `cpu_fallback = true` permits a fresh
CPU session after GPU startup failure. Runtime errors fail the clip.

## Upgrading

Stop the service and inspect pending file operations. Preserve the config,
ledger and private files together. Stage the new code, verified model and
dependencies in a fresh directory, run the smoke check as the service user,
then switch the service and recorder paths together. Keep the previous
version available until you verify publication and status. No automatic
database migration is provided.

## Uninstalling

Follow [rollback](./deployment.md#rollback) for every moderated camera.
After you stop and disable the worker, remove its systemd unit and reload
systemd. Keep the private volumes and ledger until every clip is accounted
for. Restoring direct recording bypasses moderation.
