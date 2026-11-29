import os
import json
import sqlite3
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from src.db import init_db, list_projects, create_project, get_project, update_project
from src.ai import generate_text, answer_from_documents, extract_text
from src.deliverables import build_project_plan, build_raid, build_consulting_analysis, build_status_report
from src.ai import get_openai_api_key
from src.reporting import REPORT_TYPES, generate_project_report
from src.report_exports import markdown_to_pdf, markdown_to_docx
from src.db import save_report, list_reports, update_report_status, update_report_content

load_dotenv()
ROOT = Path(__file__).parent
UPLOAD_DIR = ROOT / "data" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

st.set_page_config(page_title="DeliveryPilot AI", page_icon="🧭", layout="wide")
init_db()

st.markdown("""
<style>
.block-container {padding-top: 1.6rem; padding-bottom: 3rem;}
[data-testid="stMetric"] {background: rgba(120,120,120,.07); padding: 14px; border-radius: 12px;}
.hero {padding: 1.2rem 1.4rem; border-radius: 16px; background: linear-gradient(110deg,#102a43,#243b53); color: white; margin-bottom: 1rem;}
.hero p {color:#d9e2ec; margin-bottom:0;}
.small-muted {color: #7b8794; font-size: .85rem;}
</style>
""", unsafe_allow_html=True)

st.sidebar.title("🧭 DeliveryPilot AI")
st.sidebar.caption("Consulting & Project Delivery Copilot")
mode = "AI mode" if get_openai_api_key() else "Demo mode"
st.sidebar.success(f"Running in {mode}")
page = st.sidebar.radio("Workspace", [
    "Overview", "Projects", "Consulting Assistant", "Project Planner",
    "Document Intelligence", "RAID Manager", "Executive Reporting"
])
st.sidebar.divider()
st.sidebar.caption("MVP v1.0 · Streamlit + Python + SQLite")

def project_selector(key="selected_project"):
    projects = list_projects()
    if not projects:
        st.info("Create a project first in the Projects workspace.")
        return None
    options = {f'{p["name"]} · {p["client"] or "No client"}': p["id"] for p in projects}
    label = st.selectbox("Select project", list(options.keys()), key=key)
    return get_project(options[label])

def show_download(text, filename, label="Download as Markdown"):
    st.download_button(label, data=text.encode("utf-8"), file_name=filename, mime="text/markdown")

if page == "Overview":
    st.markdown('<div class="hero"><h1>DeliveryPilot AI</h1><p>Your AI workspace for consulting, planning and project delivery governance.</p></div>', unsafe_allow_html=True)
    projects = list_projects()
    active = [p for p in projects if p["status"] == "Active"]
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Total projects", len(projects))
    c2.metric("Active projects", len(active))
    c3.metric("At-risk projects", sum(1 for p in projects if p["health"] == "Red"))
    c4.metric("Completed projects", sum(1 for p in projects if p["status"] == "Completed"))
    st.subheader("Your delivery workspace")
    st.write("Use the navigation panel to create a project, analyze a client problem, generate a delivery plan, manage RAID items and prepare executive reporting.")
    if projects:
        df = pd.DataFrame(projects)
        st.dataframe(df[["name","client","status","health","start_date","end_date"]], use_container_width=True, hide_index=True)
    else:
        st.info("There are no projects yet. Open **Projects** to create your first project.")
    st.subheader("Suggested workflow")
    cols = st.columns(4)
    for col, title, desc in zip(cols, ["1. Create","2. Analyze","3. Plan","4. Govern"], [
        "Set up the client engagement and project context.",
        "Upload source documents and understand the problem.",
        "Generate workstreams, milestones and a delivery roadmap.",
        "Track RAID, progress and executive status."
    ]):
        with col:
            st.markdown(f"**{title}**")
            st.caption(desc)

