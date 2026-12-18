# tests/test_institute_home.py
from streamlit.testing.v1 import AppTest

import ui.institute_home as institute_home


def _sample_rows():
    return {
        "A": {
            "ho_va_ten": "Nguyen A",
            "so_dien_thoai": "PRIVATE_PHONE",
            "bai_bao_cong_bo": [{
                "ten_cong_trinh": "Quantum paper",
                "nam_cong_bo": "2026",
                "noi_cong_bo": "Journal of Physics",
                "doi": "10.1000/test",
            }],
            "cong_bo": [{
                "title": "Legacy must not be duplicated",
                "year": "2020",
            }],
        },
        "B": {
            "ho_va_ten": "Tran B",
            "cong_bo": [{
                "title": "Quantum paper",
                "year": "2026",
                "source_title": "Journal of Physics",
                "doi": "https://doi.org/10.1000/test",
            }],
        },
        "C": {
            "ho_va_ten": "Le C",
            "bai_bao_cong_bo": [{
                "ten_cong_trinh": "Second paper",
                "nam_cong_bo": "2024",
                "noi_cong_bo": "Communications in Physics",
            }],
        },
    }


def test_aggregate_deduplicates_and_ignores_legacy_when_canonical_exists():
    publications = institute_home.aggregate_publications(_sample_rows())
    assert len(publications) == 2
    quantum = next(item for item in publications if item["title"] == "Quantum paper")
    assert {profile["key"] for profile in quantum["profiles"]} == {"A", "B"}
    assert quantum["doi_url"] == "https://doi.org/10.1000/test"
    assert all(item["title"] != "Legacy must not be duplicated" for item in publications)
    assert "PRIVATE_PHONE" not in str(publications)
    assert all("so_dien_thoai" not in item for item in publications)


def test_filter_by_text_year_author_and_sort():
    publications = institute_home.aggregate_publications(_sample_rows())
    filtered = institute_home.filter_publications(
        publications, query="Communications", year="2024", author="C"
    )
    assert [item["title"] for item in filtered] == ["Second paper"]

    ordered = institute_home.filter_publications(
        publications, sort_mode="Tên A–Z"
    )
    assert [item["title"] for item in ordered] == ["Quantum paper", "Second paper"]


def test_streamlit_home_search_sources_and_profile_link():
    publications = institute_home.aggregate_publications(_sample_rows())

    def render(items):
        import ui.institute_home as home
        from config import UserContext

        home._load_publications = lambda: items
        ctx = UserContext(
            username="",
            record={"role": "guest"},
            role="guest",
            own_profile="",
        )
        home.render_institute_home(ctx)

    at = AppTest.from_function(render, kwargs={"items": publications})
    at.run()
    assert not at.exception
    assert at.title[0].value == "Viện Vật lý"

    link_buttons = at.get("link_button")
    source_urls = {getattr(item, "url", "") for item in link_buttons}
    assert institute_home.IOP_SOURCE_URL in source_urls
    assert institute_home.VAST_INTRO_URL in source_urls
    assert institute_home.VAST_FUNCTIONS_URL in source_urls

    at.text_input(key="institute_pub_search").set_value("Second paper").run()
    visible_markdown = "\n".join(item.value for item in at.markdown)
    assert "Second paper" in visible_markdown
    assert "Quantum paper" not in visible_markdown

    at.text_input(key="institute_pub_search").set_value("").run()
    at.button(key="institute_pub_author_1_A").click().run()
    assert at.session_state["view_mode"] == "public_profile"
    assert at.session_state["viewing_profile"] == "A"
    assert at.query_params["profile"] == "A"
    assert not at.exception


def test_publication_pagination():
    publications = [{
        "title": f"Paper {index:02d}",
        "authors": "",
        "source_title": "Journal",
        "year": "2026",
        "doi": "",
        "doi_url": "",
        "issn": "",
        "category": "",
        "document_type": "",
        "profiles": [{"key": "A", "name": "Nguyen A"}],
    } for index in range(1, 13)]

    def render(items):
        import ui.institute_home as home
        from config import UserContext

        home._load_publications = lambda: items
        home.render_institute_home(UserContext("", {"role": "guest"}, "guest", ""))

    at = AppTest.from_function(render, kwargs={"items": publications})
    at.run()
    assert not at.exception
    initial_markdown = "\n".join(item.value for item in at.markdown)
    assert "Paper 01" in initial_markdown
    assert "Paper 11" not in initial_markdown

    at.button(key="institute_pub_next").click().run()
    second_page_markdown = "\n".join(item.value for item in at.markdown)
    assert at.session_state["institute_pub_page"] == 2
    assert "Paper 11" in second_page_markdown
    assert "Paper 12" in second_page_markdown
    assert "Paper 01" not in second_page_markdown


def test_guest_default_and_sidebar_explore_navigation():
    from config import DEFAULT_PAGE_BY_ROLE, DEFAULTS

    assert DEFAULTS["view_mode"] == "institute_home"
    assert DEFAULT_PAGE_BY_ROLE["guest"] == "institute_home"

    def render():
        import streamlit as st
        import ui.sidebar as sidebar
        from config import UserContext

        st.session_state.setdefault("logged_in", False)
        st.session_state.setdefault("view_mode", "institute_home")
        st.session_state.setdefault("viewing_profile", "A")
        sidebar.render_chat_section = lambda ctx: None
        sidebar.render_sidebar(UserContext("", {"role": "guest"}, "guest", ""))

    at = AppTest.from_function(render)
    at.run(timeout=15)
    assert not at.exception
    at.button(key="nav_public_profile").click().run(timeout=15)
    assert at.session_state["view_mode"] == "public_profile"
    at.button(key="nav_institute_home").click().run(timeout=15)
    assert at.session_state["view_mode"] == "institute_home"


def test_logout_returns_to_institute_home():
    def render():
        import streamlit as st
        import ui.sidebar as sidebar
        from config import UserContext

        st.session_state.setdefault("logged_in", True)
        st.session_state.setdefault("username", "user")
        st.session_state.setdefault("view_mode", "public_profile")
        sidebar.render_chat_section = lambda ctx: None
        sidebar.clear_local_session = lambda: None
        sidebar.render_sidebar(UserContext("user", {"role": "user"}, "user", ""))

    at = AppTest.from_function(render)
    at.run()
    at.button(key="btn_sidebar_logout").click().run()
    assert not at.exception
    assert at.session_state["logged_in"] is False
    assert at.session_state["username"] == ""
    assert at.session_state["view_mode"] == "institute_home"
