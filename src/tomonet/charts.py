"""Small dependency-free SVG plots with pointwise Wilson intervals."""
from collections import defaultdict
from html import escape


def draw(root, summary, tests):
    for name, rows in (("accuracy", summary),
                       ("recognition", [t for t in tests if t["scenario"] == "aware"])):
        if not rows:
            continue
        series = defaultdict(list)
        for r in rows:
            if name == "accuracy":
                series[r["schedule"] + " / " + r["method"]].append((r["budget"], r["top1"]))
            else:
                series["Discrepancy alarm"].append((r["recognition"], r["alarm"]))
        xs = sorted({x for points in series.values() for x, _ in points})
        xlabel = "Probe budget" if name == "accuracy" else "Recognition probability"
        ylabel = "Top-one accuracy" if name == "accuracy" else "Alarm rate"
        svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 500" font-family="sans-serif">',
               '<rect width="100%" height="100%" fill="white"/>',
               f'<text x="55" y="30">{ylabel} · Synthetic trials · 95% Wilson intervals</text>',
               f'<text x="300" y="480">{xlabel}</text>']

        def xpos(x):
            return 345 if len(xs) == 1 else 70 + 550*(x-xs[0])/(xs[-1]-xs[0])

        for tick in range(6):
            y = 420 - 72*tick
            svg.append(f'<path d="M60 {y}H640" stroke="#ddd"/><text x="8" y="{y+5}">{20*tick}%</text>')
        for x in xs:
            svg.append(f'<text x="{xpos(x)}" y="448" text-anchor="middle">{x}</text>')
        for i, (label, points) in enumerate(sorted(series.items())):
            color = f"hsl({i*137%360},70%,36%)"
            svg.append(f'<text x="670" y="{70+34*i}" fill="{color}">{escape(label)}</text>')
            coords = []
            for x, p in sorted(points):
                u, v = xpos(x), 420-360*p["rate"]
                coords.append(f"{u},{v}")
                svg.append(f'<path d="M{u} {420-360*p["low"]}V{420-360*p["high"]}" stroke="{color}" opacity=".4"/>')
                svg.append(f'<circle cx="{u}" cy="{v}" r="4" fill="{color}"/>')
            svg.append(f'<polyline points="{" ".join(coords)}" stroke="{color}" stroke-width="2" fill="none"/>')
        (root / (name + ".svg")).write_text("\n".join(svg + ["</svg>"]))
