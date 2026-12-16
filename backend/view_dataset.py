import json
from pathlib import Path
import pandas as pd

DATA_PATH = Path("backend/data/pilot_zone.json")


def dump_tree(obj: object, prefix: str = "") -> None:
    if isinstance(obj, dict):
        for key, value in obj.items():
            next_prefix = f"{prefix}.{key}" if prefix else str(key)
            dump_tree(value, next_prefix)
    elif isinstance(obj, list):
        for idx, value in enumerate(obj):
            next_prefix = f"{prefix}[{idx}]"
            dump_tree(value, next_prefix)
    else:
        print(f"  {prefix:<36} = {obj!r}  ({type(obj).__name__})")


def view_dataset(path: Path = DATA_PATH) -> None:
    if not path.exists():
        print(f"Dataset file not found: {path}")
        return

    raw_text = path.read_text(encoding="utf-8")
    data = json.loads(raw_text)

    print("=== DETAILED DATASET INSPECTION ===")
    print(f"File path   : {path}")
    print(f"File size   : {len(raw_text.encode('utf-8'))} bytes")
    print(f"Total lines : {len(raw_text.splitlines())}")
    print(f"Top-level   : {type(data).__name__} with keys {list(data.keys()) if isinstance(data, dict) else 'N/A'}")

    print("\n--- Every Field, Value & Type ---")
    dump_tree(data)

    if isinstance(data, dict):
        flat_metrics = {
            "zone_name": data.get("zone_name"),
            **(data.get("bbox") or {}),
            **(data.get("baseline_weather") or {}),
            **(data.get("urban_features") or {}),
        }
        df = pd.DataFrame([flat_metrics])
        print("\n--- Tabular View (pandas DataFrame) ---")
        print(df.to_string(index=False))

    print("\n--- Formatted JSON ---")
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    view_dataset()
