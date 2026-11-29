"""Chart and report helpers for DeliveryPilot AI.

All chart values come from project fields or values explicitly entered by the user.
The module never invents task, RAID, budget, or milestone metrics.
"""
from io import BytesIO
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def _figure_bytes(fig):
    output = BytesIO()
    fig.savefig(output, format="png", dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    output.seek(0)
    return output.getvalue()


def build_report_charts(data):
    """Return PNG bytes for charts with available, non-zero user-provided data."""
    charts = {}

    task_labels = ["Completed", "In progress", "Pending"]
    task_values = [
        max(0, int(data.get("tasks_completed", 0))),
        max(0, int(data.get("tasks_in_progress", 0))),
        max(0, int(data.get("tasks_pending", 0))),
    ]
    if sum(task_values) > 0:
        fig, ax = plt.subplots(figsize=(6.2, 3.8))
        ax.pie(task_values, labels=task_labels, autopct="%1.0f%%", startangle=90,
               colors=["#16A36A", "#F4B942", "#E76F51"],
               wedgeprops={"linewidth": 2, "edgecolor": "white"})
        ax.set_title("Task status distribution", fontsize=14, fontweight="bold", color="#17324D")
        charts["tasks"] = _figure_bytes(fig)

    raid_labels = ["Risks", "Issues", "Dependencies"]
    raid_values = [
        max(0, int(data.get("raid_risks", 0))),
        max(0, int(data.get("raid_issues", 0))),
        max(0, int(data.get("raid_dependencies", 0))),
    ]
    if sum(raid_values) > 0:
        fig, ax = plt.subplots(figsize=(6.2, 3.8))
        ax.pie(raid_values, labels=raid_labels, autopct="%1.0f%%", startangle=90,
               colors=["#E76F51", "#8E5CC2", "#3A86C8"],
               wedgeprops={"linewidth": 2, "edgecolor": "white"})
        ax.set_title("Open RAID item distribution", fontsize=14, fontweight="bold", color="#17324D")
        charts["raid"] = _figure_bytes(fig)

    planned = max(0, min(100, int(data.get("planned_progress", 0))))
    actual = max(0, min(100, int(data.get("actual_progress", 0))))
    fig, ax = plt.subplots(figsize=(7.2, 2.8))
    bars = ax.barh(["Planned", "Actual"], [planned, actual],
                   color=["#3A86C8", "#16A36A"], height=0.55)
    ax.set_xlim(0, 100)
    ax.set_xlabel("Completion (%)")
    ax.set_title("Planned vs actual project progress", fontsize=14, fontweight="bold", color="#17324D")
    ax.grid(axis="x", alpha=.2)
    ax.set_axisbelow(True)
    for bar, value in zip(bars, [planned, actual]):
        ax.text(min(value + 1.5, 96), bar.get_y() + bar.get_height()/2,
                f"{value}%", va="center", fontweight="bold", color="#17324D")
    charts["progress"] = _figure_bytes(fig)
    return charts
