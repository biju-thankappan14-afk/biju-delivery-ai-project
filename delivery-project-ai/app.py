import os
import json
import sqlite3
import re
import io
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env", override=True)

# Streamlit Community Cloud secrets are exposed to modules through environment variables.
# Local development continues to use the adjacent .env file.
try:
    for _secret_name in [
        "AI_PROVIDER", "GEMINI_API_KEY", "GEMINI_MODEL", "OPENAI_API_KEY",
        "JIRA_URL", "ATLASSIAN_EMAIL", "ATLASSIAN_API_TOKEN", "JIRA_PROJECT_KEY",
        "GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN", "GMAIL_SENDER",
        "EMAIL_PROVIDER", "SMTP_HOST", "SMTP_PORT", "SMTP_USERNAME", "SMTP_PASSWORD", "SMTP_FROM_EMAIL",
        "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN", "GOOGLE_CALENDAR_ID",
        "MS_TENANT_ID", "MS_CLIENT_ID", "MS_CLIENT_SECRET", "MS_ORGANIZER_EMAIL",
        "PROJECT_MANAGER_EMAIL", "JIRA_ASSIGNEE_EMAIL_MAP",
    ]:
        if _secret_name in st.secrets:
            os.environ[_secret_name] = str(st.secrets[_secret_name])
except Exception:
    # st.secrets may be absent in local environments.
    pass

from src.db import init_db, list_projects, create_project, get_project, update_project, create_meeting_request, list_meeting_requests, update_meeting_request
from src.ai import generate_text, answer_from_documents, extract_text, active_provider
from src.deliverables import build_project_plan, build_raid, build_consulting_analysis, build_status_report
from src.reporting import build_report_charts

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
provider_name = active_provider()
mode = f"{provider_name} mode" if provider_name != "Demo" else "Demo mode"
st.sidebar.success(f"Running in {mode}")
if provider_name == "Google Gemini":
    st.sidebar.caption(f"Gemini model: {os.getenv('GEMINI_MODEL', 'gemini-3.8-flash')}")
elif provider_name == "OpenAI":
    st.sidebar.caption("OpenAI provider selected")
page = st.sidebar.radio("Workspace", [
    "Overview", "Projects", "Jira Integration", "Email & Automation", "Meeting & Room Booking", "Consulting Assistant", "Project Planner",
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


def report_to_docx(markdown_text, title, chart_data=None):
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.6)
    section.bottom_margin = Inches(0.6)
    heading = doc.add_heading(title, 0)
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in heading.runs:
        run.font.color.rgb = RGBColor(23, 50, 77)

    charts = build_report_charts(chart_data or {}) if chart_data else {}
    for key, caption in [("progress", "Planned versus actual progress"),
                         ("tasks", "Task status distribution"),
                         ("raid", "Open RAID item distribution")]:
        if key in charts:
            doc.add_paragraph(caption, style="Caption")
            doc.add_picture(io.BytesIO(charts[key]), width=Inches(5.8))

    for line in markdown_text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("# "):
            doc.add_heading(line[2:], level=1)
        elif line.startswith("## "):
            doc.add_heading(line[3:], level=2)
        elif line.startswith("### "):
            doc.add_heading(line[4:], level=3)
        elif line.startswith(("- ", "* ")):
            doc.add_paragraph(line[2:], style="List Bullet")
        elif re.match(r"^\d+[.)]\s", line):
            doc.add_paragraph(re.sub(r"^\d+[.)]\s", "", line), style="List Number")
        elif line.startswith("|"):
            doc.add_paragraph(line.replace("|", "  |  "))
        else:
            doc.add_paragraph(line.replace("**", "").replace("`", ""))
    output = io.BytesIO()
    doc.save(output)
    return output.getvalue()


def report_to_pdf(markdown_text, title, chart_data=None):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, HRFlowable,
                                    Image, Table, TableStyle, PageBreak, KeepTogether)
    from xml.sax.saxutils import escape

    output = io.BytesIO()
    doc = SimpleDocTemplate(output, pagesize=A4, rightMargin=17*mm, leftMargin=17*mm,
                            topMargin=16*mm, bottomMargin=16*mm)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ReportTitleDP", parent=styles["Title"],
                              textColor=colors.HexColor("#17324d"), fontSize=23,
                              leading=27, spaceAfter=10))
    styles.add(ParagraphStyle(name="ReportH2DP", parent=styles["Heading2"],
                              textColor=colors.HexColor("#245b82"), spaceBefore=11,
                              spaceAfter=5))
    styles.add(ParagraphStyle(name="SmallDP", parent=styles["BodyText"],
                              fontSize=8, leading=10))
    story = [
        Paragraph(escape(title), styles["ReportTitleDP"]),
        Paragraph("DELIVERYPILOT AI  |  PROJECT DELIVERY REPORT", styles["SmallDP"]),
        Spacer(1, 7),
        HRFlowable(width="100%", color=colors.HexColor("#16A36A"), thickness=2),
        Spacer(1, 12),
    ]

    charts = build_report_charts(chart_data or {}) if chart_data else {}
    if charts:
        story.append(Paragraph("Project dashboard", styles["ReportH2DP"]))
        if "progress" in charts:
            story.append(Image(io.BytesIO(charts["progress"]), width=165*mm, height=64*mm))
        pie_images = []
        for key in ("tasks", "raid"):
            if key in charts:
                pie_images.append(Image(io.BytesIO(charts[key]), width=79*mm, height=50*mm))
        if len(pie_images) == 2:
            chart_table = Table([[pie_images[0], pie_images[1]]], colWidths=[83*mm, 83*mm])
            chart_table.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            story.append(chart_table)
        elif pie_images:
            story.append(pie_images[0])
        story.append(Spacer(1, 8))

    for line in markdown_text.splitlines():
        line = line.strip()
        if not line:
            story.append(Spacer(1, 4))
            continue
        clean = escape(line.replace("**", "").replace("`", ""))
        if line.startswith("# "):
            story.append(Paragraph(escape(line[2:]), styles["Heading1"]))
        elif line.startswith("## "):
            story.append(Paragraph(escape(line[3:]), styles["ReportH2DP"]))
        elif line.startswith("### "):
            story.append(Paragraph(escape(line[4:]), styles["Heading3"]))
        elif line.startswith(("- ", "* ")):
            story.append(Paragraph("&#8226; " + escape(line[2:]), styles["BodyText"]))
        elif line.startswith("|"):
            story.append(Paragraph(clean.replace("|", " &nbsp; | &nbsp; "), styles["SmallDP"]))
        else:
            story.append(Paragraph(clean, styles["BodyText"]))
        story.append(Spacer(1, 3))

    def add_page_number(canvas, document):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#667788"))
        canvas.drawString(17*mm, 9*mm, "DeliveryPilot AI · Confidential project report")
        canvas.drawRightString(A4[0] - 17*mm, 9*mm, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=add_page_number, onLaterPages=add_page_number)
    return output.getvalue()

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

