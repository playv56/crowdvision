from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parent.parent / "app.py"


@pytest.fixture
def app():
    return AppTest.from_file(str(APP), default_timeout=90).run()


def open_page(app, name):
    page = next(option for option in app.radio[0].options if name in option)
    return app.radio[0].set_value(page).run()


def headings(app):
    return " ".join(m.value for m in app.markdown)


def test_welcome_has_no_sidebar_controls(app):
    assert not app.exception
    assert not app.sidebar.slider


def test_app_page_shows_controls_and_reacts_to_them(app):
    open_page(app, "App")
    assert not app.exception
    assert [s.label for s in app.sidebar.slider] == [
        "Current Hour",
        "Entry Capacity (%)",
        "Exit Capacity (%)",
    ]
    assert "Operational Directives" in headings(app)
    app.sidebar.slider[0].set_value(3)
    app.sidebar.selectbox[0].set_value("None").run()
    quiet = {m.label: m.value for m in app.metric}
    app.sidebar.slider[0].set_value(20)
    app.sidebar.selectbox[1].set_value("Panic-like").run()
    busy = {m.label: m.value for m in app.metric}
    assert int(busy["Risk Score"].split("/")[0]) > int(quiet["Risk Score"].split("/")[0])


def test_diagnostic_runs_the_model(app):
    open_page(app, "App")

    def confidence():
        return next(m.value for m in app.metric if m.label == "Model Confidence")

    assert confidence() == "Not run"
    app.button[0].click().run()
    assert not app.exception
    assert confidence().endswith("%")


def test_emergency_page_opens(app):
    open_page(app, "Emergency")
    assert not app.exception
    assert "Emergency Mode" in headings(app)
