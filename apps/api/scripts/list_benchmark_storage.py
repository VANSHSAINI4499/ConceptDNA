"""READ-ONLY. Lists (does not delete) every storage object under
uploads/{id}/ for the 7 confirmed-benchmark upload IDs, recursing into the
source/pages/crops subfolders Supabase Storage's list() doesn't flatten.

    python -m scripts.list_benchmark_storage
"""

import sys

from app.core.config import get_settings
from app.core.storage import _bucket  # internal, read-only use only

BENCHMARK_UPLOAD_IDS = [
    "4a4fe204-3512-48d8-b62c-0b0fb5be0ff5",
    "23db3762-7822-4a00-9ae1-c2c2fbabde10",
    "9871be4b-1177-4b42-baa1-492eafca8e71",
    "24dbaa4c-7195-4846-bda7-c075ffbcb7ef",
    "7e73b8cf-d811-40f7-b36f-6a33348fa53c",
    "6da8d846-a3ac-4dd8-b035-81fdf812bd09",
    "74b72950-4d46-4637-b4f0-800d8999931e",
]


def _walk(bucket, prefix: str) -> list[str]:
    keys = []
    for entry in bucket.list(path=prefix):
        name = entry.get("name")
        full = f"{prefix}/{name}" if prefix else name
        # Supabase Storage folders come back as entries with id=None
        if entry.get("id") is None:
            keys.extend(_walk(bucket, full))
        else:
            keys.append(full)
    return keys


def main() -> int:
    get_settings().require("supabase_url", "supabase_service_role_key", "supabase_storage_bucket")
    bucket = _bucket()
    total = 0
    for uid in BENCHMARK_UPLOAD_IDS:
        keys = _walk(bucket, f"uploads/{uid}")
        total += len(keys)
        print(f"uploads/{uid}: {len(keys)} object(s)")
        for k in keys[:3]:
            print(f"    {k}")
        if len(keys) > 3:
            print(f"    ... and {len(keys) - 3} more")
    print(f"\nTotal storage objects across all benchmark uploads: {total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
