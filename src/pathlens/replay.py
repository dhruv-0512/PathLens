"""Check frozen predictions using endpoint evidence alone."""
import argparse
import hashlib
import json
from pathlib import Path

from .inference import Flow, Model, Observation, assess
from .lab.udp import join


def load(path):
    return json.loads(path.read_text())


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def verify(directory):
    manifest = load(directory / "manifest.json")
    if manifest["source"] == "live-udp":
        for phase in manifest["tags"]:
            rows, diagnostics = join(lines(directory / f"{phase}.sender.jsonl"),
                                     load(directory / f"{phase}.receiver.json"))
            if rows != load(directory / f"{phase}.json") or diagnostics != manifest["diagnostics"][phase]:
                raise ValueError(f"Endpoint join differs in {phase}")
        return
    for name, ext in (("observations", "jsonl"), ("paths", "json")):
        digest = hashlib.sha256((directory / f"{name}.{ext}").read_bytes()).hexdigest()
        if digest != manifest[name + "_sha256"]:
            raise ValueError(f"Digest mismatch for {directory}/{name}")
    flows = {f["name"]: Flow(f["name"], tuple((tuple(p), w) for p, w in f["paths"]))
             for f in load(directory / "paths.json")}
    model = Model(list(flows.values()))
    predictions = load(directory / "predictions.json")
    rows = []
    for i, r in enumerate(lines(directory / "observations.jsonl")):
        if i != r["id"] or type(r["lost"]) is not bool:
            raise ValueError("Invalid observation")
        row = Observation(flows[r["flow"]], r["lost"], r["kind"])
        rows.append(row)
        model.update(row)
        if len(rows) in manifest["budgets"]:
            pred = predictions[str(len(rows))]
            if pred["rankings"] != model.predict():
                raise ValueError(f"Ranking mismatch in {directory}")
    if len(rows) != max(manifest["budgets"]):
        raise ValueError("Incomplete experiment")
    if manifest["schedule"] == "matched":
        expected = json.loads(json.dumps(assess(rows, family=9)))
        if expected != predictions[str(len(rows))]["assessment"]:
            raise ValueError("Class comparison mismatch")


def main():
    parser = argparse.ArgumentParser(description="Replay saved PathLens experiments.")
    parser.add_argument("root", type=Path)
    root = parser.parse_args().root
    dirs = [root] if (root / "manifest.json").exists() else sorted(p for p in root.iterdir() if p.is_dir())
    if not dirs:
        raise ValueError("No trials found")
    if (root / "protocol.json").exists():
        cfg = load(root / "protocol.json")
        if len(dirs) != cfg["trials"] * {"localize": 3, "security": 9, "all": 12}[cfg["suite"]]:
            raise ValueError("Missing or extra trial directories")
    for directory in dirs:
        verify(directory)
    print(f"Replayed {len(dirs)} runs from {root}")


if __name__ == "__main__":
    main()
