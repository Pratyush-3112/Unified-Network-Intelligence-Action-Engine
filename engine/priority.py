"""Priority scoring engine for telecom incidents.

Ranks incidents by business impact using an explainable formula.
Reproduces incidents_final.priority_score and priority_label from raw columns.
"""

from typing import Any, Dict, Optional, Tuple, Union
import pandas as pd
import numpy as np

from engine.loader import DataLoader, load_incidents


def compute_priority_components(df: pd.DataFrame) -> pd.DataFrame:
    """Compute intermediate priority features and score for an incidents dataframe.

    Formulas:
    - sev_pct = percentile rank of severity_z within its issue_type.
    - impact_share = 0.9 for cell_outage, else 0.3 + 0.6 * sev_pct.
    - customers_affected = round(customer_count * impact_share).
    - revenue_at_risk = customers_affected * arpu_monthly / 720 * hours.
    - score = 100 * (0.25*pr(customers_affected) + 0.20*pr(revenue_at_risk)
                     + 0.20*critical_site + 0.25*sev_pct + 0.10*pr(-sentiment_baseline))
    """
    out = df.copy()

    # Percentile rank of severity_z within its issue_type (average method)
    sev_pct = out.groupby("issue_type")["severity_z"].rank(pct=True, method="average")
    out["computed_sev_pct"] = sev_pct

    # Impact share
    is_outage = out["issue_type"] == "cell_outage"
    impact_share = np.where(is_outage, 0.9, 0.3 + 0.6 * sev_pct)
    out["computed_impact_share"] = impact_share

    # Customers affected
    cust_aff = np.round(out["customer_count"] * impact_share).astype(int)
    out["computed_customers_affected"] = cust_aff

    # Revenue at risk
    hours = out["hours"].astype(float)
    arpu = out["arpu_monthly"].astype(float)
    rev_at_risk = np.round(cust_aff * arpu / 720.0 * hours, 2)
    out["computed_revenue_at_risk"] = rev_at_risk

    # Percentile ranks over all incidents
    pr_cust = cust_aff.rank(pct=True, method="average")
    pr_rev = rev_at_risk.rank(pct=True, method="average")
    crit_site = out["critical_site"].astype(float)
    pr_sent = (-out["sentiment_baseline"]).rank(pct=True, method="average")

    # Component contributions in points (out of 100)
    out["pts_customers_affected"] = np.round(25.0 * pr_cust, 2)
    out["pts_revenue_at_risk"] = np.round(20.0 * pr_rev, 2)
    out["pts_critical_site"] = np.round(20.0 * crit_site, 2)
    out["pts_severity"] = np.round(25.0 * sev_pct, 2)
    out["pts_sentiment"] = np.round(10.0 * pr_sent, 2)

    score_raw = (
        25.0 * pr_cust
        + 20.0 * pr_rev
        + 20.0 * crit_site
        + 25.0 * sev_pct
        + 10.0 * pr_sent
    )
    score = np.round(score_raw, 1)
    out["computed_priority_score"] = score

    # Priority labels: Critical >= 70, High >= 55, Medium >= 40, else Low
    labels = pd.Series("Low", index=out.index)
    labels[score >= 40.0] = "Medium"
    labels[score >= 55.0] = "High"
    labels[score >= 70.0] = "Critical"
    out["computed_priority_label"] = labels

    return out


class PriorityEngine:
    """Incident Priority Scoring and Explanation Engine."""

    def __init__(self, incidents_df: Optional[pd.DataFrame] = None):
        if incidents_df is None:
            self.incidents_df = load_incidents()
        else:
            self.incidents_df = incidents_df.copy()

        self.scored_df = compute_priority_components(self.incidents_df)
        self.by_id = self.scored_df.set_index("incident_id")

    def explain(self, incident_id: str) -> Dict[str, Any]:
        """Explain the priority score of an incident with breakdown and human-readable text."""
        if incident_id not in self.by_id.index:
            raise KeyError(f"Incident ID '{incident_id}' not found.")

        row = self.by_id.loc[incident_id]

        pts_cust = float(row["pts_customers_affected"])
        pts_rev = float(row["pts_revenue_at_risk"])
        pts_crit = float(row["pts_critical_site"])
        pts_sev = float(row["pts_severity"])
        pts_sent = float(row["pts_sentiment"])
        score = float(row["computed_priority_score"])
        label = str(row["computed_priority_label"])

        crit_type = str(row.get("critical_type", "none"))
        site_desc = f"Critical Site ({crit_type})" if bool(row["critical_site"]) else "Standard Site"

        explanation_lines = [
            f"Incident {incident_id} ({row['issue_type']} on {row['cell_id']}, {row['vendor']}) has Priority Score {score:.1f} ({label}).",
            f"• Customers Affected: {int(row['computed_customers_affected']):,} customers ({pts_cust:.1f}/25 pts).",
            f"• Revenue at Risk: ₹{float(row['computed_revenue_at_risk']):,.2f} over {float(row['hours']):.1f}h ({pts_rev:.1f}/20 pts).",
            f"• Site Criticality: {site_desc} ({pts_crit:.1f}/20 pts).",
            f"• Technical Severity: Severity z={float(row['severity_z']):.2f}, percentile {float(row['computed_sev_pct'])*100:.1f}% ({pts_sev:.1f}/25 pts).",
            f"• Sentiment Baseline: Baseline score {float(row['sentiment_baseline']):.2f} ({pts_sent:.1f}/10 pts).",
        ]

        return {
            "incident_id": incident_id,
            "cell_id": str(row["cell_id"]),
            "issue_type": str(row["issue_type"]),
            "vendor": str(row["vendor"]),
            "priority_score": score,
            "priority_label": label,
            "hours": float(row["hours"]),
            "customer_count": int(row["customer_count"]),
            "customers_affected": int(row["computed_customers_affected"]),
            "revenue_at_risk": float(row["computed_revenue_at_risk"]),
            "severity_z": float(row["severity_z"]),
            "sev_pct": float(row["computed_sev_pct"]),
            "critical_site": bool(row["critical_site"]),
            "critical_type": crit_type,
            "sentiment_baseline": float(row["sentiment_baseline"]),
            "components": {
                "customers_affected_pts": pts_cust,
                "revenue_at_risk_pts": pts_rev,
                "critical_site_pts": pts_crit,
                "severity_pts": pts_sev,
                "sentiment_pts": pts_sent,
            },
            "total_points": score,
            "explanation": "\n".join(explanation_lines),
        }

    def get_ranked_incidents(
        self,
        status: Optional[str] = "live",
        issue_type: Optional[str] = None,
        priority_label: Optional[str] = None,
    ) -> pd.DataFrame:
        """Get ranked queue of incidents sorted by priority score descending."""
        df = self.scored_df.copy()
        if status:
            df = df[df["status"] == status]
        if issue_type:
            df = df[df["issue_type"] == issue_type]
        if priority_label:
            df = df[df["computed_priority_label"] == priority_label]

        return df.sort_values(by="computed_priority_score", ascending=False)