elif page == "Jira Integration":
    st.title("🔗 Jira Integration – EFR Command Centre")
    st.caption("Synchronise Jira data and prepare ticket, assignment, workflow and escalation changes for explicit approval before they are sent to Jira.")
    from src.jira_integration import (
        init_jira_storage, test_jira_connection, sync_jira_project,
        get_jira_issues, jira_metrics
    )
    from src.jira_write import (
        init_write_storage, get_issue_types, search_assignable_users,
        get_issue_transitions, queue_action, list_approval_actions,
        approve_action, reject_action
    )
    init_jira_storage()
    init_write_storage()
    default_key = os.getenv("JIRA_PROJECT_KEY", "EFR").strip().upper() or "EFR"
    project_key = st.text_input("Jira project key", value=default_key, help="Your authorised Jira project, e.g. EFR").strip().upper()

    c1, c2 = st.columns(2)
    with c1:
        if st.button("Test Jira connection", use_container_width=True):
            try:
                account = test_jira_connection()
                st.success(f"Connected to Jira as {account.get('displayName', 'authorised user')}.")
            except Exception as exc:
                st.error(str(exc))
    with c2:
        if st.button("Sync Jira issues", type="primary", use_container_width=True, disabled=not project_key):
            try:
                with st.spinner(f"Synchronising all visible issues for {project_key}..."):
                    count, sync_time = sync_jira_project(project_key)
                st.success(f"Synchronisation complete: {count} Jira issues retrieved and saved.")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

    tab_dashboard, tab_create, tab_workflow, tab_approvals = st.tabs([
        "📊 Dashboard", "➕ Create ticket", "🔀 Workflow & escalation", "✅ Approval queue"
    ])

    with tab_dashboard:
        issues = get_jira_issues(project_key) if project_key else []
        if issues:
            metrics = jira_metrics(issues)
            st.caption(f"Local synced records: {metrics['total']} · Last sync: {metrics['last_synced'] or 'Unknown'}")
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Total issues", metrics["total"])
            m2.metric("Completed", metrics["done"])
            m3.metric("Open", metrics["open"])
            m4.metric("Overdue", metrics["overdue"])
            st.progress(metrics["completion_pct"] / 100, text=f"Completion by Jira status category: {metrics['completion_pct']}%")
            df = pd.DataFrame(issues)
            left, right = st.columns(2)
            with left:
                st.subheader("Issue status")
                st.bar_chart(df["status"].fillna("Unknown").value_counts())
            with right:
                st.subheader("Priority distribution")
                st.bar_chart(df["priority"].fillna("Unprioritised").value_counts())
            st.subheader("Overdue issues")
            overdue_df = df[(df["due_date"].fillna("") != "") & (df["due_date"] < date.today().isoformat()) & (df["status_category"].str.lower() != "done")]
            if overdue_df.empty:
                st.success("No overdue issues with a due date were found in the synchronised data.")
            else:
                st.dataframe(overdue_df[["issue_key", "summary", "status", "priority", "assignee", "due_date", "jira_url"]],
                             use_container_width=True, hide_index=True,
                             column_config={"jira_url": st.column_config.LinkColumn("Jira issue")})
            st.subheader("Jira issue register")
            search = st.text_input("Filter by issue key, summary or assignee", key="jira_issue_filter")
            filtered = df
            if search:
                mask = df[["issue_key", "summary", "assignee"]].fillna("").astype(str).apply(
                    lambda col: col.str.contains(search, case=False, regex=False)
                ).any(axis=1)
                filtered = df[mask]
            st.dataframe(filtered[["issue_key", "issue_type", "summary", "status", "priority", "assignee", "due_date", "updated", "jira_url"]],
                         use_container_width=True, hide_index=True,
                         column_config={"jira_url": st.column_config.LinkColumn("Open in Jira")})
            st.download_button("Download filtered issues (CSV)", filtered.to_csv(index=False).encode("utf-8"),
                               file_name=f"{project_key}_jira_issues.csv", mime="text/csv")
        else:
            st.info(f"No locally synchronised issues for {project_key or 'this project'}. Click **Sync Jira issues** to import them.")

    # All write operations below are staged in the local approval queue first.
    # Jira is mutated only when an authorised user clicks Approve in that queue.
    with tab_create:
        st.subheader("Prepare a Jira ticket")
        st.info("This form creates a local draft only. Nothing is sent to Jira until the draft is explicitly approved in the Approval queue.")
        try:
            issue_types = get_issue_types(project_key) if project_key else []
        except Exception as exc:
            issue_types = []
            st.warning(f"Could not load EFR issue types: {exc}. Ask your Jira administrator to check Create Issues permission.")
        if not issue_types:
            issue_types = [{"id": "", "name": "Task (enter an available issue type ID if required)"}]
        type_labels = {f"{item['name']} · {item['id']}": item["id"] for item in issue_types}

        assignee_query = st.text_input("Find an assignable Jira user (name or email)", key="create_assignee_query")
        if st.button("Search assignable users", key="search_create_assignees"):
            try:
                st.session_state["create_assignee_results"] = search_assignable_users(project_key, assignee_query)
            except Exception as exc:
                st.error(str(exc))
        create_users = st.session_state.get("create_assignee_results", [])
        create_user_options = {f"{u['display_name']} · {u['account_id']}": u["account_id"] for u in create_users}
        with st.form("jira_create_ticket_form"):
            selected_type = st.selectbox("Issue type", list(type_labels.keys()))
            summary = st.text_input("Summary", max_chars=255)
            description = st.text_area("Description", height=130)
            due_date_value = st.date_input("Due date", value=None)
            assignee_label = st.selectbox("Assignee (optional)", ["Unassigned"] + list(create_user_options.keys()))
            submitted = st.form_submit_button("Save ticket draft for approval", type="primary")
        if submitted:
            if not project_key:
                st.error("Enter a Jira project key.")
            elif not summary.strip():
                st.error("Ticket summary is required.")
            elif not type_labels[selected_type]:
                st.error("Could not determine the Jira issue type ID. Check Create Issue metadata and permissions.")
            else:
                try:
                    selected_account = create_user_options.get(assignee_label, "")
                    payload = {
                        "project_key": project_key,
                        "issue_type_id": type_labels[selected_type],
                        "issue_type_name": selected_type,
                        "summary": summary.strip(),
                        "description": description.strip(),
                        "due_date": due_date_value.isoformat() if due_date_value else "",
                        "assignee_account_id": selected_account,
                        "assignee_name": assignee_label if selected_account else "Unassigned",
                    }
                    request_id = queue_action("create_issue", project_key, payload)
                    st.success(f"Ticket draft #{request_id} saved. Review and approve it in the Approval queue.")
                except Exception as exc:
                    st.error(str(exc))

    with tab_workflow:
        st.subheader("Use the existing EFR Jira workflow")
        st.caption("Available transitions are loaded from each issue. DeliveryPilot does not invent statuses or change Jira workflow configuration.")
        transition_issue_key = st.text_input("Existing Jira issue key", key="transition_issue_key", placeholder="EFR-123")
        if st.button("Load available workflow transitions", key="load_transitions"):
            try:
                transitions = get_issue_transitions(transition_issue_key.strip().upper())
                st.session_state["loaded_jira_transitions"] = transitions
                st.session_state["loaded_jira_transition_issue"] = transition_issue_key.strip().upper()
                if transitions:
                    st.success(f"Loaded {len(transitions)} transition(s) available for {transition_issue_key.upper()}.")
                else:
                    st.warning("No transitions are currently available for this issue and account.")
            except Exception as exc:
                st.error(str(exc))
        transitions = st.session_state.get("loaded_jira_transitions", [])
        if transitions and st.session_state.get("loaded_jira_transition_issue") == transition_issue_key.strip().upper():
            transition_options = {f"{t['name']} → {t['to_status']}": t["id"] for t in transitions}
            chosen_transition = st.selectbox("Select an existing Jira transition", list(transition_options.keys()), key="chosen_jira_transition")
            if st.button("Save workflow change for approval", key="queue_transition", type="primary"):
                request_id = queue_action("transition", project_key, {"transition_id": transition_options[chosen_transition], "transition_name": chosen_transition}, transition_issue_key.strip().upper())
                st.success(f"Workflow change draft #{request_id} saved for approval.")

        st.divider()
        st.subheader("Prepare an escalation")
        st.caption("An approved escalation adds a comment to the Jira issue and can reassign it to the selected manager.")
        escalation_issue = st.text_input("Issue to escalate", key="escalation_issue", placeholder="EFR-123")
        manager_query = st.text_input("Find project/programme manager", key="manager_query")
        if st.button("Search escalation recipient", key="search_managers"):
            try:
                st.session_state["escalation_users"] = search_assignable_users(project_key, manager_query)
            except Exception as exc:
                st.error(str(exc))
        escalation_users = st.session_state.get("escalation_users", [])
        manager_options = {f"{u['display_name']} · {u['account_id']}": u["account_id"] for u in escalation_users}
        with st.form("jira_escalation_form"):
            escalation_comment = st.text_area("Escalation comment", value="This action requires project management attention. Please review the blocker, confirm ownership and provide a recovery date.")
            manager_label = st.selectbox("Reassign to manager (optional)", ["Keep current assignee"] + list(manager_options.keys()))
            escalation_submit = st.form_submit_button("Save escalation for approval", type="primary")
        if escalation_submit:
            if not escalation_issue.strip() or not escalation_comment.strip():
                st.error("Enter an issue key and an escalation comment.")
            else:
                payload = {"comment": escalation_comment.strip(), "assignee_account_id": manager_options.get(manager_label, ""), "assignee_name": manager_label}
                request_id = queue_action("escalation", project_key, payload, escalation_issue.strip().upper())
                st.success(f"Escalation draft #{request_id} saved. It will not be posted until approved.")

    with tab_approvals:
        st.subheader("Pending Jira changes")
        st.warning("Approving a request performs a real write operation in Jira. Check the project, issue, assignee and transition before approval.")
        pending = list_approval_actions("Pending approval")
        if not pending:
            st.info("There are no pending Jira changes.")
        for item in pending:
            payload = item["payload"]
            title_map = {"create_issue": "Create Jira ticket", "transition": "Workflow transition", "escalation": "Escalation"}
            with st.container(border=True):
                st.markdown(f"**#{item['id']} · {title_map.get(item['action_type'], item['action_type'])} · {item['project_key']}**")
                if item.get("issue_key"):
                    st.write(f"Issue: **{item['issue_key']}**")
                if item["action_type"] == "create_issue":
                    st.write(f"**{payload.get('summary')}**")
                    st.caption(f"Type: {payload.get('issue_type_name')} · Assignee: {payload.get('assignee_name')} · Due: {payload.get('due_date') or 'Not set'}")
                    if payload.get("description"):
                        st.write(payload["description"])
                elif item["action_type"] == "transition":
                    st.write(f"Requested transition: **{payload.get('transition_name')}**")
                else:
                    st.write(payload.get("comment", ""))
                    st.caption(f"Proposed assignee: {payload.get('assignee_name', 'Keep current assignee')}")
                approve_col, reject_col = st.columns(2)
                with approve_col:
                    if st.button("Approve & execute in Jira", key=f"approve_jira_{item['id']}", type="primary"):
                        try:
                            with st.spinner("Applying approved change in Jira..."):
                                result = approve_action(item["id"])
                            if result.get("issue_url"):
                                st.success(f"Jira issue created: {result['issue_key']}")
                                st.link_button("Open created Jira issue", result["issue_url"])
                            else:
                                st.success("Approved Jira change completed.")
                            if result.get("assignment_warning"):
                                st.warning(f"Jira change succeeded, but assignment needs attention: {result['assignment_warning']}")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Jira operation failed: {exc}")
                with reject_col:
                    if st.button("Reject draft", key=f"reject_jira_{item['id']}"):
                        reject_action(item["id"])
                        st.info("Draft rejected. No Jira change was made.")
                        st.rerun()
        with st.expander("Recent approval history"):
            history = list_approval_actions(None)
            history = [h for h in history if h["status"] != "Pending approval"]
            if history:
                st.dataframe(pd.DataFrame([{
                    "Request": h["id"], "Action": h["action_type"], "Project": h["project_key"],
                    "Issue": h["issue_key"], "Status": h["status"], "Created": h["created_at"],
                    "Decided": h["decided_at"]
                } for h in history]), use_container_width=True, hide_index=True)
            else:
                st.caption("No completed or rejected requests yet.")


