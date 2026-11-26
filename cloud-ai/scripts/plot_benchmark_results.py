"""Render TrustExtract figures from a completed, live JSON report."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

BURGUNDY = "#842D42"
IVORY = "#F4F0E6"
INK = "#20201E"
SAGE = "#C3C9AA"
SAND = "#D8CDBD"

plt.rcParams.update({
    "figure.facecolor": IVORY, "axes.facecolor": IVORY, "savefig.facecolor": IVORY,
    "text.color": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
    "font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False,
    "axes.spines.right": False, "axes.edgecolor": SAND, "grid.color": SAND,
    "axes.axisbelow": True, "svg.fonttype": "none",
})


def panel(title, subtitle, xlabel="", ylabel=""):
    fig, ax = plt.subplots(figsize=(8.6, 4.8))
    fig.subplots_adjust(left=.13, right=.94, bottom=.19, top=.78)
    fig.text(.13, .91, title, weight="bold", size=21, color=BURGUNDY)
    fig.text(.13, .845, subtitle, size=10)
    ax.set(xlabel=xlabel, ylabel=ylabel)
    return fig, ax


def save(fig, out, stem):
    for extension in ("png", "svg"):
        fig.savefig(out / f"{stem}.{extension}", dpi=300)
    plt.close(fig)


def percentage_bars(out, stem, title, subtitle, labels, scores, colors):
    fig, ax = panel(title, subtitle, ylabel="Score")
    bars = ax.bar(labels, scores, color=colors,
                  edgecolor=INK, linewidth=.6, width=.54)
    ax.set_ylim(0, 1.13)
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.grid(axis="y", alpha=.65)
    ax.bar_label(bars, labels=[f"{v:.1%}" for v in scores], padding=6)
    save(fig, out, stem)


def breakdown(report, out, stem, title, key, names):
    slices = report[key]
    fig, ax = panel(title, "Live Gemini extraction on the frozen bilingual corpus", ylabel="Score")
    groups = list(names)
    for offset, (metric, label, color) in enumerate([
        ("field_precision", "Precision", SAND),
        ("field_recall", "Recall", SAGE),
        ("micro_f1", "Micro-F1", BURGUNDY),
    ]):
        values = [slices[group][metric] for group in groups]
        bars = ax.bar([i + (offset - 1) * .24 for i in range(len(groups))], values,
                      width=.22, label=label, color=color, edgecolor=INK, linewidth=.5)
        if metric == "micro_f1":
            ax.bar_label(bars, labels=[f"{v:.1%}" for v in values], padding=4, fontsize=9)
    ax.set_xticks(list(range(len(groups))), [
        f"{names[group]}\n(n={slices[group]['document_count']})" for group in groups
    ])
    ax.set_ylim(0, 1.22)
    ax.set_yticks([0, .25, .5, .75, 1])
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.grid(axis="y", alpha=.65)
    ax.legend(loc="upper center", ncols=3, frameon=False)
    save(fig, out, stem)


def render(report, out, service_events):
    rows = report["documents"]
    metrics = report["aggregate_metrics"]
    n = len(rows)
    scored = sum(row["api_available"] and row["schema_valid"] for row in rows)
    if report["mode"] != "live" or n != 60 or report["run_metadata"]["unstarted_rows"]:
        raise ValueError("A completed, live 60-document benchmark report is required.")
    out.mkdir(parents=True, exist_ok=True)
    percentage_bars(out, "01_global_quality", "Global extraction quality",
                    f"Field-level micro averages | {scored}/{n} responses scored",
                    ["Precision", "Recall", "Micro-F1"],
                    [metrics[k] for k in ("field_precision", "field_recall", "micro_f1")], [SAND, SAGE, BURGUNDY])
    breakdown(report, out, "02_language", "Performance by language", "per_language_metrics",
              {"fr": "French", "en": "English"})
    types = {"employment_contract": "Employment contracts", "invoice": "Invoices", "cv": "CVs"}
    breakdown(report, out, "03_document_type", "Performance by document type",
              "per_document_type_metrics", types)
    breakdown(report, out, "04_difficulty", "Performance by difficulty", "per_difficulty_metrics",
              {"easy": "Easy", "medium": "Medium", "difficult": "Difficult"})
    percentage_bars(out, "05_pseudonyms", "Pseudonym preservation",
                    f"{scored} schema-valid responses | Recall uses distinct expected tokens per row",
                    ["Integrity", "Recall"],
                    [metrics[k] for k in ("pseudonym_integrity_rate", "pseudonym_recall")], [BURGUNDY, SAGE])

    latency = [row["latency_ms"] / 1000 for row in rows]
    fig, ax = panel("Inference latency distribution", f"{n} executions | Pacing wait excluded",
                    "Inference latency (s)", "Documents")
    ax.hist(latency, bins=12, color=SAGE, edgecolor=INK)
    for stat, style, label in [
        ("median_latency_ms", "-", "Median"), ("p95_latency_ms", "--", "P95"),
    ]:
        value = metrics[stat] / 1000
        ax.axvline(value, color=BURGUNDY, linestyle=style, label=f"{label} {value:.2f} s")
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=.65)
    save(fig, out, "06_latency_histogram")

    fig, ax = panel("Inference latency by document type", f"{n} executions | Pacing wait excluded",
                    ylabel="Inference latency (s)")
    groups = [[r["latency_ms"] / 1000 for r in rows if r["document_type"] == k] for k in types]
    ax.boxplot(groups, tick_labels=[f"{label}\n(n={len(group)})"
                                    for label, group in zip(types.values(), groups)],
               patch_artist=True, boxprops={"facecolor": SAGE, "edgecolor": INK},
               medianprops={"color": BURGUNDY, "linewidth": 2})
    ax.grid(axis="y", alpha=.65)
    save(fig, out, "07_latency_by_type")

    errors = Counter(f["field_path"] for row in rows for f in row["field_comparisons"]
                     if f["incorrect"] or f["missing"] or f["fp"])
    fig, ax = panel("Fields with the most errors",
                    f"{scored} scored responses | Includes missing, incorrect, and spurious values",
                    "Field errors")
    fig.subplots_adjust(left=.35, right=.9)
    if errors:
        ranked = errors.most_common(8)[::-1]
        fields, counts = zip(*ranked)
        bars = ax.barh([field.replace("_", " ") for field in fields], counts, color=BURGUNDY)
        ax.bar_label(bars, padding=5)
        ax.set_xlim(0, max(counts) * 1.15)
    else:
        ax.text(.5, .5, "No field errors observed", ha="center", transform=ax.transAxes)
    save(fig, out, "08_field_errors")

    failures = Counter(row["error_category"] for row in rows if row["error_category"] != "none")
    categories = [("API available", sum(r["api_available"] for r in rows))]
    categories += list(failures.most_common()) or [("Final failures", 0)]
    categories.extend((f"HTTP {code}\n(attempts)", count) for code, count in service_events.items())
    fig, ax = panel("API availability and failures",
                    f"{n} document runs | HTTP status counts are attempt-level diagnostics",
                    ylabel="Count")
    labels, counts = zip(*categories)
    bars = ax.bar([label.replace("_", " ") for label in labels], counts,
                  color=[SAGE] + [BURGUNDY] * (len(labels) - 1), width=.55)
    ax.set_ylim(0, n * 1.15)
    ax.bar_label(bars, padding=5)
    ax.grid(axis="y", alpha=.65)
    save(fig, out, "09_api_availability")

    attempts = Counter(row["attempts"] for row in rows)
    fig, ax = panel("SDK attempts per document",
                    f"{n} executions | {sum(r['retries'] for r in rows)} additional retry attempts",
                    "SDK attempts", "Documents")
    x = list(range(min(1, min(attempts)), max(2, max(attempts)) + 1))
    bars = ax.bar(x, [attempts[k] for k in x], color=BURGUNDY, width=.52)
    ax.set_xticks(x)
    ax.set_ylim(0, n * 1.15)
    ax.bar_label(bars, padding=5)
    ax.grid(axis="y", alpha=.65)
    save(fig, out, "10_attempt_distribution")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("output_directory", type=Path)
    parser.add_argument("service_events", type=Path)
    args = parser.parse_args()
    with args.service_events.open(encoding="utf-8", newline="") as stream:
        events = {row["http_status"]: int(row["logged_events"]) for row in csv.DictReader(stream)}
    render(json.loads(args.report.read_text(encoding="utf-8")), args.output_directory, events)


if __name__ == "__main__":
    main()
