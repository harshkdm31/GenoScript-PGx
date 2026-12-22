import csv
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_ROOT = ROOT / "data" / "raw" / "clinpgx"
MANIFEST_DIR = ROOT / "data" / "manifests"
JSON_PATH = MANIFEST_DIR / "dataset_manifest.json"
CSV_PATH = MANIFEST_DIR / "dataset_manifest.csv"

if not RAW_ROOT.is_dir():
    raise SystemExit(f"Raw-data directory not found: {RAW_ROOT}")

with JSON_PATH.open("r", encoding="utf-8-sig") as f:
    manifest = json.load(f)

with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as f:
    csv_reader = csv.DictReader(f)
    csv_fields = csv_reader.fieldnames
    csv_rows = list(csv_reader)

if not csv_fields or "dataset_id" not in csv_fields:
    raise SystemExit("CSV manifest has no dataset_id column.")

json_datasets = manifest.get("datasets", [])
json_by_id = {item["dataset_id"]: item for item in json_datasets}
csv_by_id = {row["dataset_id"]: row for row in csv_rows}

if len(json_by_id) != len(json_datasets):
    raise SystemExit("Duplicate dataset_id values in JSON manifest.")
if len(csv_by_id) != len(csv_rows):
    raise SystemExit("Duplicate dataset_id values in CSV manifest.")
if set(json_by_id) != set(csv_by_id):
    raise SystemExit("JSON/CSV dataset IDs differ. No files were changed.")

files_by_name = {}
for path in RAW_ROOT.rglob("*"):
    if path.is_file():
        files_by_name.setdefault(path.name, []).append(path)

def resolve_dataset(item):
    raw_path = item.get("raw_path")

    if item.get("format") == "gap_record" or item.get("tier") == "T2_GAP":
        return None

    if not raw_path:
        raise FileNotFoundError(
            f"Missing raw_path for non-gap dataset: {item['dataset_id']}"
        )

    current = ROOT / Path(raw_path)
    if current.is_file():
        return current

    # Try the recorded filename first, then the canonical filename.
    for field in ("observed_filename", "canonical_filename"):
        name = item.get(field, "")
        if not name:
            continue

        candidates = files_by_name.get(name, [])
        if len(candidates) == 1:
            return candidates[0]
        if len(candidates) > 1:
            raise RuntimeError(
                f"Ambiguous filename for {item['dataset_id']}: "
                f"{name}: {[str(p) for p in candidates]}"
            )

    raise FileNotFoundError(
        f"No unique source file for {item['dataset_id']} "
        f"(observed={item.get('observed_filename')!r}, "
        f"canonical={item.get('canonical_filename')!r})"
    )

resolved = {}
errors = []

for dataset_id, item in json_by_id.items():
    try:
        path = resolve_dataset(item)

        if path is None:
            continue

        resolved[dataset_id] = path.relative_to(ROOT).as_posix()
    except (RuntimeError, FileNotFoundError, ValueError) as exc:
        errors.append(str(exc))

if errors:
    print("No manifest files were changed. Resolve these entries first:")
    for error in errors:
        print(f" - {error}")
    raise SystemExit(1)

changes = []
for dataset_id, relative_path in resolved.items():
    json_item = json_by_id[dataset_id]
    csv_row = csv_by_id[dataset_id]

    old_json_path = json_item["raw_path"]
    old_csv_path = csv_row.get("raw_path", "")

    if old_json_path != relative_path or old_csv_path != relative_path:
        changes.append(
            (dataset_id, old_json_path, old_csv_path, relative_path)
        )

# Back up both manifests before writing.
shutil.copy2(JSON_PATH, JSON_PATH.with_suffix(".json.bak"))
shutil.copy2(CSV_PATH, CSV_PATH.with_suffix(".csv.bak"))

for dataset_id, relative_path in resolved.items():
    json_by_id[dataset_id]["raw_path"] = relative_path
    csv_by_id[dataset_id]["raw_path"] = relative_path

with JSON_PATH.open("w", encoding="utf-8", newline="\n") as f:
    json.dump(manifest, f, indent=4, ensure_ascii=False)
    f.write("\n")

with CSV_PATH.open("w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=csv_fields)
    writer.writeheader()
    writer.writerows(csv_rows)

print(f"Resolved manifest entries: {len(resolved)}")
print(f"Path entries changed: {len(changes)}")
for dataset_id, old_json, old_csv, new_path in changes:
    print(f"\n{dataset_id}")
    print(f"  JSON: {old_json} -> {new_path}")
    print(f"  CSV:  {old_csv} -> {new_path}")

print("\nSHA-256 values and dataset metadata were not modified.")
print("Backups: dataset_manifest.json.bak and dataset_manifest.csv.bak")