elif page == "Projects":
    st.title("Project portfolio")
    with st.expander("＋ Create a new project", expanded=not bool(list_projects())):
        with st.form("new_project"):
            name = st.text_input("Project name", placeholder="ERP Transformation")
            client = st.text_input("Client / organization", placeholder="Example Manufacturing Ltd.")
            objective = st.text_area("Business objective", placeholder="What outcome should this project deliver?")
            start = st.date_input("Start date", value=date.today())
            end = st.date_input("Target end date", value=date.today().replace(month= min(12, date.today().month+3)))
            submitted = st.form_submit_button("Create project", type="primary")
            if submitted:
                if not name.strip():
                    st.error("Project name is required.")
                elif end < start:
                    st.error("Target end date must be on or after the start date.")
                else:
                    pid = create_project(name.strip(), client.strip(), objective.strip(), str(start), str(end))
                    st.success(f"Created project #{pid}.")
                    st.rerun()
    projects = list_projects()
    if projects:
        st.subheader("Projects")
        for p in projects:
            with st.container(border=True):
                a,b,c,d = st.columns([3,1,1,1])
                a.markdown(f"**{p['name']}**")
                a.caption(f"{p['client'] or 'No client'} · {p['objective'] or 'No objective entered'}")
                b.write(f"Status: **{p['status']}**")
                c.write(f"Health: **{p['health']}**")
                d.write(f"ID: `{p['id']}`")
                with st.expander(f"Edit {p['name']}"):
                    with st.form(f"edit_{p['id']}"):
                        status = st.selectbox("Status", ["Active","On Hold","Completed"], index=["Active","On Hold","Completed"].index(p["status"]))
                        health = st.selectbox("Health", ["Green","Amber","Red"], index=["Green","Amber","Red"].index(p["health"]))
                        progress = st.slider("Overall progress (%)", 0, 100, int(p["progress"]))
                        save = st.form_submit_button("Save changes")
                        if save:
                            update_project(p["id"], status=status, health=health, progress=progress)
                            st.success("Project updated.")
                            st.rerun()
    else:
        st.info("Create your first project to start using DeliveryPilot.")

elif page == "Consulting Assistant":
    st.title("💡 Consulting Assistant")
    st.caption("Structure a client problem, identify root causes and propose practical recommendations.")
    project = project_selector("consult_project")
    with st.form("consult_form"):
        problem = st.text_area("Client problem / business context", value=(project["objective"] if project else ""), height=150,
                               placeholder="Describe the client's situation, symptoms, constraints and desired outcomes.")
        industry = st.text_input("Industry", placeholder="Manufacturing, financial services, retail...")
        audience = st.selectbox("Output audience", ["Executive leadership","Business stakeholders","Delivery team"])
        run = st.form_submit_button("Generate consulting analysis", type="primary")
    if run:
        if not problem.strip():
            st.error("Enter a business problem or context.")
        else:
            with st.spinner("Analyzing the problem..."):
                result = build_consulting_analysis(problem, industry, audience)
            st.markdown(result)
            show_download(result, "consulting_analysis.md")
            if project:
                st.caption(f"Analysis generated for {project['name']}. Save or download the output to retain it.")

elif page == "Project Planner":
    st.title("🗺️ Project Planning Assistant")
    st.caption("Generate a structured delivery roadmap and work breakdown structure.")
    project = project_selector("planner_project")
    with st.form("plan_form"):
        default_name = project["name"] if project else ""
        default_obj = project["objective"] if project else ""
        name = st.text_input("Project name", value=default_name)
        objective = st.text_area("Project objective and scope", value=default_obj, height=120)
        duration = st.number_input("Duration (months)", min_value=1, max_value=36, value=6)
        methodology = st.selectbox("Delivery approach", ["Hybrid","Agile","Waterfall"])
        complexity = st.selectbox("Complexity", ["Medium","Low","High"])
        generate = st.form_submit_button("Generate delivery plan", type="primary")
    if generate:
        if not name.strip() or not objective.strip():
            st.error("Project name and objective are required.")
        else:
            with st.spinner("Building the delivery roadmap..."):
                result = build_project_plan(name, objective, int(duration), methodology, complexity)
            st.markdown(result)
            show_download(result, "project_delivery_plan.md")
            st.session_state["last_plan"] = result

