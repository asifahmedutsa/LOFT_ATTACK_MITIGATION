"""Builds the full FEVER architecture in the plain style of docs/build_fever_figs.py:
  docs/fever_architecture_full.{png,pdf}  detection and mitigation in each controller, and federated
                                          training of the shared detector with secure aggregation
Values match results/v21/exported/ens_config_sa8.json, loftbench/defenses.py (EvictBlock),
loftbench/features.py and fl/fever_secagg.py.

    ~/.venvs/loft/bin/python docs/build_fever_arch_full.py
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402

plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 9})
K, GREY = "#000000", "#9a9a9a"


def rect(ax, cx, cy, w, h, title, body=""):
    """A box with a bold title and, below it, plain text."""
    ax.add_patch(Rectangle((cx - w / 2, cy - h / 2), w, h, fc="white", ec=K, lw=0.9))
    n = body.count("\n") + 1 if body else 0
    top = cy + 0.95 * n                  # title and body centred together, 1.9 units per line
    ax.text(cx, top, title, ha="center", va="center", fontsize=9, weight="bold")
    if body:
        ax.text(cx, top - 1.9, body, ha="center", va="top", fontsize=9, linespacing=1.25)


def arrow(ax, x0, y0, x1, y1):
    ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                arrowprops=dict(arrowstyle="-|>", color=K, lw=1.0, mutation_scale=10, shrinkA=0, shrinkB=0))


def path(ax, pts):
    """Polyline with an arrowhead on its last segment."""
    xs, ys = zip(*pts)
    ax.plot(xs[:-1], ys[:-1], color=K, lw=1.0)
    arrow(ax, xs[-2], ys[-2], xs[-1], ys[-1])


def label(ax, x, y, text, fs=8.5, ha="center"):
    ax.text(x, y, text, ha=ha, va="center", fontsize=fs, style="italic")


def module(ax, x0, y0, w, h, title):
    ax.add_patch(FancyBboxPatch((x0, y0), w, h, boxstyle="round,pad=0,rounding_size=1.4", fc="none", ec=GREY,
                                lw=1.2, ls=(0, (5, 3))))
    ax.text(x0 + w / 2, y0 + 2.4, title, ha="center", va="center", fontsize=11, weight="bold")


fig = plt.figure(figsize=(10, 11))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 100)
ax.set_ylim(0, 110)
ax.axis("off")

# ---- data plane
ax.add_patch(FancyBboxPatch((3, 101.5), 94, 6, boxstyle="round,pad=0,rounding_size=1.2", fc="white", ec=K, lw=1.0))
ax.text(50, 105.3, "SDN Switches", ha="center", va="center", fontsize=12, weight="bold")
ax.text(50, 102.9, "flow tables of 3,500 entries; controllers C1, C2 and C3 each manage their own domain",
        ha="center", va="center", fontsize=8.5)

# ---- detection (every controller)
module(ax, 3, 51, 45, 47, "Attack Detection (every controller)")
cx = 25.5
rect(ax, cx, 92, 34, 5.5, "Flow Statistics Polling (1 s)")
rect(ax, cx, 83, 34, 5.5, "Table Occupancy ≥ ρ (70 %)")
rect(ax, cx, 72, 38, 9.5, "Feature Extraction", "17 features per entry: 11 flow, 3 source host,\n"
     "3 table; re-scored only when counters change")
rect(ax, cx, 60, 34, 7, "Federated Scoring", "flag entry if score ≥ τ")
arrow(ax, cx, 101.5, cx, 94.75)
arrow(ax, cx, 89.25, cx, 85.75)
arrow(ax, cx, 80.25, cx, 76.75)
arrow(ax, cx, 67.25, cx, 63.5)

# ---- mitigation (every controller)
module(ax, 52, 51, 45, 47, "Attack Mitigation (every controller)")
mx = 74.5
rect(ax, mx, 60, 34, 5.5, "Flow Rule Eviction", "of flagged entries")
rect(ax, 63.5, 74, 20, 12, "Host Blocking (A)", "evictions in 10 s ≥ 50,\n≥ 3 × median host,\n"
     "≥ 20 % of its entries")
rect(ax, 85.5, 74, 20, 12, "Volume Blocking (B)", "occupancy ≥ 90 %,\nhost holds > X entries\n"
     "and ≥ 3 × median host")
rect(ax, mx, 90, 34, 6.5, "Permanent Drop Rule", "at the host's ingress switch")
arrow(ax, 42.5, 60, 57.5, 60)
ax.text(50, 62.4, "score ≥ τ", ha="center", va="center", fontsize=8.5, style="italic",
        bbox=dict(fc="white", ec="none", pad=0.3))
arrow(ax, 63.5, 62.75, 63.5, 68)
arrow(ax, 85.5, 62.75, 85.5, 68)
arrow(ax, 63.5, 80, 63.5, 86.75)
arrow(ax, 85.5, 80, 85.5, 86.75)
arrow(ax, mx, 93.25, mx, 101.5)

# ---- federated training with secure aggregation
module(ax, 3, 2, 94, 45, "Federated Training with Secure Aggregation")
ctrl = [(13, "C1"), (33, "C2"), (53, "C3")]
for x, c in ctrl:
    rect(ax, x, 36, 17, 8, f"Controller {c}", f"local training rows\n(own domain, labelled)")
    arrow(ax, x, 32, x, 27.5)
rect(ax, 33, 22, 58, 9, "Masked Histograms", "Pairwise masking (Bonawitz et al.) with neighbours on a sparse graph (Bell et al.);\n"
     "secret keys Shamir-shared so a dropped controller's masks can be removed.\n"
     "Sent per tree level: gradient and hessian histograms of the smaller child, used bins only")
rect(ax, 80, 22, 24, 9, "Aggregator", "sums masked histograms\n(masks cancel), chooses splits")
arrow(ax, 62, 22, 68, 22)
# split decisions back to the controllers
ax.plot([80, 80, 13], [26.5, 43, 43], color=K, lw=1.0)
for x, _ in ctrl:
    arrow(ax, x, 43, x, 40)
label(ax, 66, 44.3, "split decisions only")
rect(ax, 80, 10.5, 30, 8, "Federated Detector", "XGBoost, 300 trees, depth 6;\nτ: 0.1 % false alarms on benign rows")
arrow(ax, 80, 17.5, 80, 14.5)
path(ax, [(65, 10.5), (1.5, 10.5), (1.5, 60), (8.5, 60)])
label(ax, 34, 12, "deployed to every controller")

for ext in ("png", "pdf"):
    fig.savefig(f"docs/fever_architecture_full.{ext}", dpi=200 if ext == "png" else None)
print("docs/fever_architecture_full.{png,pdf}")
