from app.auth.permissions import ALL_PERMISSIONS, DEFAULT_USER_PERMISSIONS, effective_permissions


def test_admin_has_everything() -> None:
    assert effective_permissions("admin", []) == set(ALL_PERMISSIONS)


def test_user_has_only_granted_known_permissions() -> None:
    assert effective_permissions("user", ["script.generate", "bogus"]) == {"script.generate"}


def test_default_user_permissions_are_known() -> None:
    assert set(DEFAULT_USER_PERMISSIONS) <= set(ALL_PERMISSIONS)
    assert "users.manage" not in DEFAULT_USER_PERMISSIONS
