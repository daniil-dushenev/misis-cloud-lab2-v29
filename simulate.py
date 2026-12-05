"""ЛР-2: сравнение двух маршрутизаторов на общей виртуальной сети."""
import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path

SCENARIOS = ("stable", "churn", "mass")
ALGORITHMS = ("Tapestry", "ping-pong")


def network(n, degree, rng):
    """Кольцо гарантирует связность; случайные ребра добавляют короткие пути."""
    edges = {tuple(sorted((u, (u + 1) % n))) for u in range(n)}
    for u in range(n):
        edges.update(tuple(sorted((u, int(v)))) for v in rng.choice(n, degree, replace=False) if u != v)
    rows, cols, weights = [], [], []
    for u, v in sorted(edges):
        delay = float(rng.uniform(2, 12))
        rows.extend((u, v))
        cols.extend((v, u))
        weights.extend((delay, delay))
    graph = csr_matrix((weights, (rows, cols)), shape=(n, n))
    return shortest_path(graph, directed=False)


def route_tables(ids, dist, backups):
    """Для каждой ячейки: до backups ближайших узлов по физической задержке."""
    groups = defaultdict(list)
    for node, ident in enumerate(ids):
        for size in range(1, len(ident) + 1):
            groups[ident[:size]].append(node)
    tables = []
    for node, ident in enumerate(ids):
        tbl = {}
        for pos, symbol in enumerate(ident):
            for alternative in "0123456789abcdef":
                if alternative != symbol:
                    prefix = ident[:pos] + alternative
                    members = groups.get(prefix, [])
                    if members:
                        tbl[prefix] = tuple(sorted(members, key=lambda v: (dist[node, v], v))[:backups])
        tables.append(tbl)
    return tables


def failure_schedule(mode, cfg, rng):
    """Общий календарь отказов для двух алгоритмов, без потери дисковых данных."""
    count = int(cfg["nodes"] * cfg["failure_fraction"] + 0.5)
    intervals = cfg["duration_s"] // cfg["bucket_s"]
    offline = np.zeros((intervals, cfg["nodes"]), dtype=bool)
    for i in range(intervals):
        t = i * cfg["bucket_s"]
        if mode == "mass" and cfg["failure_s"] <= t < cfg["restart_s"]:
            offline[i] = offline[i-1] if t > cfg["failure_s"] else False
            if t == cfg["failure_s"]:
                offline[i, rng.choice(cfg["nodes"], count, replace=False)] = True
        elif mode == "churn" and t >= cfg["heartbeat_s"]:
            offline[i] = offline[i-1] if i else False
            old = np.flatnonzero(offline[i])
            if len(old) == 0:
                offline[i, rng.choice(cfg["nodes"], count, replace=False)] = True
            else:
                step = max(1, int(round(count * cfg["bucket_s"] / 360)))
                online = np.flatnonzero(~offline[i])
                offline[i, rng.choice(old, step, replace=False)] = False
                offline[i, rng.choice(online, step, replace=False)] = True
    return offline


def route_tapestry(source, owners, ids, tables, known_down, down, dist, cfg):
    """Маршрут к первому владельцу, затем ко второму при недоступности первого."""
    elapsed = 0.0
    hops = messages = 0
    for owner in owners:
        owner = int(owner)
        at = source
        while at != owner:
            left, right = ids[at], ids[owner]
            mismatch = next(i for i in range(len(left)) if left[i] != right[i])
            candidates = tables[at].get(right[:mismatch + 1], ())
            nxt = None
            for peer in candidates:
                if known_down[peer]:
                    continue
                messages += 1
                if down[peer]:
                    elapsed += cfg["miss_ms"]
                    continue
                elapsed += dist[at, peer]
                hops += 1
                nxt = peer
                break
            if elapsed >= cfg["timeout_ms"] or nxt is None:
                break
            at = nxt
        if at == owner and not down[owner]:
            if at != source:
                elapsed += dist[at, source]
                messages += 1
            if elapsed <= cfg["timeout_ms"]:
                return True, hops, elapsed, messages
        if elapsed >= cfg["timeout_ms"]:
            break
    return False, hops, cfg["timeout_ms"], messages


