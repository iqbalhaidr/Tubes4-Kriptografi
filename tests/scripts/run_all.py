import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CHECKS = ["pytest", *(f"u{i:02d}" for i in range(1, 11)), "accuracy", "simd"]
PERF = ["perf_server", "perf_client", "perf_simd"]


def command(name: str) -> list[str]:
    if name == "pytest":
        return [sys.executable, "-m", "pytest", "tests/scripts", "-q"]
    return [sys.executable, "-m", f"tests.scripts.{name}"]

if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a != "--perf"]
    unknown = set(names) - {*CHECKS, *PERF}
    if unknown:
        sys.exit(f"Langkah tidak dikenal: {', '.join(sorted(unknown))}")
    if not names:
        names = CHECKS + (PERF if "--perf" in sys.argv else [])

    results = []
    for name in names:
        print(f"\n=== {name} ===", flush=True)
        start = time.monotonic()
        code = subprocess.run(command(name), cwd=ROOT).returncode
        results.append((name, code, time.monotonic() - start))

    print("\nRingkasan")
    for name, code, seconds in results:
        print(f"{name:12} {'OK' if code == 0 else 'GAGAL':6} {seconds:6.1f}s")
    sys.exit(any(code for _, code, _ in results))
