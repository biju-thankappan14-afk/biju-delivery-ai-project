from .ai import generate_text

def _fallback_consulting(problem, industry, audience):
    return f"""# Consulting problem assessment

**Industry:** {industry or 'Not specified'}  
**Audience:** {audience}

## 1. Problem statement
{problem}

## 2. Initial hypotheses to validate
- Process inefficiencies, unclear ownership or fragmented ways of working may be contributing to the observed symptoms.
- Data quality, system limitations or lack of integration may be constraining performance.
- Governance, decision rights and change adoption may need to be assessed.

## 3. Recommended diagnostic approach
1. Interview sponsors, process owners and frontline users.
2. Map the current-state process and identify bottlenecks.
3. Establish a fact base using operational, financial and customer data.
4. Quantify root causes and prioritize improvement opportunities.
5. Validate the target-state design with business stakeholders.

## 4. Potential workstreams
- Strategy and business case
- Process and operating model
- Technology and data
- People, change and capability
- Governance and benefits realization

## 5. Measures of success
Define a baseline and target for cycle time, cost, quality, adoption, customer experience and realized benefits.

## 6. Key assumptions and limitations
This is an initial hypothesis-led assessment based only on the context entered. Validate all hypotheses with client evidence before making investment or delivery decisions.
"""

def build_consulting_analysis(problem, industry, audience):
    prompt = f"""Create a structured consulting assessment for this client context.
Industry: {industry}
Audience: {audience}
Context: {problem}

Include: executive perspective, problem statement, hypotheses/root-cause tree, diagnostic questions, options, recommendation, implementation workstreams, KPIs, assumptions and risks. Be specific but do not invent client facts. Mark hypotheses as hypotheses."""
    return generate_text(prompt) or _fallback_consulting(problem, industry, audience)

def _fallback_plan(name, objective, months, methodology, complexity):
    phases = [
        ("Mobilize & Discover", 0.15, "Kick-off, stakeholder mapping, requirements and current-state assessment"),
        ("Design", 0.18, "Target operating model, solution architecture and design sign-off"),
        ("Build & Configure", 0.32, "Configuration, development, migration preparation and integrations"),
        ("Validate", 0.18, "System integration testing, UAT, defect resolution and readiness"),
        ("Deploy", 0.10, "Cutover rehearsal, go-live and communications"),
        ("Stabilize & Close", 0.07, "Hypercare, handover, benefits baseline and closure")
    ]
    lines = [f"# {name} — Delivery Plan", f"\n**Duration:** {months} months  \n**Method:** {methodology}  \n**Complexity:** {complexity}\n",
             f"## Objective\n{objective}\n", "## Delivery phases"]
    for i,(phase,weight,desc) in enumerate(phases,1):
        start = max(1, round((i-1)*months/len(phases))+1)
        end = max(start, round(i*months/len(phases)))
        lines.append(f"### {i}. {phase} (Month {start}–{end})\n{desc}\n")
        lines.append("- Key activities: confirm scope; assign accountable owner; manage dependencies; review acceptance criteria.")
        lines.append("- Exit criteria: documented deliverables reviewed and formally accepted by the relevant owner.\n")
    lines += [
        "## Core workstreams",
        "1. Business and process: requirements, process design and business readiness.",
        "2. Technology and data: architecture, configuration, integrations, migration and security.",
        "3. Testing and quality: test strategy, scenarios, defect triage and acceptance.",
        "4. Change and adoption: stakeholder engagement, communications, training and adoption.",
        "5. PMO and governance: plan, RAID, financials, decisions, reporting and quality assurance.",
        "\n## Illustrative milestones",
        "| Milestone | Target | Evidence of completion |",
        "|---|---:|---|",
        "| Mobilization approved | Month 1 | Charter and governance signed off |",
        "| Requirements baseline | Month 1 | Prioritized requirements approved |",
        "| Solution design approved | Month 2 | Design authority approval |",
        "| Build complete | Mid-project | Configuration and integrations ready |",
        "| UAT sign-off | Month before go-live | Business acceptance recorded |",
        "| Go-live | Final month | Cutover approval and production validation |",
        "| Closure | Final month | Handover and closure report accepted |",
        "\n## Governance cadence",
        "- Weekly workstream reviews and RAID updates.",
        "- Weekly PMO delivery review.",
        "- Fortnightly sponsor / steering committee.",
        "- Stage-gate approval at design, build, UAT and go-live.",
        "\n## Planning assumptions",
        "- Named business owners and subject-matter experts are available.",
        "- Scope and acceptance criteria are baselined early.",
        "- Data, environments, vendors and approvals are available to plan.",
        "- Dates are indicative and must be recalculated against actual resource capacity and dependencies.",
        "\n## Immediate next steps",
        "1. Confirm scope, exclusions and measurable outcomes.",
        "2. Validate workstream leads, resource capacity and dependencies.",
        "3. Convert the roadmap into an owner-level plan with effort estimates.",
        "4. Baseline milestones and establish change control."
    ]
    return "\n".join(lines)

