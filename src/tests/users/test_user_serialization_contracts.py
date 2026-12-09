# -*- coding: utf-8 -*-
# Copyright (C) 2026 BIRU
#
# This file is part of Tenzu.
#
# Tenzu is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License, or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
# See the GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.
#
# You can contact BIRU at ask@biru.sh
"""Contract tests for the user/auth serialization boundary.

These tests pin the observable shape of the serializers used by public APIs:
exact field sets, camelCase aliases, avatar URL behavior, and the fields that
must never be serialized. They are intentionally implementation-agnostic:
assertions only use ``model_validate``/``model_dump`` and the public models.
"""

import pytest
from pydantic import ValidationError

from auth.serializers import AuthConfigSerializer
from configurations.conf import settings
from tests.utils import factories as f
from users import serializers

USER_NESTED_FIELDS = {"id", "username", "full_name", "color", "email", "avatar"}
USER_SELF_EXTRA_FIELDS = {"lang", "auto_save_message_is_read"}
FORBIDDEN_USER_FIELDS = {
    "password",
    "is_superuser",
    "is_staff",
    "last_login",
    "groups",
    "user_permissions",
}


def _user():
    """Build an unsaved user; avatar=None keeps the payload deterministic."""
    return f.build_user(avatar=None)


def test_user_nested_serializer_exact_field_contract():
    data = serializers.UserNestedSerializer.model_validate(_user())

    assert set(data.model_dump().keys()) == USER_NESTED_FIELDS


def test_user_nested_serializer_forbidden_fields():
    data = serializers.UserNestedSerializer.model_validate(_user())

    dumped = set(data.model_dump().keys())
    assert dumped.isdisjoint(FORBIDDEN_USER_FIELDS)


def test_user_nested_serializer_camel_case_aliases():
    data = serializers.UserNestedSerializer.model_validate(_user())

    dumped = data.model_dump(by_alias=True)
    assert "fullName" in dumped
    assert "full_name" not in dumped


def test_user_serializer_adds_preferences_contract():
    data = serializers.UserSerializer.model_validate(_user())

    assert set(data.model_dump().keys()) == USER_NESTED_FIELDS | USER_SELF_EXTRA_FIELDS
    dumped = data.model_dump(by_alias=True)
    assert "autoSaveMessageIsRead" in dumped
    assert isinstance(dumped["autoSaveMessageIsRead"], bool)


def test_user_avatar_url_contract():
    user = f.build_user(avatar=f.build_image_file())

    data = serializers.UserNestedSerializer.model_validate(user)

    assert data.avatar is not None
    assert str(data.avatar).startswith(str(settings.BACKEND_URL))


def test_user_avatar_none_contract():
    data = serializers.UserAvatarBaseSerializer(avatar=None)

    assert data.avatar is None


def test_user_nested_serializer_rejects_invalid_email():
    payload = serializers.UserNestedSerializer.model_validate(_user()).model_dump()
    payload["email"] = "not-an-email"

    with pytest.raises(ValidationError):
        serializers.UserNestedSerializer(**payload)


def test_auth_config_contract():
    data = AuthConfigSerializer(
        socialaccount={"providers": [{"id": "gitlab", "name": "GitLab"}]}
    )

    dumped = data.model_dump()
    provider = dumped["socialaccount"]["providers"][0]
    assert provider["id"] == "gitlab"
    assert provider["name"] == "GitLab"
    assert provider["client_id"] is None
    assert "client_secret" not in provider