elif page == "Document Intelligence":
    st.title("📚 Document Intelligence")
    st.caption("Upload project files, extract text and ask grounded questions about the content.")
    project = project_selector("docs_project")
    if project:
        uploaded = st.file_uploader("Upload PDF, DOCX or TXT", type=["pdf","docx","txt"], accept_multiple_files=True)
        if uploaded:
            saved = []
            for f in uploaded:
                safe_name = f"{project['id']}_{Path(f.name).name}"
                path = UPLOAD_DIR / safe_name
                path.write_bytes(f.getvalue())
                text = extract_text(path)
                if text.strip():
                    from src.db import save_document
                    save_document(project["id"], f.name, text)
                    saved.append(f.name)
            if saved:
                st.success("Processed: " + ", ".join(saved))
        from src.db import get_documents
        docs = get_documents(project["id"])
        st.subheader("Indexed project documents")
        if docs:
            for d in docs:
                st.write(f"📄 **{d['filename']}** · {len(d['content'])} characters")
        else:
            st.info("Upload a document to create the project's searchable knowledge base.")
        question = st.text_input("Ask a question about the uploaded documents", placeholder="What are the key business requirements?")
        if st.button("Ask documents", type="primary", disabled=not bool(docs) or not question.strip()):
            with st.spinner("Searching project knowledge..."):
                answer = answer_from_documents(question, docs)
            st.markdown(answer)
    else:
        st.info("Create or select a project to manage its documents.")

elif page == "RAID Manager":
    st.title("⚠️ RAID Manager")
    st.caption("Create a first-pass register of risks, assumptions, issues and dependencies.")
    project = project_selector("raid_project")
    if project:
        with st.form("raid_form"):
            context = st.text_area("Project context / known concerns", value=project["objective"], height=120)
            count = st.slider("Suggested RAID items", 4, 16, 8)
            make = st.form_submit_button("Generate RAID register", type="primary")
        if make:
            with st.spinner("Identifying delivery risks and dependencies..."):
                result = build_raid(project["name"], context, count)
            st.markdown(result)
            show_download(result, "raid_register.md")
    else:
        st.info("Create or select a project first.")

