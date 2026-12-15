"""Public demo coverage, enabled with the dashboard extra."""

import pytest

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest


def test_session_review_and_switching_cases():
    app = AppTest.from_file("../dashboard/app.py", default_timeout=30).run()
    assert not app.exception
    draft = app.session_state.result
    assert draft.missing_information
    app.button[0].click().run()
    assert app.session_state.result.reviewer_decision.decision == "REQUEST_MORE_INFORMATION"
    assert app.session_state.result.findings == draft.findings
    second = AppTest.from_file("../dashboard/app.py", default_timeout=30).run()
    assert second.session_state.result == draft
    app.button[0].click().run()
    assert app.session_state.result == draft
    app.segmented_control[0].set_value("Documented onset").run()
    assert app.session_state.result.recommendation == "READY_FOR_REVIEW"
    app.button[0].click().run()
    assert app.session_state.result.reviewer_decision.decision == "APPROVE_DRAFT"
    app.segmented_control[0].set_value("Conflicting dates").run()
    assert app.session_state.result.reviewer_decision is None
    assert "Reconcile" in app.session_state.result.missing_information[0]
    assert not app.exception


def test_visitor_guidance_and_conflicting_dates():
    app = AppTest.from_file("../dashboard/app.py", default_timeout=30).run()
    assert app.expander[0].label == "How to use this demo"
    assert app.expander[-1].label.startswith("Technical details")
    assert "no start date" in " ".join(m.value for m in app.markdown)
    app.radio[0].set_value("Approve draft").run()
    assert any("unresolved" in warning.value for warning in app.warning)
    app.segmented_control[0].set_value("Documented onset").run()
    assert any("15 Sep 2026" in m.value for m in app.markdown)
    app.segmented_control[0].set_value("Conflicting dates").run()
    assert any("15 Sep 2026" in m.value and "01 Aug 2026" in m.value for m in app.markdown)
    assert app.radio[0].value == "Return for correction"
    before = app.session_state.result.findings
    app.button[0].click().run()
    assert not app.exception
    assert app.session_state.result.findings == before
    assert app.session_state.result.reviewer_decision.decision == "RETURN_FOR_CORRECTION"
    assert any("correct any errors" in m.value for m in app.markdown)
    assert not app.radio


def test_switching_unsubmitted_cases_starts_a_fresh_review():
    app = AppTest.from_file("../dashboard/app.py", default_timeout=30).run()
    first_key = app.radio[0].key
    app.segmented_control[0].set_value("Documented onset").run()
    assert app.radio[0].value == "Approve draft"
    app.segmented_control[0].set_value("Conflicting dates").run()
    assert app.radio[0].key != first_key
    assert app.radio[0].value == "Return for correction"
    app.button[0].click().run()
    assert app.session_state.result.reviewer_decision.decision == "RETURN_FOR_CORRECTION"
    app.button[0].click().run()
    app.radio[0].set_value("Request more information").run()
    app.button[0].click().run()
    assert app.session_state.result.reviewer_decision.decision == "REQUEST_MORE_INFORMATION"
    assert not app.exception
