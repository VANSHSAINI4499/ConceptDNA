"""Deletes the 10 pre-existing orphaned storage folders under uploads/ that
have no matching Upload row in the DB (found by verify_cleanup_integrity.py,
characterized read-only by inspect_orphan_storage.py). These predate the
benchmark-upload cleanup and are unrelated to it - separate approval given
explicitly before running this.
"""

import sys

from app.core.storage import _bucket

ORPHAN_IDS = [
    "1b81016d-0280-4ca8-848b-de84633052bb",
    "2b813713-4c42-41a5-8f1b-9c82e9e9f14f",
    "33fb629c-864d-491e-94bf-1a35ea232440",
    "aa0f830b-ac08-4556-9400-792787205a1c",
    "af5602de-3d2b-48b2-b84d-3b8ae613ddf3",
    "dd3b1f47-6ebb-4a32-b087-14a70774119e",
    "e4f50ca1-ccb2-4747-9431-4f8be727be46",
    "ee16e771-d414-42ae-9706-b8ef61cdc0fc",
    "ee21451c-6fd5-4d1a-a07f-80c8c52e1be6",
    "live-test-upload",
]


def _walk(bucket, prefix: str) -> list[str]:
    keys = []
    for entry in bucket.list(path=prefix):
        name = entry.get("name")
        full = f"{prefix}/{name}" if prefix else name
        if entry.get("id") is None:
            keys.extend(_walk(bucket, full))
        else:
            keys.append(full)
    return keys


def main() -> int:
    bucket = _bucket()
    all_keys = []
    for uid in ORPHAN_IDS:
        keys = _walk(bucket, f"uploads/{uid}")
        all_keys.extend(keys)

    print(f"Deleting {len(all_keys)} object(s) across {len(ORPHAN_IDS)} orphaned folder(s)...")

    # Supabase Storage remove() takes a list of keys; batch to be safe.
    BATCH = 100
    deleted = 0
    for i in range(0, len(all_keys), BATCH):
        batch = all_keys[i:i + BATCH]
        bucket.remove(batch)
        deleted += len(batch)

    print(f"Deleted {deleted} object(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