elif page == "Email & Automation":
    st.title("✉️ Email & Automation Centre")
    st.caption("Gmail-powered automatic reminders, weekly project status emails and approval-gated escalation emails.")
    from src.email_service import test_gmail_connection, send_email, email_is_configured
    from src.automation import send_weekly_project_status
    from src.jira_integration import get_jira_issues

    # Email readiness is based on SMTP credentials. Gmail OAuth is not required
    # for SMTP/App Password delivery.
    email_ready = email_is_configured()
    jira_ready = all(os.getenv(k, "").strip() for k in [
        "JIRA_URL", "ATLASSIAN_EMAIL", "ATLASSIAN_API_TOKEN"
    ])
    manager_email = os.getenv("PROJECT_MANAGER_EMAIL", "").strip()
    c1, c2, c3 = st.columns(3)
    c1.metric("Gmail SMTP", "Configured" if email_ready else "Not configured")
    c2.metric("Jira connection", "Configured" if jira_ready else "Not configured")
    c3.metric("Project manager email", "Configured" if manager_email else "Missing")

    st.subheader("1. Test Gmail connection")
    if st.button("Test Gmail SMTP connection", disabled=not email_ready):
        try:
            address = test_gmail_connection()
            st.success(f"Gmail SMTP authenticated as {address}.")
        except Exception as exc:
            st.error(str(exc))
    if not email_ready:
        st.info("Configure SMTP_USERNAME and SMTP_PASSWORD (plus SMTP_HOST, SMTP_PORT and SMTP_FROM_EMAIL) in Streamlit Cloud → App settings → Secrets. Gmail OAuth credentials are not required for SMTP sending.")

    st.divider()
    st.subheader("2. Send a test email")
    with st.form("deliverypilot_gmail_test_form"):
        test_recipient = st.text_input("Send test email to", value=manager_email, placeholder="your.email@example.com")
        test_subject = st.text_input("Subject", value="DeliveryPilot AI – Gmail integration test")
        test_body = st.text_area("Message", value="This is a test email from DeliveryPilot AI. Gmail integration is working.")
        test_send = st.form_submit_button("Send test email", type="primary", disabled=not email_ready)
    if test_send:
        try:
            message_id = send_email(test_recipient, test_subject, test_body)
            st.success(f"Test email sent. Gmail message ID: {message_id}")
        except Exception as exc:
            st.error(str(exc))

    st.divider()
    st.subheader("3. Approval-gated escalation email")
    st.caption("Daily reminders are automated by the scheduled GitHub Actions worker. Escalation emails are only sent after you explicitly approve them here.")
    project_key = st.text_input("Jira project for escalation review", value=os.getenv("JIRA_PROJECT_KEY", "EFR"), key="email_project_key").strip().upper()
    issues = get_jira_issues(project_key) if project_key else []
    today_text = date.today().isoformat()
    overdue_rows = []
    for issue in issues:
        due_text = issue.get("due_date") or ""
        if due_text and due_text < today_text and (issue.get("status_category") or "").lower() != "done":
            try:
                days_late = (date.today() - date.fromisoformat(due_text[:10])).days
            except ValueError:
                continue
            if days_late >= 3:
                overdue_rows.append({**issue, "days_overdue": days_late})
    if overdue_rows:
        st.dataframe(pd.DataFrame(overdue_rows)[["issue_key", "summary", "assignee", "status", "priority", "due_date", "days_overdue", "jira_url"]],
                     use_container_width=True, hide_index=True,
                     column_config={"jira_url": st.column_config.LinkColumn("Jira issue")})
        option_map = {f"{r['issue_key']} · {r['summary']} ({r['days_overdue']} days overdue)": r for r in overdue_rows}
        selected_label = st.selectbox("Select an overdue action to escalate", list(option_map.keys()))
        selected_issue = option_map[selected_label]
        escalation_to = st.text_input("Escalation recipient", value=manager_email)
        escalation_note = st.text_area("Escalation note", value="This Jira action is at least three days overdue. Please review the delivery impact and agree the recovery action with the owner.")
        if st.button("Approve and send escalation email", type="primary", disabled=not (email_ready and escalation_to.strip())):
            try:
                issue_url = selected_issue.get("jira_url", "")
                body = (f"Hello,\n\nDeliveryPilot AI is escalating an overdue Jira action.\n\n"
                        f"Project: {project_key}\nIssue: {selected_issue['issue_key']}\n"
                        f"Summary: {selected_issue.get('summary', '')}\nOwner: {selected_issue.get('assignee', 'Unassigned')}\n"
                        f"Status: {selected_issue.get('status', '')}\nPriority: {selected_issue.get('priority', '')}\n"
                        f"Due date: {selected_issue.get('due_date', '')}\nDays overdue: {selected_issue['days_overdue']}\n"
                        f"Jira: {issue_url}\n\n{escalation_note}\n\nRegards,\nDeliveryPilot AI")
                message_id = send_email(escalation_to.strip(), f"Escalation: {selected_issue['issue_key']} is {selected_issue['days_overdue']} days overdue", body)
                st.success(f"Approved escalation email sent. Gmail message ID: {message_id}")
            except Exception as exc:
                st.error(str(exc))
    else:
        st.success("No synchronised Jira issues are at least three days overdue for this project.")

    st.divider()
    st.subheader("4. Weekly project status email")
    weekly_to = st.text_input("Weekly report recipient", value=manager_email, key="weekly_report_to")
    if st.button("Generate and send weekly status email", disabled=not (email_ready and jira_ready and weekly_to.strip())):
        try:
            message_id = send_weekly_project_status(project_key, weekly_to.strip())
            st.success(f"Weekly status email sent. Gmail message ID: {message_id}")
        except Exception as exc:
            st.error(str(exc))

    st.divider()
    st.subheader("5. Scheduled automation")
    st.markdown("""The included GitHub Actions workflow runs the due-date reminder check every day at **09:00 India time** and sends the weekly project status email every Friday at **09:10 India time**. Configure the repository Actions secrets listed in README.md before enabling the workflow. The app itself does not need to remain open for these scheduled jobs.""")

