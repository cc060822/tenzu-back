#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Dump a deterministic JSON snapshot of the user/auth serializers.

Run inside the Tenzu development environment (or with the same settings and
dependencies available):

    python scripts/serialization_snapshot.py --out /tmp/serialization-before.json

The snapshot is intentionally small and stable: one unsaved user with no
avatar, plus the default auth configuration. It is used to prove that a
behavior-preserving refactor did not change the wire shape.
"""

import argparse
import json
import os
import sys
import uuid


def build_snapshot() -> dict:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "configurations.conf.settings")

    import django

    django.setup()

    from auth.serializers import AuthConfigSerializer
    from tests.utils import factories as f
    from users import serializers

    user = f.build_user(
        id=uuid.UUID("00000000-0000-4000-8000-000000000001"),
        username="snapshot-user",
        email="snapshot@example.com",
        full_name="Snapshot User",
        color=1,
        avatar=None,
    )
    nested = serializers.UserNestedSerializer.model_validate(user)
    self_serializer = serializers.UserSerializer.model_validate(user)

    auth_config = AuthConfigSerializer(
        socialaccount={"providers": [{"id": "gitlab", "name": "GitLab"}]}
    )

    return {
        "user_nested": nested.model_dump(by_alias=True),
        "user_self": self_serializer.model_dump(by_alias=True),
        "auth_config": auth_config.model_dump(by_alias=True),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        default="-",
        help="Output path, or '-' for stdout (default: -).",
    )
    args = parser.parse_args()

    snapshot = build_snapshot()
    text = json.dumps(snapshot, ensure_ascii=False, indent=2, sort_keys=True)

    if args.out == "-":
        sys.stdout.write(text + "\n")
    else:
        with open(args.out, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
