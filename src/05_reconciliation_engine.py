"""Stage 06 – Order Reconciliation Engine.

Audits Orders, Payments, and Deliveries WITHOUT modifying financial transactions.
Identifies all six required exception classes, assigns severity & recommended action,
and exports structured Excel & CSV reconciliation reports.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import config
from src.utils import write_styled_excel


ISSUE_COLUMNS = [
    "Issue ID",
    "Order ID",
    "Issue Type",
    "Expected Value",
    "Actual Value",
    "Severity",
    "Description",
    "Recommended Action",
]


def reconcile_datasets(
    orders: pd.DataFrame,
    payments: pd.DataFrame,
    deliveries: pd.DataFrame,
    tolerance: float = config.PAYMENT_TOLERANCE_INR,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run all six reconciliation rules on cleaned DataFrames.

    Never mutates input financial data. Returns (issues_df, summary_df).
    """
    issues: list[dict[str, object]] = []
    seq = 1

    def add_issue(
        order_id: str,
        issue_type: str,
        expected: object,
        actual: object,
        severity: str,
        description: str,
        action: str,
    ) -> None:
        nonlocal seq
        issues.append({
            "Issue ID": f"REC-{seq:05d}",
            "Order ID": order_id,
            "Issue Type": issue_type,
            "Expected Value": str(expected),
            "Actual Value": str(actual),
            "Severity": severity,
            "Description": description,
            "Recommended Action": action,
        })
        seq += 1

    order_map = orders.set_index("order_id") if not orders.empty else pd.DataFrame()
    valid_order_ids = set(orders["order_id"].astype(str)) if not orders.empty else set()

    pay_by_order = (
        payments.groupby("order_id") if not payments.empty else {}
    )
    paid_success_orders = set(
        payments.loc[payments["payment_status"] == "SUCCESS", "order_id"].astype(str)
    ) if not payments.empty else set()

    del_by_order = (
        deliveries.groupby("order_id") if not deliveries.empty else {}
    )
    orders_with_payment = set(payments["order_id"].dropna().astype(str)) if not payments.empty else set()
    orders_with_delivery = set(deliveries["order_id"].dropna().astype(str)) if not deliveries.empty else set()

    # RULE 1: Orders without payment records (exclude zero-value or wait—audit all active/cancelled orders lacking payment)
    for _, ord_row in orders.iterrows():
        oid = str(ord_row["order_id"])
        amt = float(ord_row["order_amount"])
        ostatus = str(ord_row["order_status"]).upper()
        if oid not in orders_with_payment:
            sev = "HIGH" if ostatus in {"DELIVERED", "SHIPPED"} else "MEDIUM"
            add_issue(
                order_id=oid,
                issue_type="ORDER_WITHOUT_PAYMENT",
                expected=f"Payment record for ₹{amt:,.2f}",
                actual="NO_PAYMENT_RECORD",
                severity=sev,
                description=f"Order {oid} ({ostatus}) worth ₹{amt:,.2f} has no matching payment record.",
                action="Verify COD settlement status or check payment gateway logs for missing webhook.",
            )

    # RULE 2: Payments without matching orders (orphan payments)
    for _, pay_row in payments.iterrows():
        oid = str(pay_row["order_id"]) if pd.notna(pay_row["order_id"]) else "UNKNOWN"
        pamt = float(pay_row["payment_amount"])
        pstatus = str(pay_row["payment_status"]).upper()
        pid = str(pay_row["payment_id"])
        if oid not in valid_order_ids:
            sev = "CRITICAL" if pstatus == "SUCCESS" else "MEDIUM"
            add_issue(
                order_id=oid,
                issue_type="ORPHAN_PAYMENT_NO_ORDER",
                expected="Valid matching Order ID",
                actual=f"{pid} ({pstatus}, ₹{pamt:,.2f})",
                severity=sev,
                description=f"Payment {pid} (₹{pamt:,.2f}, {pstatus}) references missing/rejected order {oid}.",
                action="Trace payment reference against rejected orders or initiate refund review if invalid.",
            )

    # RULE 3: Order and payment amount mismatches (for SUCCESS payments on valid orders)
    if not payments.empty and not orders.empty:
        matched_success = payments[
            (payments["order_id"].isin(valid_order_ids))
            & (payments["payment_status"] == "SUCCESS")
        ]
        # Aggregate successful payment totals per order to handle split payments safely
        agg_paid = matched_success.groupby("order_id", as_index=False)["payment_amount"].sum()
        for _, row in agg_paid.iterrows():
            oid = str(row["order_id"])
            paid_amt = round(float(row["payment_amount"]), 2)
            exp_amt = round(float(order_map.loc[oid, "order_amount"]), 2)
            diff = round(paid_amt - exp_amt, 2)
            if abs(diff) > tolerance:
                sev = "CRITICAL" if abs(diff) >= 1000 else "HIGH"
                direction = "Overpaid" if diff > 0 else "Underpaid"
                add_issue(
                    order_id=oid,
                    issue_type="PAYMENT_AMOUNT_MISMATCH",
                    expected=f"₹{exp_amt:,.2f}",
                    actual=f"₹{paid_amt:,.2f}",
                    severity=sev,
                    description=(
                        f"{direction} order {oid}: expected ₹{exp_amt:,.2f}, "
                        f"received ₹{paid_amt:,.2f} (variance ₹{diff:+,.2f})."
                    ),
                    action="Review gateway settlement, coupon discounts, or partial capture; reconcile with Finance.",
                )

    # RULE 4: Cancelled orders with successful payments
    if not orders.empty:
        cancelled_orders = orders[orders["order_status"].str.upper() == "CANCELLED"]
        for _, ord_row in cancelled_orders.iterrows():
            oid = str(ord_row["order_id"])
            if oid in paid_success_orders:
                paid_total = float(
                    payments.loc[
                        (payments["order_id"] == oid) & (payments["payment_status"] == "SUCCESS"),
                        "payment_amount",
                    ].sum()
                )
                add_issue(
                    order_id=oid,
                    issue_type="CANCELLED_ORDER_PAID",
                    expected="REFUNDED or FAILED payment",
                    actual=f"SUCCESS (₹{paid_total:,.2f})",
                    severity="CRITICAL",
                    description=f"Order {oid} is CANCELLED but has successful payment(s) totaling ₹{paid_total:,.2f}.",
                    action="Initiate refund verification immediately and update customer billing ledger.",
                )

    # RULE 5: Paid orders with missing delivery records (exclude CANCELLED orders already caught)
    if not orders.empty:
        for _, ord_row in orders.iterrows():
            oid = str(ord_row["order_id"])
            ostatus = str(ord_row["order_status"]).upper()
            if oid in paid_success_orders and ostatus != "CANCELLED" and oid not in orders_with_delivery:
                add_issue(
                    order_id=oid,
                    issue_type="PAID_ORDER_MISSING_DELIVERY",
                    expected="Active or completed Delivery record",
                    actual="NO_DELIVERY_RECORD",
                    severity="HIGH",
                    description=f"Paid order {oid} (status: {ostatus}) has successful payment but no delivery record.",
                    action="Confirm warehouse fulfillment dispatch and create tracking record with courier partner.",
                )

    # RULE 6: Deliveries marked DELIVERED when order is CANCELLED
    if not deliveries.empty and not orders.empty:
        merged_del = deliveries[deliveries["order_id"].isin(valid_order_ids)].merge(
            orders[["order_id", "order_status"]], on="order_id", how="inner"
        )
        conflicts = merged_del[
            (merged_del["order_status"].str.upper() == "CANCELLED")
            & (merged_del["delivery_status"].str.upper() == "DELIVERED")
        ]
        for _, row in conflicts.iterrows():
            oid = str(row["order_id"])
            did = str(row["delivery_id"])
            courier = str(row.get("courier_partner", "Unknown"))
            add_issue(
                order_id=oid,
                issue_type="CANCELLED_ORDER_DELIVERED",
                expected="CANCELLED / RTO delivery status",
                actual=f"DELIVERED ({did} via {courier})",
                severity="CRITICAL",
                description=f"Order {oid} is CANCELLED, yet courier {courier} ({did}) reports DELIVERED.",
                action="Investigate courier Proof of Delivery (POD), verify order cancellation timestamp, and resolve inventory loss.",
            )

    issues_df = pd.DataFrame(issues, columns=ISSUE_COLUMNS)

    if not issues_df.empty:
        summary_df = (
            issues_df.groupby(["Issue Type", "Severity"], as_index=False)
            .size()
            .rename(columns={"size": "Issue Count"})
            .sort_values(by="Issue Count", ascending=False)
            .reset_index(drop=True)
        )
        totals_row = pd.DataFrame([{
            "Issue Type": "TOTAL_ISSUES",
            "Severity": "ALL",
            "Issue Count": int(summary_df["Issue Count"].sum()),
        }])
        summary_df = pd.concat([summary_df, totals_row], ignore_index=True)
    else:
        summary_df = pd.DataFrame(columns=["Issue Type", "Severity", "Issue Count"])

    return issues_df, summary_df