def build_project_plan(name, objective, months, methodology, complexity):
    prompt = f"""Build a practical project delivery plan in Markdown.
Project: {name}
Objective/scope: {objective}
Duration: {months} months
Methodology: {methodology}
Complexity: {complexity}

Include executive summary, scope boundaries, phases with month ranges, workstreams, a WBS with deliverables and acceptance criteria, milestone table, roles/RACI suggestions, governance cadence, assumptions, dependencies, risks and first 30-day actions. Dates must fit the stated duration. Do not invent named people or budgets."""
    return generate_text(prompt, "You are a senior project delivery lead and PMO advisor. Produce implementation-ready but clearly qualified plans.") or _fallback_plan(name, objective, months, methodology, complexity)

def _fallback_raid(name, context, count):
    templates = [
        ("Risk","Requirements change after baseline","Scope / Business","High","Maintain change control; assess impact before approval","Project Manager"),
        ("Risk","Key subject-matter experts are unavailable","Resource","Medium","Secure named allocation and deputy coverage","Workstream Lead"),
        ("Risk","Data quality is insufficient for migration","Data","High","Profile data early; agree cleansing owners and thresholds","Data Lead"),
        ("Assumption","Business owners will attend design and UAT","People","Medium","Confirm capacity and calendar commitments","Sponsor"),
        ("Issue","Decision turnaround may delay workstream progress","Governance","Medium","Set decision SLAs and escalation route","PMO Lead"),
        ("Dependency","Environment readiness is required before testing","Technology","High","Track environment plan and entry criteria","Technical Lead"),
        ("Risk","Change adoption is lower than expected","Change","Medium","Run stakeholder impact assessment and role-based training","Change Lead"),
        ("Dependency","Vendor integration specifications are required","External","High","Agree interface ownership and delivery dates","Solution Lead"),
        ("Risk","Cutover activities exceed the available window","Deployment","Medium","Develop cutover runbook and rehearse with rollback criteria","Deployment Lead"),
        ("Assumption","Scope and success measures can be agreed in mobilization","Scope","Medium","Obtain sponsor sign-off on charter and KPIs","Sponsor"),
        ("Issue","Benefits baseline data may be incomplete","Benefits","Medium","Assign metric owners and validate baseline sources","Business Lead"),
        ("Risk","Security or compliance review identifies late changes","Compliance","High","Engage security and compliance teams during design","Security Lead"),
        ("Dependency","Training materials depend on approved future processes","Change","Medium","Sequence training design after process sign-off","Change Lead"),
        ("Risk","Cross-workstream dependencies are not actively managed","Integration","Medium","Maintain integrated plan and weekly dependency review","PMO Lead"),
        ("Issue","Acceptance criteria are not consistently defined","Quality","Medium","Create deliverable acceptance checklist and sign-off owners","Quality Lead"),
        ("Risk","Resource capacity conflicts with business-as-usual activity","Resource","High","Validate allocations and agree backfill or phased participation","Sponsor")
    ]
    rows = templates[:count]
    out = [f"# RAID Register — {name}", f"\n**Project context:** {context}", "\n> Initial AI-assisted register. Validate probability, impact, owners and due dates with the project team.\n",
           "| ID | Type | Description | Category | Priority | Mitigation / action | Suggested owner |",
           "|---|---|---|---|---|---|---|"]
    for i,r in enumerate(rows,1):
        out.append("| RAI-{0:03d} | {1} | {2} | {3} | {4} | {5} | {6} |".format(i,*r))
    out += ["\n## Review cadence", "- Review high-priority items weekly.", "- Assign one accountable owner and due date to every active item.", "- Escalate items outside the project manager's authority.", "- Close items only with evidence and recorded decision."]
    return "\n".join(out)

