"""READ-ONLY. Inspects the pre-existing orphaned storage folders found by
verify_cleanup_integrity.py (folders under uploads/ with no matching Upload
row in the DB) - to characterize them before anyone decides whether to
delete. Does not delete anything.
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


def _walk(bucket, prefix: str) -> list[dict]:
    out = []
    for entry in bucket.list(path=prefix):
        name = entry.get("name")
        full = f"{prefix}/{name}" if prefix else name
        if entry.get("id") is None:
            out.extend(_walk(bucket, full))
        else:
            out.append({"key": full, "created_at": entry.get("created_at"), "size": (entry.get("metadata") or {}).get("size")})
    return out


def main() -> int:
    bucket = _bucket()
    for uid in ORPHAN_IDS:
        objs = _walk(bucket, f"uploads/{uid}")
        total_size = sum(o["size"] or 0 for o in objs)
        earliest = min((o["created_at"] for o in objs if o["created_at"]), default=None)
        subfolders = sorted({o["key"].split("/")[2] for o in objs if len(o["key"].split("/")) > 2})
        print(f"uploads/{uid}: {len(objs)} object(s), ~{total_size/1024:.0f} KB, subfolders={subfolders}, earliest={earliest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
