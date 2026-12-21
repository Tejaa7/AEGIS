"""Validate AEGIS JSONL dataset manifests using only Python standard libraries.

Usage: python scripts/validate_dataset_manifest.py data/manifests/example.jsonl
"""

from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
import sys
from collections import Counter, defaultdict


ALLOWED_MODALITIES = {"IMAGE", "VIDEO", "AUDIO"}
ALLOWED_LABELS = {"REAL", "FAKE"}
ALLOWED_SPLITS = {"train", "validation", "test"}
REQUIRED = {"sample_id", "relative_path", "modality", "label", "split", "dataset_id", "source_id"}


def fail(message: str) -> None:
    raise ValueError(message)


def validate_record(record: object, line_number: int) -> dict[str, object]:
    if not isinstance(record, dict):
        fail(f"line {line_number}: record must be a JSON object")
    missing = REQUIRED.difference(record)
    if missing:
        fail(f"line {line_number}: missing required fields: {', '.join(sorted(missing))}")
    path = record["relative_path"]
    if not isinstance(path, str) or not path or Path(path).is_absolute() or ".." in PurePosixPath(path).parts:
        fail(f"line {line_number}: relative_path must be a non-traversing relative path")
    if record["modality"] not in ALLOWED_MODALITIES:
        fail(f"line {line_number}: unsupported modality")
    if record["label"] not in ALLOWED_LABELS:
        fail(f"line {line_number}: label must be REAL or FAKE")
    if record["split"] not in ALLOWED_SPLITS:
        fail(f"line {line_number}: split must be train, validation, or test")
    for field in REQUIRED - {"relative_path", "modality", "label", "split"}:
        if not isinstance(record[field], str) or not record[field].strip():
            fail(f"line {line_number}: {field} must be a non-empty string")
    return record


def main(path_text: str) -> int:
    manifest_path = Path(path_text)
    if not manifest_path.is_file():
        fail("manifest file does not exist")
    sample_ids: set[str] = set()
    source_splits: dict[str, set[str]] = defaultdict(set)
    counts: Counter[tuple[str, str, str]] = Counter()
    with manifest_path.open("r", encoding="utf-8") as manifest:
        for line_number, line in enumerate(manifest, 1):
            if not line.strip():
                continue
            try:
                record = validate_record(json.loads(line), line_number)
            except json.JSONDecodeError as error:
                fail(f"line {line_number}: invalid JSON ({error.msg})")
            sample_id = str(record["sample_id"])
            if sample_id in sample_ids:
                fail(f"line {line_number}: duplicate sample_id: {sample_id}")
            sample_ids.add(sample_id)
            source_splits[str(record["source_id"])].add(str(record["split"]))
            counts[(str(record["dataset_id"]), str(record["modality"]), str(record["label"]))] += 1
    if not sample_ids:
        fail("manifest contains no records")
    leaked_sources = sorted(source for source, splits in source_splits.items() if len(splits) > 1)
    if leaked_sources:
        fail(f"source leakage: {len(leaked_sources)} source_id values appear in more than one split")
    print(f"VALID: {len(sample_ids)} records; no source leakage detected")
    for key, count in sorted(counts.items()):
        print(f"  dataset={key[0]} modality={key[1]} label={key[2]} count={count}")
    return 0


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError("usage: python scripts/validate_dataset_manifest.py <manifest.jsonl>")
        raise SystemExit(main(sys.argv[1]))
    except ValueError as error:
        print(f"INVALID: {error}", file=sys.stderr)
        raise SystemExit(1)