def build_raid(name, context, count):
    prompt = f"""Create a RAID register in Markdown for project {name}.
Context: {context}
Generate approximately {count} realistic items across Risks, Assumptions, Issues and Dependencies.
Table columns: ID, Type, Description, Category, Probability, Impact, Priority, Mitigation/action, Suggested owner, Trigger or due date.
Do not claim these are confirmed facts. Mark them as draft hypotheses to validate. Include review cadence and escalation guidance."""
    return generate_text(prompt, "You are an experienced PMO risk and issue manager. Be specific, actionable and avoid false certainty.") or _fallback_raid(name, context, count)

def build_status_report(project, progress, health, accomplishments, next_steps, blockers, report_type="Weekly Status Report"):
    report_guidance = {
        "Weekly Status Report": "Focus on this week's delivery progress, completed work, immediate blockers, actions for the next week and decisions needed now.",
        "Monthly Executive Report": "Focus on month-on-month performance where evidence is supplied, milestone progress, delivery outlook, KPI commentary, material changes, resource/budget concerns if supplied, and leadership recommendations. Clearly state when prior-month comparisons or budget data are unavailable.",
        "Steering Committee Report": "Write for senior sponsors. Lead with decisions required, strategic delivery confidence, critical path, escalations, major risks, milestone outlook, and concise sponsor-level recommendations."
    }.get(report_type, "Provide a balanced executive project status report.")
    prompt = f"""Create a polished {report_type} in Markdown.
Project: {project['name']}
Client: {project['client']}
Objective: {project['objective']}
Start date: {project.get('start_date', 'Not provided')}
Target end date: {project['end_date']}
Progress: {progress}%
RAG: {health}
Accomplishments: {accomplishments}
Next steps: {next_steps}
Blockers/decisions: {blockers}

Report guidance: {report_guidance}
Include a clear title, reporting context, executive summary, delivery status, progress, achievements, upcoming priorities, risks/blockers, decisions required and outlook as appropriate. Do not invent data, owners, dates, budgets, KPI values or historical comparisons. Explicitly label missing information as not provided."""
    fallback = f"""# Executive Project Status — {project['name']}

**Reporting date:** Current reporting cycle  
**Overall status:** {health}  
**Reported completion:** {progress}%  
**Target end date:** {project['end_date']}

## Executive summary
The project is reported as **{health}** with {progress}% completion. Status should be validated against the approved baseline, milestone evidence and forecast.

## Accomplishments
{accomplishments or 'Not provided. Update with completed deliverables and evidence.'}

## Priorities for next period
{next_steps or 'Not provided. Confirm the next critical activities and accountable owners.'}

## Blockers and decisions required
{blockers or 'No blockers entered. Confirm whether any decisions or escalations are required.'}

## Management attention
- Review schedule variance against the approved baseline.
- Confirm forecast completion date and resource capacity.
- Validate open high-priority RAID items and recovery actions.

## Outlook
This report is based on user-entered status information and is not independently verified.
"""
    return generate_text(prompt, "You are a PMO director writing a concise, factual steering committee report.") or fallback
