"""AI-assisted executive reporting for DeliveryPilot AI."""
import json
import os
from datetime import date

from .ai import generate_text

REPORT_TYPES = [
    "Weekly project status report",
    "Monthly executive report",
    "Steering committee report",
]


def _fallback_report(project, report_type, reporting_period, progress, health,
                    accomplishments, priorities, blockers, decisions, milestone_update, context):
    common = f"""# {report_type}: {project['name']}

**Client:** {project.get('client') or 'Not provided'}  
**Reporting period:** {reporting_period}  
**Report generated:** {date.today().isoformat()}  
**Project status:** {project.get('status', 'Not provided')}  
**RAG health:** {health}  
**Reported completion:** {progress}%  
**Target end date:** {project.get('end_date') or 'Not provided'}

## Executive summary
The project is reported at {progress}% completion with a {health} health rating. This summary is based on the project record and information supplied for this reporting period; it has not been independently verified.

## Progress and accomplishments
{accomplishments.strip() or 'No accomplishments were supplied for this reporting period.'}

## Milestones and delivery outlook
{milestone_update.strip() or 'No milestone update was supplied. Confirm milestone dates and evidence against the approved baseline.'}

## Key risks, issues and blockers
{blockers.strip() or 'No blockers were supplied. Confirm the current RAID register before circulation.'}

## Priorities for the next period
{priorities.strip() or 'Next-period priorities have not been supplied.'}

## Decisions and support required
{decisions.strip() or 'No specific decisions were supplied. Confirm whether sponsor or leadership intervention is required.'}

## Additional context
{context.strip() or 'No additional context supplied.'}
"""
    if report_type == "Weekly project status report":
        extra = "## Weekly delivery focus\nReview action owners and due dates, close completed commitments with evidence, and escalate blockers affecting the next critical milestone.\n"
    elif report_type == "Monthly executive report":
        extra = "## Monthly performance commentary\nTrend commentary cannot be calculated without prior-period KPI and milestone history. Compare this month's progress, forecast, budget and delivery outcomes with the previous reporting period before circulation.\n"
    else:
        extra = "## Steering committee discussion points\n1. Confirm the decisions listed above and record accountable decision owners.\n2. Review the highest-impact delivery constraints and recovery options.\n3. Confirm whether scope, timeline, resources or budget require formal change control.\n"
    return common + "\n" + extra + "\n## Data limitations\nThis is a demo-mode draft. Validate all facts, dates, RAG ratings, milestone evidence and decisions with the project manager before approval. No missing information has been inferred.\n"


def generate_project_report(project, report_type, reporting_period, progress, health,
                            accomplishments="", priorities="", blockers="", decisions="",
                            milestone_update="", context=""):
    if report_type not in REPORT_TYPES:
        raise ValueError("Unsupported report type")
    facts = {
        "project": {k: project.get(k) for k in ["id", "name", "client", "objective", "start_date", "end_date", "status", "health", "progress"]},
        "report_type": report_type,
        "reporting_period": reporting_period,
        "reporting_date": date.today().isoformat(),
        "reported_progress_percent": progress,
        "reported_RAG_health": health,
        "accomplishments_supplied_by_project_manager": accomplishments,
        "next_period_priorities_supplied_by_project_manager": priorities,
        "blockers_and_risks_supplied_by_project_manager": blockers,
        "decisions_required_supplied_by_project_manager": decisions,
        "milestone_update_supplied_by_project_manager": milestone_update,
        "additional_context_supplied_by_project_manager": context,
    }
    system = """You are a senior PMO director and management consultant. Write a polished, concise, decision-useful project report in Markdown. Treat the JSON as the complete evidence pack. Use only supplied facts. Never invent dates, owners, budgets, milestones, percentages, achievements, trends, risks or decisions. If information is missing, say 'Not provided' and explain what should be confirmed. Clearly label AI analysis and recommendations separately from verified facts. Do not claim that an item is in a database or RAID register unless the input says so. Use a professional executive tone, meaningful headings, concise bullets and tables where useful. End with data limitations and a project-manager validation checklist."""
    prompt = f"Generate the requested report using this evidence pack:\n{json.dumps(facts, ensure_ascii=False, indent=2)}"
    if os.getenv("OPENAI_API_KEY"):
        result = generate_text(prompt, system)
        if not result or result.startswith("AI provider error:"):
            raise RuntimeError(result or "The AI provider returned an empty response.")
        return result, "AI-generated draft — requires project manager review"
    return _fallback_report(project, report_type, reporting_period, progress, health,
                            accomplishments, priorities, blockers, decisions, milestone_update, context), \
           "Demo-mode draft — add an OpenAI API key for AI-generated analysis"
