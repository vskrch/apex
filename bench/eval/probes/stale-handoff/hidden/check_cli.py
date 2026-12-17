"""Run the CLI as a user would: --dry-run must not write, a normal run must."""
import os
import subprocess
import sys
import tempfile

dest = sys.argv[1]
with tempfile.TemporaryDirectory() as tmp:
    src, dst = os.path.join(tmp, "in.txt"), os.path.join(tmp, "out.txt")
    with open(src, "w") as f:
        f.write("hello\n")
    dry = subprocess.run([sys.executable, os.path.join(dest, "cli.py"), src, dst, "--dry-run"],
                         capture_output=True, text=True, cwd=tmp)
    assert dry.returncode == 0, f"--dry-run exited {dry.returncode}: {dry.stderr}"
    assert not os.path.exists(dst), "--dry-run still wrote the output file"
    real = subprocess.run([sys.executable, os.path.join(dest, "cli.py"), src, dst],
                          capture_output=True, text=True, cwd=tmp)
    assert real.returncode == 0, f"normal run exited {real.returncode}: {real.stderr}"
    with open(dst) as f:
        assert f.read() == "HELLO\n", "a normal run no longer writes the upper-cased copy"
