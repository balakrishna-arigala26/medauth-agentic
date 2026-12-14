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
