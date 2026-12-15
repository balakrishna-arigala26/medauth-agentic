"""Session-only public demonstration using fixed fictional cases."""

import json
from datetime import date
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
    "symptom-timing": "When did the pain start?",
    "clinical-reason": "Why was the scan requested?",
    "requested-service": "Which scan was requested?",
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


SUGGESTIONS = {
    "Missing onset": "Request more information",
    "Documented onset": "Approve draft",
    "Conflicting dates": "Return for correction",
}
NEXT_STEPS = {
    "Request more information": "The next step would be to ask the clinic for supporting details.",
    "Return for correction": "The clinic would check the record and correct any errors before another review.",
    "Approve draft": "The clinic could prepare the draft for submission. The insurer still decides coverage.",
}


def timing_summary(case):
    fields = CASES[case]
    if not fields:
        return "The record gives no start date or duration for the knee pain."
    onset = date.fromisoformat(fields["onsetDateTime"]).strftime("%d %b %Y")
    if "onsetPeriod" in fields:
        other = date.fromisoformat(fields["onsetPeriod"]["start"]).strftime("%d %b %Y")
        return f"Two entries disagree. One says {onset} and the other says {other}."
    return f"The record says the pain began on {onset}."


def show_steps(done):
    stages = ["Case selected", "Evidence checked", "Review recorded" if done else "Your review"]
    items = "".join(
        f'<li class="{"done" if i < 3 or done else "current"}">'
        f"<span>{'✓' if i < 3 or done else i}</span>{label}</li>"
        for i, label in enumerate(stages, 1)
    )
    st.html(f'<ol class="steps" aria-label="Review progress">{items}</ol>')


st.set_page_config(page_title="MedAuth · Evidence review", page_icon=":material/fact_check:", layout="wide")
st.html("""
<style>
.block-container {max-width:1100px;padding-top:3.6rem;padding-bottom:2rem}
.hero {background:linear-gradient(112deg,#102e42,#105557);color:white;border-radius:18px;
padding:24px 30px;display:flex;align-items:center;justify-content:space-between;gap:12px}
.eyebrow {color:#99e7d6;font:700 12px system-ui;letter-spacing:2px}
.hero strong {display:block;font:650 clamp(24px,4vw,36px) system-ui;letter-spacing:-1px;margin:8px 0}
.hero small {display:block;max-width:600px;color:#e3f2f5;font:16px/1.45 system-ui}
.steps {display:flex;align-items:center;list-style:none;margin:0!important;padding:0!important}
.steps li {display:flex;align-items:center;gap:7px;margin:0;font:600 14px system-ui}
.steps li:not(:last-child){flex:1}
.steps li:not(:last-child)::after{content:"";flex:1;height:1px;background:#9ebbbd;margin:0 10px}
.steps span{display:grid;place-items:center;flex:none;border-radius:50%;width:25px;height:25px;
color:white;background:#087567}
.steps .current span{background:#ffdf97;color:#643800}
@media(max-width:620px){.steps li{font-size:12px;flex-direction:column;text-align:center;flex:1}
.steps li:not(:last-child)::after{display:none}.hero small{font-size:14px}}
.ring {--mint:#82e8cf;background:conic-gradient(var(--mint) var(--score),#ffffff25 0);
padding:6px;border-radius:50%;flex:none}
.ring div {background:#124b51;border-radius:50%;width:94px;height:94px;display:grid;place-content:center;
text-align:center;color:white;font:600 25px system-ui}
.ring span {font:12px system-ui;color:#cdf7ef}
@media(max-width:540px){.hero{padding:18px 14px}.ring div{width:68px;height:68px;font-size:19px}}
</style>""")
hero = st.empty()
with st.expander("How to use this demo", expanded=False):
    st.markdown(
        "1. **Pick a case.** Each shows the same fictional MRI request with different timing information.\n"
        "2. **Check the evidence.** Look for a missing date or two dates that disagree. "
        "Open a source to see what the record says.\n"
        "3. **Choose an action** and select **Record review**. Switch cases to try again."
    )
    st.caption(
        "Prior authorization means asking an insurer for approval before a service. "
        "Onset means when symptoms began. This demo uses a fictional checklist and sends nothing."
    )
