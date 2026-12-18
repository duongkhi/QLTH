# tests/test_ui_refinements.py
from pathlib import Path

from streamlit.testing.v1 import AppTest


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_main_no_longer_uses_javascript_font_scaling():
    source = (PROJECT_ROOT / "main.py").read_text(encoding="utf-8")
    assert "applyResponsiveFont" not in source
    assert "root.style.fontSize" not in source
    assert "static/style.css" in source


def test_css_has_single_refinement_layer_and_balanced_braces():
    source = (PROJECT_ROOT / "static" / "style.css").read_text(encoding="utf-8")
    assert source.count("UI REFINEMENTS") == 1
    assert "--font-size-base: 16px" in source
    assert "min-height: 44px" in source
    assert source.count("{") == source.count("}")


def test_public_header_contains_avatar_of_target_profile():
    target_data = {
        "ho_va_ten": "Nguyen Van B",
        "hoc_vi": "Tiến sĩ",
        "_avatar_b64": "target-avatar",
    }

    def render(data):
        import ui.profile_ui as profile_ui
        import user_service
        from config import UserContext

        profile_ui.load_user_profile = lambda key: data
        user_service.load_auth_config = lambda: {
            "users": {"target": {"own_profile": "targetUser", "role": "user"}}
        }
        ctx = UserContext(
            username="current",
            record={"role": "user"},
            role="user",
            own_profile="currentUser",
        )
        profile_ui.render_public_profile(ctx, "targetUser")

    at = AppTest.from_function(render, kwargs={"data": target_data})
    at.run()
    assert not at.exception
    headers = [
        item.value for item in at.markdown
        if 'class="profile-header"' in item.value
    ]
    assert len(headers) == 1
    assert "target-avatar" in headers[0]
    assert "Nguyen Van B" in headers[0]
    assert 'class="profile-avatar"' in headers[0]
    assert 'class="profile-identity"' in headers[0]