def run_reconciliation() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Execute Stage 06 reconciliation engine using cleaned datasets and save reports."""
    print("=" * 72)
    print("STAGE 06 – ORDER RECONCILIATION ENGINE")
    print("=" * 72)

    orders = pd.read_csv(config.PROCESSED_FILES["cleaned_orders"])
    payments = pd.read_csv(config.PROCESSED_FILES["cleaned_payments"])
    deliveries = pd.read_csv(config.PROCESSED_FILES["cleaned_deliveries"])

    issues_df, summary_df = reconcile_datasets(orders, payments, deliveries)

    # Save CSV and styled Excel deliverables
    issues_df.to_csv(config.REPORT_FILES["reconciliation_csv"], index=False)

    severity_summary = (
        issues_df["Severity"].value_counts().reset_index()
        if not issues_df.empty
        else pd.DataFrame(columns=["Severity", "Count"])
    )
    if not severity_summary.empty:
        severity_summary.columns = ["Severity", "Count"]

    write_styled_excel(
        {
            "Reconciliation_Summary": summary_df,
            "Severity_Breakdown": severity_summary,
            "All_Issues": issues_df,
        },
        config.REPORT_FILES["reconciliation_xlsx"],
    )

    print("\nReconciliation Summary:")
    print(summary_df.to_string(index=False))
    print(f"\n[SAVED] {config.REPORT_FILES['reconciliation_xlsx']}")
    print(f"[SAVED] {config.REPORT_FILES['reconciliation_csv']}")

    return issues_df, summary_df


if __name__ == "__main__":
    run_reconciliation()
