#!/usr/bin/env python3
"""Decode b64/*.webp.b64 into nft/<num>.webp and build metadata/<num>.json.

Source of truth:
  - b64/<num>-<slug>.webp.b64   single-line base64 WebP images (#1-#2222)
  - trait-plan.csv              traits for #101-#2222
    (#1-#100 predate the plan; their traits are derived from the slug)

Outputs (committed back by the workflow):
  - nft/<num>.webp
  - metadata/<num>.json         ERC-721 / OpenSea style metadata

Config via environment (all optional):
  COLLECTION_NAME   default "Blokki"
  IMAGE_BASE_URL    default "https://blokki.xyz/nft"
  EXTERNAL_URL      default "https://blokki.xyz/"
  SUPPLY            default 2222
"""

import base64
import csv
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COLLECTION_NAME = os.environ.get("COLLECTION_NAME", "Blokki")
IMAGE_BASE_URL = os.environ.get("IMAGE_BASE_URL", "https://blokki.xyz/nft").replace("blokki.fun", "blokki.xyz").rstrip("/")
EXTERNAL_URL = os.environ.get("EXTERNAL_URL", "https://blokki.xyz/").replace("blokki.fun", "blokki.xyz")
SUPPLY = int(os.environ.get("SUPPLY", "2222"))

FILENAME_RE = re.compile(r"^(\d+)-(.+)\.webp\.b64$")


def pretty(value: str) -> str:
    return value.replace("-", " ").title()


def load_trait_plan() -> dict:
    plan = {}
    path = ROOT / "trait-plan.csv"
    if path.exists():
        with path.open(newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                plan[int(row["num"])] = row
    return plan


def write_if_changed(path: Path, data: bytes) -> bool:
    if path.exists() and path.read_bytes() == data:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return True


def build_metadata(num: int, slug: str, plan_row) -> dict:
    attributes = []
    if plan_row:
        for trait_type, key in [
            ("Species", "species"),
            ("Color", "color"),
            ("Headwear", "headwear"),
            ("Glasses", "glasses"),
            ("Outfit", "outfit"),
            ("Expression", "expression"),
        ]:
            attributes.append({"trait_type": trait_type, "value": pretty(plan_row[key])})
        character = f"{pretty(plan_row['color'])} {pretty(plan_row['species'])}"
    else:
        # #1-#100: slug is "<color>-<character>", e.g. "teal-mohawk",
        # "sky-astronaut-cat".
        color, _, character_slug = slug.partition("-")
        character = pretty(character_slug)
        attributes.append({"trait_type": "Character", "value": character})
        attributes.append({"trait_type": "Color", "value": pretty(color)})
        character = f"{pretty(color)} {character}"

    attributes.append({"trait_type": "Background", "value": "Lime Halo"})
    attributes.append({"trait_type": "Shoulder Builder", "value": "Tiny Foreman"})

    return {
        "name": f"{COLLECTION_NAME} #{num}",
        "description": (
            f"{COLLECTION_NAME} #{num} — {character}. One of {SUPPLY:,} "
            "voxel builders standing on a lime-green halo, each watched "
            "over by a tiny foreman on its shoulder."
        ),
        "image": f"{IMAGE_BASE_URL}/{num}.webp",
        "external_url": EXTERNAL_URL,
        "attributes": attributes,
    }


def main() -> int:
    b64_dir = ROOT / "b64"
    entries = {}
    for path in sorted(b64_dir.glob("*.webp.b64")):
        match = FILENAME_RE.match(path.name)
        if not match:
            print(f"ERROR: unexpected filename {path.name}", file=sys.stderr)
            return 1
        num, slug = int(match.group(1)), match.group(2)
        if num in entries:
            print(f"ERROR: duplicate token number {num}", file=sys.stderr)
            return 1
        entries[num] = (slug, path)

    expected = set(range(1, SUPPLY + 1))
    missing = sorted(expected - entries.keys())
    extra = sorted(entries.keys() - expected)
    if missing or extra:
        print(f"ERROR: missing={missing} extra={extra}", file=sys.stderr)
        return 1

    plan = load_trait_plan()
    images_changed = 0
    metadata_changed = 0

    for num in range(1, SUPPLY + 1):
        slug, b64_path = entries[num]
        encoded = b64_path.read_bytes().strip()
        if b"\n" in encoded or b"\r" in encoded:
            print(f"ERROR: {b64_path.name} is not single-line base64", file=sys.stderr)
            return 1
        try:
            image = base64.b64decode(encoded, validate=True)
        except Exception as exc:  # noqa: BLE001 - report and fail the build
            print(f"ERROR: {b64_path.name} does not decode: {exc}", file=sys.stderr)
            return 1
        if len(image) < 12 or image[:4] != b"RIFF" or image[8:12] != b"WEBP":
            print(f"ERROR: {b64_path.name} is not a WebP image", file=sys.stderr)
            return 1

        if write_if_changed(ROOT / "nft" / f"{num}.webp", image):
            images_changed += 1

        metadata = build_metadata(num, slug, plan.get(num))
        payload = (json.dumps(metadata, indent=2, ensure_ascii=False) + "\n").encode()
        if write_if_changed(ROOT / "metadata" / f"{num}.json", payload):
            metadata_changed += 1

    print(
        f"OK: {SUPPLY} tokens verified; "
        f"images written/updated: {images_changed}; "
        f"metadata written/updated: {metadata_changed}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
