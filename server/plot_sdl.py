"""
Semantyczna utrata danych (SDL) — rysunek 6.1 i tabela sdl.csv.

    python plot_sdl.py [--results ../results] [--format png|pdf|svg]

SDL = operations_lost / liczba wszystkich zapisów w scenariuszu (podrozdział 3.11.1):
  S1, S2 — 2 zapisy (po jednym na urządzenie),
  S3     — 2·N (N edycji na każde z dwóch urządzeń),
  S4     — total_operations (100 edycji na każde z K urządzeń),
  S5     — 100 zapisów urządzenia B + operacje pobrane od A (tylko udane synchronizacje).
operations_lost liczy harness (Replica.lost_ops w run_all_experiments.py).

Zapisuje <results>/plots/rys6_1_sdl.<format> oraz <results>/plots/sdl.csv.
"""
import argparse
import csv
import json
import os
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
STRATEGIES = ["LWW", "VectorClockLWW", "ORSet", "Automerge"]
LABELS = {"LWW": "LWW", "VectorClockLWW": "VC-LWW", "ORSet": "OR-Set", "Automerge": "Automerge"}
COLORS = {"LWW": "#3f5b9c", "VectorClockLWW": "#ee8a45", "ORSet": "#b0d699", "Automerge": "#7b3fa6"}
S5_OWN_OPS = 100  # ops_count w run_s5


def load(results_dir, sub, name):
    path = os.path.join(results_dir, sub, name)
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def total_writes(row):
    sc = row["scenario"]
    if sc in ("S1", "S2"):
        return 2
    if sc == "S3":
        return 2 * row["n_operations"]
    if sc == "S4":
        return row["total_operations"]
    if sc == "S5":
        return S5_OWN_OPS + row["operations_received"]
    raise ValueError(sc)


def sdl_pct(rows):
    """Średnia SDL [%] po powtórzeniach (w S5 tylko udane synchronizacje)."""
    ok = [r for r in rows if r.get("sync_success", 1)]
    return 100 * statistics.mean(r["operations_lost"] / total_writes(r) for r in ok)


def table(results_dir):
    """Wiersze (scenariusz, parametr, strategia, SDL%) dla wszystkich kombinacji."""
    specs = [("S1", "s1_results.jsonl", "variant"), ("S2", "s2_results.jsonl", None),
             ("S3", "s3_results.jsonl", "n_operations"), ("S4", "s4_results.jsonl", "k_devices"),
             ("S5", "s5_results.jsonl", "profile")]
    out = []
    for sc, name, key in specs:
        rows = load(results_dir, sc, name)
        params = sorted({r[key] for r in rows}, key=lambda v: (str(type(v)), v)) if key else [None]
        for p in params:
            for s in STRATEGIES:
                sel = [r for r in rows if r["strategy"] == s and (key is None or r[key] == p)]
                out.append((sc, "" if p is None else p, s, sdl_pct(sel)))
    return out


def plot(rows, path):
    pick = [("S1", "concurrent", "S1\nconcurrent"), ("S1", "causal_skew", "S1\ncausal_skew"),
            ("S2", "", "S2"), ("S3", 100, "S3\n(N=100)"), ("S4", 5, "S4\n(K=5)"),
            ("S5", "P1_high_latency", "S5\n(P1)")]
    val = {(sc, p, s): v for sc, p, s, v in rows}
    fig, ax = plt.subplots(figsize=(6.675, 2.925), dpi=200)
    w = 0.2
    for i, s in enumerate(STRATEGIES):
        xs = [j + (i - 1.5) * w for j in range(len(pick))]
        vs = [val[(sc, p, s)] for sc, p, _ in pick]
        ax.bar(xs, vs, w * 0.95, color=COLORS[s], label=LABELS[s],
               edgecolor="white", linewidth=0.6, zorder=3)
        for x, v in zip(xs, vs):
            lab = f"{v:.0f}" if abs(v - round(v)) < 0.05 else f"{v:.1f}".replace(".", ",")
            ax.text(x, v + 1.2, lab, ha="center", va="bottom", fontsize=5.5)
    ax.set_xticks(range(len(pick)))
    ax.set_xticklabels([lab for _, _, lab in pick], fontsize=7)
    ax.set_ylabel("SDL [%]", fontsize=8)
    ax.set_ylim(0, 65)
    ax.tick_params(axis="y", labelsize=7)
    ax.yaxis.grid(True, color="#dddddd", linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)
    ax.legend(fontsize=7, loc="upper right")
    ax.set_title("Rysunek 6.1. Semantyczna utrata danych (SDL) według strategii i scenariusza",
                 fontsize=9, fontweight="bold")
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)
    print(f"  ✓ {os.path.normpath(path)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=os.path.join(HERE, "..", "results"))
    ap.add_argument("--format", default="png", choices=["png", "pdf", "svg"])
    args = ap.parse_args()
    out = os.path.join(args.results, "plots")
    os.makedirs(out, exist_ok=True)
    rows = table(args.results)
    with open(os.path.join(out, "sdl.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["scenariusz", "parametr", "strategia", "sdl_pct"])
        w.writerows([sc, p, s, f"{v:.2f}".replace(".", ",")] for sc, p, s, v in rows)
    print(f"  ✓ {os.path.normpath(os.path.join(out, 'sdl.csv'))}")
    plot(rows, os.path.join(out, f"rys6_1_sdl.{args.format}"))
