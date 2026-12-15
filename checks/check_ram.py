"""Check complete async task storage for a target ABI, without running its code."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument("--target", default="riscv32imac-unknown-none-elf")
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
env = os.environ.copy()
target_dir = Path(env.get("CARGO_TARGET_DIR", str(root / "target"))).resolve()
env["CARGO_TARGET_DIR"] = str(target_dir)
with tempfile.TemporaryDirectory(prefix="gtfs-ram-probe-") as tmpdir:
    ir_file = Path(tmpdir) / "gtfs_ram_probe.ll"
    subprocess.run([
        "cargo", "rustc", "--manifest-path", str(root / "checks/ram/Cargo.toml"),
        "--locked", "--offline", "--release", "--target", args.target,
        "--", f"--emit=llvm-ir={ir_file}",
    ], check=True, env=env)
    ir = ir_file.read_text()

def constant(name):
    match = re.search(r"^define[^\n]*" + name + r"[^\n]*\n(.*?)^}", ir, re.M | re.S)
    if not match:
        raise RuntimeError(f"missing {name} in emitted LLVM IR")
    result = re.search(r"ret i(?:32|64) (\d+)", match[1])
    if not result:
        raise RuntimeError(f"compiler did not fold {name} to a constant")
    return int(result[1])

reserve = constant("reserves_bytes")
rows = []
for capacity in [1024, 2048, 4096]:
    task = constant(f"task_state_bytes_{capacity}")
    total = task + reserve
    rows.append(dict(trips=capacity, task_bytes=task, reserves_bytes=reserve, total_bytes=total, fits_400000=total <= 400_000))
display_task = constant("display_task_bytes")
display_reserves = constant("display_reserves_bytes")
display = dict(task_bytes=display_task, reserves_bytes=display_reserves,
               departure_cache_bytes=constant("display_departure_cache_bytes"),
               total_bytes=display_task + display_reserves,
               fits_400000=display_task + display_reserves <= 400_000)
print(json.dumps(dict(target=args.target, profiles=rows, display=display), indent=2))
if not rows[1]["fits_400000"]:
    raise SystemExit("2048-trip embedded profile exceeds the 400,000-byte budget")
if not display['fits_400000']:
    raise SystemExit("display query and firmware reserves exceed the 400,000-byte budget")