elif page == "Executive Reporting":
    st.title("📊 AI Executive Reporting")
    st.caption("Generate weekly, monthly and steering committee reports from project facts, then review and approve before circulation.")
    project = project_selector("report_project")
    if project:
        st.info("Reports use the selected project's saved details plus the reporting-period inputs below. Missing information is labelled rather than invented.")
        with st.form("report_form"):
            report_type = st.selectbox("Report type", REPORT_TYPES)
            reporting_period = st.text_input("Reporting period", value=f"{date.today().strftime('%d %b %Y')} (current reporting cycle)")
            progress = st.slider("Reported completion (%)", 0, 100, int(project["progress"]))
            health = st.selectbox("Overall RAG status", ["Green", "Amber", "Red"], index=["Green", "Amber", "Red"].index(project["health"]))
            accomplishments = st.text_area("Progress and accomplishments", placeholder="Completed deliverables, workshops, approvals and evidence...")
            milestone_update = st.text_area("Milestone / schedule update", placeholder="Milestones achieved, forecast dates, variance against baseline...")
            priorities = st.text_area("Priorities for next period", placeholder="Upcoming activities, owners and target dates...")
            blockers = st.text_area("Risks, issues and blockers", placeholder="Current delivery constraints, impacts and mitigation...")
            decisions = st.text_area("Decisions / leadership support required", placeholder="Decision required, decision owner and required-by date...")
            context = st.text_area("Additional context (optional)", placeholder="Budget, resource, scope or client context. Only enter verified information.")
            create = st.form_submit_button("✨ Generate AI report", type="primary")
        if create:
            update_project(project["id"], progress=progress, health=health)
            refreshed_project = get_project(project["id"])
            with st.spinner("Generating your report with the configured AI provider..."):
                try:
                    report, report_note = generate_project_report(
                        refreshed_project, report_type, reporting_period, progress, health,
                        accomplishments, priorities, blockers, decisions, milestone_update, context
                    )
                    report_id = save_report(project["id"], report_type, reporting_period, report)
                    st.session_state["latest_report_content"] = report
                    st.session_state.pop("editable_report_content", None)
                    st.session_state["latest_report_id"] = report_id
                    st.session_state["latest_report_note"] = report_note
                    st.session_state["latest_report_type"] = report_type
                    st.success(f"Report #{report_id} generated and saved for review.")
                except Exception as exc:
                    st.error(f"Report generation failed: {exc}")
                    st.caption("Check OPENAI_API_KEY, OPENAI_MODEL, API billing/access and network connectivity. Your project data has not been deleted.")

        if st.session_state.get("latest_report_content"):
            st.divider()
            st.subheader("Report preview and approval")
            st.caption(st.session_state.get("latest_report_note", "Draft report"))
            with st.expander("Edit report before approval", expanded=False):
                edited_report = st.text_area("Report content (Markdown)", value=st.session_state["latest_report_content"], height=360, key="editable_report_content")
                if st.button("Save report edits", type="secondary"):
                    update_report_content(st.session_state["latest_report_id"], edited_report)
                    st.session_state["latest_report_content"] = edited_report
                    st.success("Edits saved. The report is back in Pending review status.")
                    st.rerun()
            st.markdown(st.session_state["latest_report_content"])
            report_bytes = st.session_state["latest_report_content"].encode("utf-8")
            safe_project = "".join(ch.lower() if ch.isalnum() else "_" for ch in project["name"]).strip("_") or "project"
            safe_type = "".join(ch.lower() if ch.isalnum() else "_" for ch in st.session_state.get("latest_report_type", "report")).strip("_")
            d1, d2, d3 = st.columns(3)
            d1.download_button("Download Markdown", report_bytes, file_name=f"{safe_project}_{safe_type}.md", mime="text/markdown", use_container_width=True)
            d2.download_button("Download PDF", markdown_to_pdf(st.session_state["latest_report_content"]), file_name=f"{safe_project}_{safe_type}.pdf", mime="application/pdf", use_container_width=True)
            d3.download_button("Download Word", markdown_to_docx(st.session_state["latest_report_content"]), file_name=f"{safe_project}_{safe_type}.docx", mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document", use_container_width=True)
            current_id = st.session_state.get("latest_report_id")
            review_col1, review_col2 = st.columns(2)
            if review_col1.button("Approve report", type="primary", disabled=not current_id):
                update_report_status(current_id, "Approved")
                st.success("Report approved. Downloads remain available above.")
            if review_col2.button("Reject draft", disabled=not current_id):
                update_report_status(current_id, "Rejected")
                st.warning("Report marked as rejected. You can generate a revised version.")

        st.divider()
        st.subheader("Report history")
        history = list_reports(project["id"])
        if history:
            history_df = pd.DataFrame([{ "ID": r["id"], "Report": r["report_type"], "Period": r["reporting_period"], "Status": r["status"], "Created": r["created_at"] } for r in history])
            st.dataframe(history_df, use_container_width=True, hide_index=True)
            selected_history = st.selectbox("View a saved report", [r["id"] for r in history], format_func=lambda rid: next(f"#{r['id']} · {r['report_type']} · {r['status']}" for r in history if r["id"] == rid))
            selected_record = next(r for r in history if r["id"] == selected_history)
            with st.expander("Open saved report", expanded=False):
                st.markdown(selected_record["content"])
                safe_name = f"report_{selected_record['id']}"
                x, y = st.columns(2)
                x.download_button("Download saved PDF", markdown_to_pdf(selected_record["content"]), file_name=f"{safe_name}.pdf", mime="application/pdf", key=f"pdf_{selected_record['id']}")
                y.download_button("Download saved Word", markdown_to_docx(selected_record["content"]), file_name=f"{safe_name}.docx", mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document", key=f"docx_{selected_record['id']}")
        else:
            st.caption("No reports have been generated for this project yet.")
    else:
        st.info("Create or select a project first.")