elif page == "Meeting & Room Booking":
    st.title("📅 Meeting & Room Booking Assistant")
    st.caption("Hybrid Google Calendar and Microsoft 365 integration with approval before invitations and room reservations.")
    from src.meeting_service import (provider_configured, check_google_availability,
        check_outlook_availability, create_google_event, create_outlook_event)
    import json as _json
    from datetime import datetime as _dt, timedelta as _td

    st.info("Your company uses both calendar platforms. Select the platform that owns the organiser's calendar and room resource. Attendees can be cross-platform email addresses; availability checks are performed in the selected platform.")
    with st.form("meeting_request_form"):
        provider = st.selectbox("Calendar platform", ["Google Calendar", "Microsoft Outlook / 365"])
        provider_key = "google" if provider == "Google Calendar" else "outlook"
        organizer_default = os.getenv("GOOGLE_CALENDAR_ID", "primary") if provider_key == "google" else os.getenv("MS_ORGANIZER_EMAIL", "")
        organizer = st.text_input("Organiser calendar / mailbox", value=organizer_default,
            help="Google: primary or calendar ID. Outlook: organiser mailbox email address.")
        title = st.text_input("Meeting title")
        agenda = st.text_area("Agenda / description")
        attendees_text = st.text_area("Employee email addresses", placeholder="person1@company.com, person2@company.com")
        room_email = st.text_input("Meeting room resource email (optional)", help="Use the room's Google resource email or Microsoft 365 room mailbox.")
        c1, c2 = st.columns(2)
        with c1:
            meeting_date = st.date_input("Meeting date", value=date.today())
            start_time = st.time_input("Start time")
        with c2:
            duration = st.number_input("Duration (minutes)", min_value=15, max_value=480, value=60, step=15)
            timezone_name = st.text_input("Time zone", value="Asia/Kolkata", help="Google accepts IANA zones such as Asia/Kolkata. Microsoft accepts Windows zones such as India Standard Time; common IANA zones are mapped automatically.")
        save_draft = st.form_submit_button("Save meeting request for approval", type="primary")

    if save_draft:
        attendees = list(dict.fromkeys([x.strip() for x in attendees_text.replace(";", ",").split(",") if x.strip()]))
        if not title.strip() or not organizer.strip() or not attendees:
            st.error("Please enter a meeting title, organiser calendar/mailbox and at least one attendee.")
        elif any("@" not in e for e in attendees) or (room_email and "@" not in room_email):
            st.error("Please check the attendee and room email addresses.")
        else:
            start_dt = _dt.combine(meeting_date, start_time)
            end_dt = start_dt + _td(minutes=int(duration))
            meeting_id = create_meeting_request(provider_key, organizer.strip(), title.strip(), agenda,
                _json.dumps(attendees), room_email.strip() or None, start_dt.isoformat(), end_dt.isoformat(), timezone_name.strip())
            st.success(f"Meeting request #{meeting_id} saved. It will not be sent or booked until approved below.")

    st.subheader("Calendar connection status")
    g_ok = provider_configured("google")
    m_ok = provider_configured("outlook")
    c1, c2 = st.columns(2)
    c1.metric("Google Calendar", "Configured" if g_ok else "Setup required")
    c2.metric("Microsoft 365", "Configured" if m_ok else "Setup required")
    with st.expander("Calendar integration setup"):
        st.markdown("""
**Google Calendar:** configure `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REFRESH_TOKEN` and optionally `GOOGLE_CALENDAR_ID`. The OAuth refresh token must be issued with `https://www.googleapis.com/auth/calendar` scope. Enable the Google Calendar API.

**Microsoft 365:** configure `MS_TENANT_ID`, `MS_CLIENT_ID`, `MS_CLIENT_SECRET` and `MS_ORGANIZER_EMAIL`. An Entra ID administrator must grant the required Microsoft Graph application permissions (typically `Calendars.ReadWrite` and `Schedule.Read.All`, subject to your organisation's policy and mailbox scoping). For Outlook, use Windows time-zone names such as `India Standard Time`; common IANA names are mapped automatically.

**Rooms:** enter the room's resource email / room mailbox. The room must already exist as a bookable resource in the corresponding calendar platform.

Keep secrets in local `.env` or Streamlit Secrets; never commit them to Git.
        """)

    st.subheader("Pending approvals and meeting history")
    requests = list_meeting_requests()
    if not requests:
        st.caption("No meeting requests have been created yet.")
    for req in requests:
        with st.container(border=True):
            st.markdown(f"**#{req['id']} · {req['title']}** — `{req['status']}`")
            st.caption(f"Platform: {req['provider'].title()} · Organiser: {req['organizer']} · {req['start_iso']} to {req['end_iso']} ({req['timezone_name']})")
            attendee_list = _json.loads(req['attendees'])
            st.write("Attendees: " + ", ".join(attendee_list))
            if req.get('room_email'):
                st.write("Room: " + req['room_email'])
            if req.get('agenda'):
                st.write(req['agenda'])
            if req['status'] == 'Pending approval':
                b1, b2 = st.columns(2)
                with b1:
                    if st.button("Check availability", key=f"check_meeting_{req['id']}"):
                        try:
                            check_emails = attendee_list + ([req['room_email']] if req.get('room_email') else [])
                            if req['provider'] == 'google':
                                result = check_google_availability(check_emails, req['start_iso'], req['end_iso'], req['timezone_name'])
                            else:
                                result = check_outlook_availability(req['organizer'], check_emails, req['start_iso'], req['end_iso'], req['timezone_name'])
                            busy = {email: slots for email, slots in result.items() if slots}
                            if busy:
                                st.warning("Busy periods found: " + _json.dumps(busy, ensure_ascii=False))
                            else:
                                st.success("No busy periods returned for the requested attendees and room in the selected calendar platform.")
                        except Exception as exc:
                            st.error(f"Availability check failed: {exc}")
                with b2:
                    if st.button("Approve & book meeting", key=f"approve_meeting_{req['id']}", type="primary"):
                        try:
                            if req['provider'] == 'google':
                                result = create_google_event(req['organizer'], req['title'], req['agenda'] or '',
                                    req['start_iso'], req['end_iso'], req['timezone_name'], attendee_list, req.get('room_email'))
                                event_id = result.get('id', '')
                                event_link = result.get('htmlLink', '')
                            else:
                                result = create_outlook_event(req['organizer'], req['title'], req['agenda'] or '',
                                    req['start_iso'], req['end_iso'], req['timezone_name'], attendee_list, req.get('room_email'))
                                event_id = result.get('id', '')
                                event_link = result.get('webLink', '')
                            update_meeting_request(req['id'], status='Booked', external_event_id=event_id, external_event_link=event_link)
                            st.success("Meeting event created and invitations sent. The room resource has been invited for booking.")
                            if event_link:
                                st.markdown(f"[Open calendar event]({event_link})")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Booking failed: {exc}")
            elif req.get('external_event_link'):
                st.markdown(f"[Open calendar event]({req['external_event_link']})")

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
    st.title("📊 Executive Reporting")
    st.caption("Generate an executive-ready report with charts based on project data you enter. Review all content before sharing.")
    project = project_selector("report_project")
    if project:
        report_type = st.selectbox(
            "Report type",
            ["Weekly Status Report", "Monthly Executive Report", "Steering Committee Report"],
            key="report_type"
        )
        with st.form("report_form"):
            st.subheader("Project status")
            c1, c2 = st.columns(2)
            with c1:
                progress = st.slider("Actual completion (%)", 0, 100, int(project["progress"]))
                planned_progress = st.slider("Planned completion (%)", 0, 100, int(project["progress"]))
            with c2:
                health = st.selectbox("Overall RAG status", ["Green","Amber","Red"],
                                      index=["Green","Amber","Red"].index(project["health"]))
            accomplishments = st.text_area("Accomplishments this period", placeholder="Completed process workshops; signed off solution blueprint...")
            next_steps = st.text_area("Next period priorities", placeholder="Complete configuration; prepare integration testing...")
            blockers = st.text_area("Key blockers / decisions required", placeholder="Pending data owner confirmation...")

            st.divider()
            st.subheader("Chart data (enter actual counts)")
            st.caption("These values are supplied by you. Leave at zero if the information is not available; charts with no data will be omitted.")
            st.markdown("**Task status**")
            t1, t2, t3 = st.columns(3)
            tasks_completed = t1.number_input("Completed tasks", min_value=0, value=0, step=1)
            tasks_in_progress = t2.number_input("In-progress tasks", min_value=0, value=0, step=1)
            tasks_pending = t3.number_input("Pending tasks", min_value=0, value=0, step=1)
            st.markdown("**Open RAID items**")
            r1, r2, r3 = st.columns(3)
            raid_risks = r1.number_input("Open risks", min_value=0, value=0, step=1)
            raid_issues = r2.number_input("Open issues", min_value=0, value=0, step=1)
            raid_dependencies = r3.number_input("Open dependencies", min_value=0, value=0, step=1)
            create = st.form_submit_button("Generate colourful AI report", type="primary")

        if create:
            chart_data = {
                "planned_progress": int(planned_progress),
                "actual_progress": int(progress),
                "tasks_completed": int(tasks_completed),
                "tasks_in_progress": int(tasks_in_progress),
                "tasks_pending": int(tasks_pending),
                "raid_risks": int(raid_risks),
                "raid_issues": int(raid_issues),
                "raid_dependencies": int(raid_dependencies),
            }
            update_project(project["id"], progress=progress, health=health)
            with st.spinner(f"Generating {report_type} with {active_provider()}..."):
                report = build_status_report(project, progress, health, accomplishments, next_steps, blockers, report_type)
            st.session_state["latest_deliverypilot_report"] = report
            st.session_state["latest_deliverypilot_report_type"] = report_type
            st.session_state["latest_deliverypilot_project"] = project["name"]
            st.session_state["latest_deliverypilot_chart_data"] = chart_data

        report = st.session_state.get("latest_deliverypilot_report")
        if report and st.session_state.get("latest_deliverypilot_project") == project["name"]:
            saved_type = st.session_state.get("latest_deliverypilot_report_type", report_type)
            chart_data = st.session_state.get("latest_deliverypilot_chart_data", {})
            st.divider()
            st.subheader("Report preview – review before distribution")
            charts = build_report_charts(chart_data)
            if charts:
                st.subheader("Project dashboard")
                st.image(charts["progress"], use_container_width=True)
                c_tasks, c_raid = st.columns(2)
                if "tasks" in charts:
                    c_tasks.image(charts["tasks"], caption="Task status distribution", use_container_width=True)
                else:
                    c_tasks.info("Enter task counts to display the task status pie chart.")
                if "raid" in charts:
                    c_raid.image(charts["raid"], caption="Open RAID distribution", use_container_width=True)
                else:
                    c_raid.info("Enter RAID counts to display the RAID pie chart.")
            else:
                st.info("Enter task or RAID counts in the form to add distribution pie charts to the report.")
            st.markdown(report)
            safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", project["name"].lower()).strip("_")
            st.download_button("Download Markdown", data=report.encode("utf-8"),
                               file_name=f"{safe_name}_{saved_type.lower().replace(' ', '_')}.md",
                               mime="text/markdown", width="stretch")
            col_pdf, col_docx = st.columns(2)
            with col_pdf:
                st.download_button("Download colourful PDF", data=report_to_pdf(report, saved_type, chart_data),
                                   file_name=f"{safe_name}_{saved_type.lower().replace(' ', '_')}.pdf",
                                   mime="application/pdf", width="stretch")
            with col_docx:
                st.download_button("Download Word report", data=report_to_docx(report, saved_type, chart_data),
                                   file_name=f"{safe_name}_{saved_type.lower().replace(' ', '_')}.docx",
                                   mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                                   width="stretch")
    else:
        st.info("Create or select a project first.")
