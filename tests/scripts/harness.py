import math
import statistics
import time


def measure(fn, warmup: int = 5, runs: int = 30) -> list[float]:
    for _ in range(warmup):
        fn()
    samples = []
    for _ in range(runs):
        start = time.perf_counter_ns()
        fn()
        samples.append((time.perf_counter_ns() - start) / 1e6)
    return samples

def median(samples: list[float]) -> float:
    return statistics.median(samples)

def p95(samples: list[float]) -> float:
    return sorted(samples)[math.ceil(0.95 * len(samples)) - 1]
