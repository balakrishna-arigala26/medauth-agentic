"""Session-only public demonstration using fixed fictional cases."""

import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory

import streamlit as st
from langgraph.types import Command

from medauth.workflow.graph import build_workflow

ROOT = Path(__file__).resolve().parents[1]
CASES = {
    "Missing onset": {},
    "Documented onset": {"onsetDateTime": "2026-09-15"},
    "Conflicting dates": {"onsetDateTime": "2026-09-15", "onsetPeriod": {"start": "2026-08-01"}},
}
ACTIONS = {
    "Request more information": "REQUEST_MORE_INFORMATION",
    "Return for correction": "RETURN_FOR_CORRECTION",
    "Approve draft": "APPROVE_DRAFT",
}
TITLES = {
    "symptom-timing": "Symptom timing",
    "clinical-reason": "Clinical reason",
    "requested-service": "Requested service",
}
CONFIG = {"configurable": {"thread_id": "demo"}}


def start(case):
    with TemporaryDirectory() as folder:
        fixtures = copytree(ROOT / "data/synthetic_fhir", Path(folder) / "fixtures")
        condition = fixtures / "condition.json"
        condition.write_text(json.dumps({**json.loads(condition.read_text()), **CASES[case]}))
        graph = build_workflow(
            fixture_dir=fixtures,
            policy_paths=(ROOT / "knee_mri_policy.json", ROOT / "hearing_test_policy.json"),
        )
        output = graph.invoke(
            {
                "request_id": f"SYN-DEMO-{list(CASES).index(case) + 1}",
                "patient_reference": "Patient/patient-demo-001",
            },
            config=CONFIG,
            version="v2",
        )
    return graph, output.value["result"]


st.set_page_config(page_title="MedAuth · Evidence review", page_icon=":material/fact_check:", layout="wide")
st.html("""
<style>
.block-container {max-width:1100px;padding-top:3.6rem;padding-bottom:2rem}
.hero {background:linear-gradient(112deg,#102e42,#105557);color:white;border-radius:18px;
padding:24px 30px;display:flex;align-items:center;justify-content:space-between;gap:12px}
.eyebrow {color:#99e7d6;font:700 12px system-ui;letter-spacing:2px}
.hero strong {display:block;font:650 clamp(24px,4vw,36px) system-ui;letter-spacing:-1px;margin:8px 0}
.hero small {color:#d2e7ed;font:14px system-ui}
.ring {--mint:#82e8cf;background:conic-gradient(var(--mint) var(--score),#ffffff25 0);
padding:6px;border-radius:50%;flex:none}
.ring div {background:#124b51;border-radius:50%;width:94px;height:94px;display:grid;place-content:center;
text-align:center;color:white;font:600 25px system-ui}
.ring span {font:12px system-ui;color:#cdf7ef}
@media(max-width:540px){.hero{padding:18px 14px}.ring div{width:68px;height:68px;font-size:19px}}
</style>""")
case = st.segmented_control("Synthetic case", list(CASES), default="Missing onset", required=True)
if st.session_state.get("case") != case:
    st.session_state.graph, st.session_state.result = start(case)
    st.session_state.case = case
    st.session_state.pop("choice", None)
result = st.session_state.result
if result.status == "FAILED":
    st.error("The synthetic case could not be loaded.")
    st.stop()
met = sum(f.status == "MET" for f in result.findings)
total = len(result.findings)
st.html(f"""
<div class="hero">
<div><div class="eyebrow">MEDAUTH &nbsp; / &nbsp; SYNTHETIC DEMO</div>
<strong>Knee MRI evidence review</strong>
<small>{result.request_id} &nbsp; · &nbsp; Alex Example &nbsp; · &nbsp; FHIR R4</small></div>
<div class="ring" style="--score:{100 * met / total}%"><div>{met} / {total}<span>criteria met</span></div></div>""")
st.caption("Compare the three cases above. Each uses fictional data and a simulated reviewer.")
left, right = st.columns([1.55, 1], gap="large")
with left:
    st.subheader("Policy checklist")
    for finding in result.findings:
        policy = finding.policy
        complete = finding.status == "MET"
        with st.container(border=True):
            badge = ":green-badge[Met]" if complete else ":orange-badge[Insufficient evidence]"
            st.markdown(f"**{TITLES[policy.criterion_id]}** &nbsp; {badge}")
            st.write(finding.criterion_text)
            for item in finding.evidence:
                st.markdown(f"**{item.value}**")
                st.caption(f"{item.source.resource} → {item.source.field_path}")
            if finding.missing_information:
                if case == "Conflicting dates":
                    st.caption("Condition.onsetDateTime = 2026-09-15 · onsetPeriod.start = 2026-08-01")
                else:
                    st.caption("Condition.onsetDateTime is absent.")
            st.caption(f"{policy.policy_id} · v{policy.version} · {policy.section} · {policy.criterion_id}")
with right:
    st.subheader("Human review")
    with st.container(border=True):
        if result.missing_information:
            st.warning(result.missing_information[0], icon=":material/info:")
        else:
            st.success("All three criteria have supporting evidence.", icon=":material/check_circle:")
        if result.reviewer_decision:
            st.success("Review completed")
            st.write(result.reviewer_decision.decision.replace("_", " ").capitalize())
        else:
            options = list(ACTIONS) if met < total else list(reversed(ACTIONS))
            choice = st.radio("Simulated action", options, key="choice")
            if st.button("Record review", type="primary", width="stretch"):
                output = st.session_state.graph.invoke(
                    Command(resume={"decision": ACTIONS[choice]}), config=CONFIG, version="v2"
                )
                st.session_state.result = output.value["result"]
                st.rerun()
        if st.button("Reset case", width="stretch"):
            del st.session_state.case
            st.rerun()
        st.caption(
            "Actions stay in this session. Switching cases resets the review. No coverage decision is made."
        )
    with st.expander("Inspect workflow JSON"):
        st.json(result.model_dump(mode="json"), expanded=1)
    st.markdown("[View source and architecture ↗](https://github.com/balakrishna-arigala26/medauth-agentic)")
