"""95% Wilson intervals for the recall / false-positive figures in README.md and ARCHITECTURE.md 11.4.

Shows what a count can and cannot support. Run: python wilson_intervals.py
"""
import math

def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n)
    a = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - a) / d, (c + a) / d

READ_ME = [("phantom", 40, 40), ("mis-cite", 40, 40), ("wrong court/bench", 39, 39),
           ("wrong voice", 34, 34), ("selective quotation", 20, 20),
           ("dead/wounded law", 14, 14), ("wrong pinpoint", 40, 40)]
print("Recall (target >= 95%)")
for name, k, n in READ_ME:
    lo, _ = wilson(k, n); print(f"  {name:20s} {k}/{n}  95% lower bound {lo*100:5.1f}%")
print("False positives (target <= 2%)")
for k, n in [(0, 40), (0, 25)]:
    _, hi = wilson(k, n); print(f"  {k}/{n}  95% upper bound {hi*100:5.1f}%")
print("Sample size needed")
print("  all-correct n for recall lower bound >= 95% :", next(n for n in range(10, 5000) if wilson(n, n)[0] >= .95))
print("  zero-FP n for FP upper bound <= 2%          :", next(n for n in range(10, 5000) if wilson(0, n)[1] <= .02))
