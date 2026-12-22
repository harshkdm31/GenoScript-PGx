import json
from pathlib import Path

import pytest

from src.data.manifest import (
    ManifestError,
    load_manifest,
    resolve_dataset_path,
    sha256_file,
    verify_dataset_file,
)


def test_load_manifest_accepts_a_valid_manifest(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"datasets": [{
        "dataset_id": "genes", "format": "tsv", "raw_path": "data/genes.tsv"
    }]}), encoding="utf-8")
    assert load_manifest(path)["datasets"][0]["dataset_id"] == "genes"


def test_load_manifest_rejects_duplicate_dataset_ids(tmp_path):
    path = tmp_path / "manifest.json"
    entry = {"dataset_id": "genes", "format": "tsv", "raw_path": "genes.tsv"}
    path.write_text(json.dumps({"datasets": [entry, entry]}), encoding="utf-8")
    with pytest.raises(ManifestError, match="Duplicate dataset_id"):
        load_manifest(path)


def test_resolve_dataset_path_prevents_path_traversal(tmp_path):
    with pytest.raises(ManifestError, match="escapes project root"):
        resolve_dataset_path({"raw_path": "../outside.tsv"}, tmp_path)


def test_hash_and_verification_report(tmp_path):
    data_path = tmp_path / "genes.tsv"
    data_path.write_text("id\tname\n001\tCYP2C9\n", encoding="utf-8")
    entry = {
        "dataset_id": "genes", "format": "tsv", "raw_path": "genes.tsv",
        "sha256": sha256_file(data_path),
    }
    report = verify_dataset_file(entry, tmp_path)
    assert report["exists"] is True
    assert report["hash_matches"] is True


def test_committed_manifest_has_unique_ids_and_supported_formats():
    root = Path(__file__).resolve().parents[1]
    manifest = load_manifest(root / "data/manifests/dataset_manifest.json")
    assert len(manifest["datasets"]) >= 40
    assert len({row["dataset_id"] for row in manifest["datasets"]}) == len(manifest["datasets"])
    assert all(row["format"] in {"tsv", "xlsx", "xlsm", "csv", "json", "gap_record"} for row in manifest["datasets"])
