"""Сводки по всем запускам, графики и расчёт восстановления."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
CFG = json.loads((ROOT / "config.json").read_text())
A = ("Tapestry", "ping-pong")
COLORS = dict(zip(A, ("#277d79", "#75489d")))
S = {"stable": "Стабильная", "churn": "С уходом узлов", "mass": "Массовый отказ"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False,
                     "axes.spines.right": False, "figure.dpi": 130})


def rebound(window, threshold, first):
    """Две полные последовательные 30-секундки на уровне не ниже порога."""
    values = window.loc[window.index >= first].to_numpy()
    for i in range(len(values) - 1):
        if values[i] >= threshold and values[i+1] >= threshold:
            return i * CFG["bucket_s"]
    return None


def main():
    data = pd.read_csv(OUT / "requests.csv")
    svc = pd.read_csv(OUT / "maintenance.csv")
    data["time_bin"] = (data.time_s // CFG["bucket_s"]).astype(int) * CFG["bucket_s"]
    ok = data[data.success == 1]
    by = ["scenario", "algorithm"]
    stats = ok.groupby(by).agg(hops=("hops", "mean"), hops_sd=("hops", "std"),
                               latency=("latency_ms", "mean"), latency_sd=("latency_ms", "std"),
                               p95=("latency_ms", lambda x: x.quantile(.95)),
                               messages=("messages", "mean"), messages_sd=("messages", "std"))
    stats["success"] = data.groupby(by).success.mean() * 100
    stats["success_sd"] = data.groupby(by + ["seed"]).success.mean().groupby(by).std() * 100
    stats["entries"] = svc.groupby(by).routing_entries.mean()
    stats["maintenance"] = svc.groupby(by).apply(
        lambda g: g.messages.sum() / (g.online.sum() * CFG["bucket_s"]))
    stats["attempt_messages"] = data.groupby(by).messages.mean()
    stats.to_csv(OUT / "summary.csv", float_format="%.6f")
    temporal = data.groupby(by + ["time_bin"]).success.mean().to_frame()
    temporal[["hops", "latency_ms", "messages"]] = ok.groupby(by + ["time_bin"])[["hops", "latency_ms", "messages"]].mean()
    temporal.to_csv(OUT / "timeline.csv", float_format="%.6f")
    mass_windows = {}
    for algo in A:
        series = temporal.loc[("mass", algo), "success"]
        reference = series.loc[CFG["failure_s"]-300:CFG["failure_s"]-CFG["bucket_s"]].mean()
        threshold = reference - .005
        mass_windows[algo] = {
            "baseline_pct": reference * 100,
            "threshold_pct": threshold * 100,
            "after_failure_s": rebound(series, threshold, CFG["failure_s"]),
            "after_restart_s": rebound(series, threshold, CFG["restart_s"]),
            "during_pct": data.loc[(data.scenario=="mass") & (data.algorithm==algo) &
                data.time_s.between(CFG["failure_s"], CFG["restart_s"], inclusive="left"),"success"].mean()*100,
        }
    churn_windows = {}
    for algo in A:
        series = temporal.loc[("churn", algo), "success"]
        first = CFG["heartbeat_s"]
        reference = series[series.index < first].mean()
        churn_windows[algo] = {"baseline_pct": reference * 100, "after_first_drop_s":
                               rebound(series, reference - .005, first)}
    (OUT / "recovery.json").write_text(json.dumps(
        {"mass": mass_windows, "churn": churn_windows}, indent=2))

    fig, axes = plt.subplots(2, 2, figsize=(8.6, 5.5), layout="constrained")
    for ax, k, label in zip(axes.flat, ("hops", "latency_ms", "messages", "success"),
             ("Хопы / успешный поиск", "Задержка / успех, мс", "Сообщения / успех", "Успех, %")):
        for i, algo in enumerate(A):
            y = [100 * data.loc[(data.scenario == sc) & (data.algorithm == algo), "success"].mean()
                 if k == "success" else ok.loc[(ok.scenario == sc) & (ok.algorithm == algo), k].mean() for sc in S]
            ax.bar(np.arange(3) + (i - .5) * .34, y, .32, color=COLORS[algo], label=algo)
        ax.set(xticks=range(3), xticklabels=list(S.values()), title=label)
        if k in ("hops", "latency_ms", "messages"):
            ax.set_yscale("log")
        ax.grid(axis="y", alpha=.2)
    axes[0, 0].legend(loc="best")
    fig.savefig(OUT / "overview.png", dpi=165)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(8.6, 3.3), layout="constrained")
    for ax, sc in zip(axes, S):
        groups = [ok.loc[(ok.scenario == sc) & (ok.algorithm == algo), "hops"] for algo in A]
        bp = ax.boxplot(groups, labels=A, showfliers=False, patch_artist=True, whis=(5, 95))
        for box, algo in zip(bp["boxes"], A):
            box.set_facecolor(COLORS[algo]); box.set_alpha(.55)
        ax.set_yscale("symlog", linthresh=1)
        ax.set(title=S[sc], ylabel="Хопы")
        ax.grid(axis="y", alpha=.2)
    fig.savefig(OUT / "hops_distribution.png", dpi=165)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.5), layout="constrained")
    for ax, k, label in zip(axes, ("entries", "maintenance"), ("Маршрутных записей на узел", "Служебных сообщений / узел / с")):
        for i, algo in enumerate(A):
            ys = [stats.loc[(sc, algo), k] for sc in S]
            bars = ax.bar(np.arange(3) + (i - .5) * .34, ys, .32, color=COLORS[algo], label=algo)
            ax.bar_label(bars, labels=[f"{v:.0f}" if k == "entries" else f"{v:.2f}" for v in ys], padding=2, fontsize=8)
        ax.set(xticks=range(3), xticklabels=list(S.values()), title=label)
        ax.set_ylim(0, ax.get_ylim()[1]*1.15)
        ax.grid(axis="y", alpha=.2)
    axes[0].legend()
    fig.savefig(OUT / "state_and_maintenance.png", dpi=165)
    plt.close(fig)

    for sc in S:
        fig, axes = plt.subplots(3, 2, figsize=(8.6, 7.1), layout="constrained")
        for ax, k, title in zip(axes.flat, ("success", "latency_ms", "hops", "messages", "entries", "maintenance"),
                 ("Успех, %", "Задержка успешных, мс", "Хопы успешных", "Сообщения успешных",
                  "Маршрутных записей на узел", "Служебных сообщений / узел / с")):
            for algo in A:
                if k in ("entries", "maintenance"):
                    group = svc.loc[(svc.scenario == sc) & (svc.algorithm == algo)].groupby("time_s")
                    series = group.routing_entries.mean() if k == "entries" else group.messages.sum() / (group.online.sum() * CFG["bucket_s"])
                else:
                    series = temporal.loc[(sc, algo), k]
                    if k == "success":
                        series = series * 100
                ax.plot(series.index / 60, series.values, color=COLORS[algo], linewidth=1.4, label=algo)
            if sc == "mass":
                ax.axvspan(CFG["failure_s"]/60, CFG["restart_s"]/60, alpha=.15, color="#ea9511")
            if k in ("hops", "latency_ms", "messages"):
                ax.set_yscale("log")
            ax.set(xlabel="Время модели, мин", title=title)
            ax.grid(alpha=.2)
        axes[0, 0].legend(loc="best")
        fig.savefig(OUT / f"timeline_{sc}.png", dpi=165)
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.6, 3.1), layout="constrained")
    for algo in A:
        row = mass_windows[algo]
        sec = row["after_failure_s"]
        if sec is not None:
            x = (CFG["failure_s"] + sec) / 60
            ax.axvline(x, color=COLORS[algo], linestyle="--", alpha=.7, label=f"{algo}: восстановление ({sec} с)")
        series = temporal.loc[("mass", algo), "success"]
        ax.plot(series.index / 60, series * 100, color=COLORS[algo], label=algo)
    ax.axvspan(CFG["failure_s"]/60, CFG["restart_s"]/60, alpha=.17, color="#ea9511", label="63 узла недоступны")
    ax.set(xlim=(10, 25), xlabel="Время модели, мин", ylabel="Успех, %")
    ax.grid(alpha=.2); ax.legend(loc="lower right", fontsize=8)
    fig.savefig(OUT / "recovery.png", dpi=165)
    plt.close(fig)
    print(stats.round(3).to_string())
    print(json.dumps(mass_windows, indent=2))


if __name__ == "__main__":
    main()
