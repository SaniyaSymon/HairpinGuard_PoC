import csv
import glob
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime

LOG_DIR = "logs"
OUT_HTML = "report.html"
OUT_PNG = "summary_chart.png"


def load_rows():
    files = sys.argv[1:] or sorted(glob.glob(os.path.join(LOG_DIR, "*.csv")))
    rows = []
    for fn in files:
        with open(fn, newline="", encoding="utf-8") as f:
            rows.extend(csv.DictReader(f))
    return files, rows


def hour_of(ts):
    try:
        return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S").hour
    except Exception:
        return None


def fnum(v):
    try:
        return float(v)
    except Exception:
        return None


def bars_html(title, data, unit=""):
    if not data:
        return "<h3>%s</h3><p>No data.</p>" % title
    mx = max(data.values()) or 1
    out = ["<h3>%s</h3>" % title]
    for k, v in data.items():
        w = int(300 * v / mx)
        out.append('<div class="r"><span class="k">%s</span>'
                   '<span class="b" style="width:%dpx"></span> %s%s</div>'
                   % (k, w, v, unit))
    return "\n".join(out)


def main():
    files, rows = load_rows()
    if not rows:
        print("No log rows found. Run laptop_new.py first.")
        return

    sites = defaultdict(Counter)
    species = Counter()
    by_hour = Counter()
    speeds = []
    durations = []
    for r in rows:
        ev = r.get("event", "")
        site = r.get("site_id", "site")
        h = hour_of(r.get("timestamp", ""))
        if ev == "ANIMAL_START":
            sites[site]["animals"] += 1
            species[r.get("label") or "unknown"] += 1
            if h is not None:
                by_hour[h] += 1
        elif ev in ("PICO_VEHICLE", "PICO_OVERSPEED"):
            sites[site]["vehicles"] += 1
            if h is not None:
                by_hour[h] += 1
            if ev == "PICO_OVERSPEED":
                sites[site]["overspeed"] += 1
                s = fnum(r.get("speed_kmh"))
                if s is not None:
                    speeds.append(s)
        elif ev == "ANIMAL_END":
            d = fnum(r.get("duration_s"))
            if d is not None:
                durations.append(d)

    tot_a = sum(c["animals"] for c in sites.values())
    tot_v = sum(c["vehicles"] for c in sites.values())
    tot_o = sum(c["overspeed"] for c in sites.values())
    peak = max(by_hour, key=by_hour.get) if by_hour else None
    ranked = sorted(sites.items(),
                    key=lambda kv: kv[1]["animals"] + kv[1]["overspeed"],
                    reverse=True)

    lines = []
    lines.append("Files read: %d | Rows: %d" % (len(files), len(rows)))
    lines.append("Animal alerts: %d | Vehicles: %d | Overspeed: %d"
                 % (tot_a, tot_v, tot_o))
    if speeds:
        lines.append("Overspeed km/h - max %.1f, average %.1f"
                     % (max(speeds), sum(speeds) / len(speeds)))
    if durations:
        lines.append("Average animal presence: %.1f s"
                     % (sum(durations) / len(durations)))
    if peak is not None:
        lines.append("Busiest hour: %02d:00 (%d events)" % (peak, by_hour[peak]))
    lines.append("Sites ranked by animal + overspeed events:")
    for site, c in ranked:
        lines.append("  %s - animals %d, vehicles %d, overspeed %d"
                     % (site, c["animals"], c["vehicles"], c["overspeed"]))
    print("\n".join(lines))

    counts = {"Animal alerts": tot_a, "Vehicles": tot_v, "Overspeed": tot_o}
    hours = {"%02d:00" % h: by_hour[h] for h in sorted(by_hour)}
    site_view = {s: c["animals"] + c["overspeed"] for s, c in ranked}

    html = ["<html><head><meta charset='utf-8'><title>Hairpin Guard report</title>",
            "<style>body{font-family:Arial;margin:30px;max-width:760px}"
            ".r{margin:4px 0}.k{display:inline-block;width:130px}"
            ".b{display:inline-block;height:14px;background:#2a7de1;"
            "vertical-align:middle}</style></head><body>",
            "<h1>Off-Grid Hairpin Guard - Event Report</h1>",
            "<p><b>Note:</b> prototype test data from a laptop demo, "
            "not measurements from a real road.</p>",
            "<pre>%s</pre>" % "\n".join(lines),
            bars_html("Events by type", counts),
            bars_html("Animals by species", dict(species)),
            bars_html("Events by hour", hours),
            bars_html("Hotspot score by site (animals + overspeed)", site_view),
            "</body></html>"]
    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write("\n".join(html))
    print("Saved", OUT_HTML)

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 3, figsize=(14, 4))
        ax[0].bar(list(counts), list(counts.values()), color="#2a7de1")
        ax[0].set_title("Events by type")
        ax[1].bar(list(species) or ["none"], list(species.values()) or [0],
                  color="#e1892a")
        ax[1].set_title("Animals by species")
        ax[2].bar(list(hours) or ["none"], list(hours.values()) or [0],
                  color="#3aa655")
        ax[2].set_title("Events by hour")
        for a in ax:
            a.tick_params(axis="x", rotation=30)
        fig.suptitle("Hairpin Guard - demo data")
        fig.tight_layout()
        fig.savefig(OUT_PNG, dpi=150)
        print("Saved", OUT_PNG)
    except Exception:
        print("matplotlib not installed - use report.html for the chart.")


main()