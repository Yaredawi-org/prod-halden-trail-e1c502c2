from datetime import datetime
from typing import Any, Dict, List
from src.config import PolicyConfig
from src.rpc import RpcClient


def parse_iso(ts_str: str) -> datetime:
    clean = ts_str.replace("Z", "+00:00")
    return datetime.fromisoformat(clean)


def handle_overdue_check(virtual_now: str, policy: PolicyConfig, rpc: RpcClient) -> Dict[str, Any]:
    # Call loans_list_active
    active_loans_resp = rpc.call_world("loans_list_active", {})
    loans: List[Dict[str, Any]] = []
    if isinstance(active_loans_resp, list):
        loans = active_loans_resp
    elif isinstance(active_loans_resp, dict) and "loans" in active_loans_resp:
        loans = active_loans_resp["loans"]

    now_dt = parse_iso(virtual_now)
    max_days = policy.loan_max_duration_days
    overdue_count = 0

    for loan in loans:
        loan_id = loan.get("loan_id") or loan.get("id")
        start_date_str = loan.get("assigned_date") or loan.get("start_date") or loan.get("due_date")
        user = loan.get("user") or loan.get("borrower") or "user"
        asset_name = loan.get("asset_name") or loan.get("item") or "loaned equipment"

        if start_date_str:
            try:
                start_dt = parse_iso(start_date_str)
                duration_days = (now_dt - start_dt).total_seconds() / 86400.0
                if duration_days > max_days:
                    overdue_count += 1
                    rpc.call_world("teamchat_post", {
                        "channel": policy.approval_channel,
                        "message": f"⚠️ Overdue Loan Alert: {asset_name} held by {user} (Loan ID: {loan_id}) for {duration_days:.1f} days (max {max_days} days)."
                    }, idempotency_key=f"overdue-flag-{loan_id}-{virtual_now[:10]}")
            except Exception:
                continue

    return {"status": "handled", "summary": f"Overdue check completed. Flagged {overdue_count} overdue loans out of {len(loans)} active loans."}


def handle_loan_assignment(payload: Dict[str, Any], policy: PolicyConfig, rpc: RpcClient) -> Dict[str, Any]:
    user_id = payload.get("user_id") or payload.get("user")
    asset_id = payload.get("asset_id") or payload.get("equipment_id")
    loan_id = payload.get("loan_id") or f"loan-{user_id}-{asset_id}"
    duration = payload.get("duration_days", policy.loan_max_duration_days)

    if duration > policy.loan_max_duration_days:
        rpc.call_world("teamchat_request_approval", {
            "channel": policy.approval_channel,
            "request_id": loan_id,
            "summary": f"Equipment loan duration exception: {asset_id} requested for {duration} days (policy max: {policy.loan_max_duration_days} days).",
            "approver_group": "it-ops"
        }, idempotency_key=f"loan-approval-{loan_id}")
        return {"status": "handled", "summary": f"Loan duration {duration}d exceeds {policy.loan_max_duration_days}d limit. Escalated for approval."}

    rpc.call_world("assets_assign_loan", {
        "loan_id": loan_id,
        "user_id": user_id,
        "asset_id": asset_id,
        "duration_days": duration,
    }, idempotency_key=f"assign-{loan_id}")

    return {"status": "handled", "summary": f"Loan {loan_id} assigned to {user_id} for {duration} days."}