def route_pingpong(source, owners, order, rank, offset, down, dist, cfg):
    """Источник перебирает каталог: ping, затем pong или тайм-аут, без пересылки."""
    if source in owners:
        return True, 0, 0.0, 0
    n = len(order)
    target_offsets = [(int(rank[v]) - offset) % n for v in owners if not down[v]]
    limit = min(target_offsets) + 1 if target_offsets else n
    peers = order[(offset + np.arange(limit)) % n]
    peers = peers[peers != source]
    times = np.where(down[peers], cfg["miss_ms"], 2 * dist[source, peers])
    duration = np.cumsum(times)
    k = int(np.searchsorted(duration, cfg["timeout_ms"], side="right"))
    messages = int(k + np.count_nonzero(~down[peers[:k]]))
    if target_offsets and k == len(peers):
        return True, int(np.count_nonzero(~down[peers])), float(duration[-1]), messages
    if k < len(peers) and (k == 0 or duration[k-1] < cfg["timeout_ms"]):
        messages += 1  # Последний ping отправлен, но pong не успел к дедлайну.
    return False, k, cfg["timeout_ms"], messages


def run(cfg, out):
    n = cfg["nodes"]
    metrics = out / "requests.csv"
    maint = out / "maintenance.csv"
    with metrics.open("w", newline="") as raw, maint.open("w", newline="") as service:
        data = csv.writer(raw)
        service_data = csv.writer(service)
        data.writerow(("seed", "scenario", "algorithm", "time_s", "success", "hops", "latency_ms", "messages"))
        service_data.writerow(("seed", "scenario", "algorithm", "time_s", "online", "messages", "routing_entries"))
        for seed in cfg["seeds"]:
            topo, keys, workload, failures = [np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(4)]
            dist = network(n, cfg["neighbor_count"], topo)
            width = max(4, math.ceil(math.log(n + 1, 16)))
            ids = [f"{value:0{width}x}" for value in topo.choice(16**width, n, replace=False)]
            tables = route_tables(ids, dist, cfg["alternatives"])
            entries = np.array([sum(map(len, table.values())) for table in tables])
            keys_to_nodes = keys.integers(n, size=(cfg["key_count"], 2))
            # Реплика всегда на другом узле.
            equal = keys_to_nodes[:, 0] == keys_to_nodes[:, 1]
            keys_to_nodes[equal, 1] = (keys_to_nodes[equal, 1] + 1) % n
            order = keys.permutation(n)
            rank = np.argsort(order)
            times = np.sort(workload.uniform(0, cfg["duration_s"], cfg["requests"]))
            key_indices = workload.integers(cfg["key_count"], size=len(times))
            offsets = workload.integers(n, size=len(times))
            clients = workload.integers(n, size=len(times))
            for scenario in SCENARIOS:
                offline = failure_schedule(scenario, cfg, failures)
                known = np.zeros(n, dtype=bool)
                for slot, down in enumerate(offline):
                    t = slot * cfg["bucket_s"]
                    online = np.flatnonzero(~down)
                    service_msgs = 0
                    if t % cfg["heartbeat_s"] == 0 and t > 0:
                        # Heartbeat: отправка на каждую сохраненную запись и ACK от живого узла.
                        service_msgs = sum(1 + int(not down[peer]) for u in online
                                           for peers in tables[u].values() for peer in peers)
                        known = down.copy()
                    service_data.writerow((seed, scenario, ALGORITHMS[0], t, len(online), service_msgs, np.mean(entries[online])))
                    service_data.writerow((seed, scenario, ALGORITHMS[1], t, len(online), 0, n-1))
                    left, right = np.searchsorted(times, [t, t + cfg["bucket_s"]])
                    for i in range(left, right):
                        source = int(clients[i])
                        if down[source]:
                            source = int(online[source % len(online)])
                        owners = keys_to_nodes[key_indices[i]]
                        results = (route_tapestry(source, owners, ids, tables, known, down, dist, cfg),
                                   route_pingpong(source, owners, order, rank, int(offsets[i]), down, dist, cfg))
                        for algo, (ok, hops, elapsed, messages) in zip(ALGORITHMS, results):
                            data.writerow((seed, scenario, algo, round(times[i], 3), int(ok), hops, round(elapsed, 4), messages))
            print(f"seed {seed}: {len(times)} запросов × 3 сценария × 2 алгоритма", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=Path("config.json"))
    parser.add_argument("--output", type=Path, default=Path("results"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    run(json.loads(args.config.read_text()), args.output)
