#!/usr/bin/env python3
"""Make qubes-builderv2's docker/podman executor copy large *.img files out
sparsely. Stock 'docker cp' writes every zero byte of the template root image
(template-root-size), which needs far more disk than the data it holds.
Usage: patch-qubes-builderv2.py <path-to-qubes-builderv2>   (idempotent)
"""
import pathlib, subprocess, sys
qb = pathlib.Path(sys.argv[1]).resolve()
rel = "qubesbuilder/executors/container.py"
subprocess.run(["git", "-C", str(qb), "checkout", "--", rel], check=True)
p = qb / rel
t = p.read_text()
HELPER = '''

def _sparse_untar(stream, dest_dir):
    """Extract a tar stream, skipping all-zero 1 MiB blocks (edt patch)."""
    import tarfile
    with tarfile.open(fileobj=stream, mode="r|") as tf:
        for m in tf:
            target = os.path.join(dest_dir, m.name)
            if m.isreg():
                f_in = tf.extractfile(m)
                with open(target, "wb") as out:
                    while True:
                        chunk = f_in.read(1 << 20)
                        if not chunk:
                            break
                        if chunk.count(0) == len(chunk):
                            out.seek(len(chunk), 1)
                        else:
                            out.write(chunk)
                    out.truncate(m.size)
                os.chmod(target, m.mode)
            else:
                tf.extract(m, dest_dir, filter="fully_trusted")
'''
anchor = "from qubesbuilder.executors import Executor, ExecutorError\n"
assert anchor in t
t = t.replace(anchor, anchor + HELPER, 1)
OLD = '''                self.log.debug(f"copy-out (cmd): {' '.join(cmd)}")
                subprocess.run(cmd, check=True, capture_output=True)
'''
NEW = '''                self.log.debug(f"copy-out (cmd): {' '.join(cmd)}")
                if src.endswith(".img"):
                    with subprocess.Popen(
                        cmd[:-1] + ["-"],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                    ) as proc:
                        _sparse_untar(proc.stdout, tmp)
                        err = proc.stderr.read()
                        if proc.wait() != 0:
                            raise subprocess.CalledProcessError(
                                proc.returncode, cmd, stderr=err
                            )
                else:
                    subprocess.run(cmd, check=True, capture_output=True)
'''
assert OLD in t, "copy_out block not found"
t = t.replace(OLD, NEW, 1)
p.write_text(t)
print("patched", rel)
