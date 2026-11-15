from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_streamlit_workflow_displays_real_and_unmatched_evidence():
    script = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"
    app = AppTest.from_file(script, default_timeout=30).run()
    app.text_input[0].set_value("CYP2C9")
    app.text_input[2].set_value("warfarin")
    app.button[0].click().run()
    assert not app.exception
    assert any("Explicit matching ClinPGx evidence found" in item.value for item in app.success)

    app.text_input[0].set_value("CYP999")
    app.text_input[2].set_value("not-a-clinpgx-drug")
    app.button[0].click().run()
    assert not app.exception
    assert any("No matching record" in item.value for item in app.warning)