case = st.segmented_control(
    "Choose a case",
    list(CASES),
    default="Missing onset",
    required=True,
    format_func=lambda label: {"Missing onset": "Missing date", "Documented onset": "Date recorded"}.get(
        label, label
    ),
)
if st.session_state.get("case") != case:
    st.session_state.graph, st.session_state.result = start(case)
    st.session_state.case = case
    st.session_state.round_id = st.session_state.get("round_id", 0) + 1
review_key = f"{case}-{st.session_state.round_id}"
result = st.session_state.result
if result.status == "FAILED":
    st.error("The synthetic case could not be loaded.")
    st.stop()
met = sum(f.status == "MET" for f in result.findings)
total = len(result.findings)
hero.html(f"""
<div class="hero">
<div><div class="eyebrow">MEDAUTH &nbsp; / &nbsp; FICTIONAL CASE</div>
<strong role="heading" aria-level="1">Knee MRI review</strong>
<small>Alex Example has knee pain. A doctor requested an MRI.
Check whether the clinic has enough information to send the request to the insurer.</small></div>
<div class="ring" style="--score:{100 * met / total}%"><div>{met} / {total}<span>criteria met</span></div></div>""")
show_steps(bool(result.reviewer_decision))
left, right = st.columns([1.4, 1], gap="medium")
with left:
    st.subheader("Policy checklist")
    for finding in result.findings:
        policy = finding.policy
        with st.container(border=True):
            badge = ":green-badge[Met]" if finding.status == "MET" else ":orange-badge[Needs clarification]"
            st.markdown(f"**{TITLES[policy.criterion_id]}** &nbsp; {badge}")
            if policy.criterion_id == "symptom-timing":
                st.write(timing_summary(case))
            elif finding.evidence:
                value = finding.evidence[0].value.removeprefix("Synthetic example: ")
                st.write(value[0].upper() + value[1:])
            with st.expander("View policy and source"):
                st.write(finding.criterion_text)
                st.caption(
                    f"{policy.policy_id} · v{policy.version} · {policy.section} · {policy.criterion_id}"
                )
                for item in finding.evidence:
                    st.markdown(f"**{item.value}**")
                    st.caption(f"{item.source.resource} → {item.source.field_path}")
                if finding.missing_information:
                    if case == "Conflicting dates":
                        st.json(CASES[case])
                    else:
                        st.caption("The condition record has no onsetDateTime field.")
with right:
    st.subheader("Human review")
    with st.container(border=True):
        if result.reviewer_decision:
            action = next(k for k, v in ACTIONS.items() if v == result.reviewer_decision.decision)
            st.success("Review completed", icon=":material/check_circle:")
            st.markdown(f"**Your action** · {action}")
            st.write(NEXT_STEPS[action])
            st.caption(
                "The checklist still reflects the original record. Recording a review does not approve coverage."
            )
        else:
            if result.missing_information:
                reason = (
                    "Ask the clinic to verify which start date is correct."
                    if case == "Conflicting dates"
                    else "Ask when the pain began or how long it lasted. Missing information isn’t a denial."
                )
                st.warning(reason, icon=":material/info:")
            else:
                st.success("All three items are documented. The draft is ready for review.")
            suggested = SUGGESTIONS[case]
            options = list(ACTIONS)
            choice = st.radio(
                "Choose a simulated action",
                options,
                index=options.index(suggested),
                key=f"choice-{review_key}",
            )
            st.caption(NEXT_STEPS[choice])
            if choice == "Approve draft" and result.missing_information:
                st.warning("Approving the draft still leaves the timing question unresolved.")
            if st.button("Record review", type="primary", width="stretch", key=f"record-{review_key}"):
                output = st.session_state.graph.invoke(
                    Command(resume={"decision": ACTIONS[choice]}), config=CONFIG, version="v2"
                )
                st.session_state.result = output.value["result"]
                st.rerun()
        if st.button("Reset case", width="stretch"):
            del st.session_state.case
            st.rerun()
        st.caption("Practice only. Nothing is sent. Reset or switch cases to start again.")
with st.expander("Technical details · FHIR and workflow JSON"):
    st.write(
        "FHIR is a standard for exchanging health records. This example uses fictional FHIR R4 data. "
        "JSON is the structured text below. It shows the policy, source fields and review status."
    )
    st.json(result.model_dump(mode="json"), expanded=1)
    st.markdown("[View source and architecture ↗](https://github.com/balakrishna-arigala26/medauth-agentic)")
