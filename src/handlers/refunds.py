from datetime import datetime, timezone
from typing import Any, Dict, Tuple
from src.config import PolicyConfig
from src.rpc import RpcClient


def parse_iso(ts_str: str) -> datetime:
    clean = ts_str.replace("Z", "+00:00")
    return datetime.fromisoformat(clean)


def evaluate_refund_policy(payload: Dict[str, Any], virtual_now: str, policy: PolicyConfig) -> Tuple[bool, str]:
    # Check category
    category = payload.get("product_category") or payload.get("category")
    if category and category.lower() in [c.lower() for c in policy.refund_product_categories_excluded]:
        return False, f"Category '{category}' is excluded from automated refunds."

    # Check amount
    amount = payload.get("amount_usd") or payload.get("amount")
    if amount is not None:
        amount_val = float(amount)
        limit = policy.refund_amount_limit_usd or policy.approval_limit_usd
        if amount_val > limit:
            return False, f"Requested amount ${amount_val:.2f} exceeds auto-approval threshold ${limit:.2f}."

    # Check purchase/order date vs window
    order_date_str = payload.get("purchase_date") or payload.get("order_date") or payload.get("item_delivery_date")
    if order_date_str and virtual_now:
        try:
            order_dt = parse_iso(order_date_str)
            now_dt = parse_iso(virtual_now)
            diff_days = (now_dt - order_dt).total_seconds() / 86400.0
            max_window = policy.refund_time_window_days or policy.standard_window_days
            is_defect = payload.get("is_defect", False) or payload.get("reason") == "defect"
            if is_defect:
                max_window = policy.defect_window_days

            if diff_days > max_window:
                return False, f"Refund requested {diff_days:.1f} days after order, exceeding allowed window of {max_window} days."
        except Exception:
            pass

    return True, "Complies with policy."


def handle_refund_request(payload: Dict[str, Any], virtual_now: str, policy: PolicyConfig, rpc: RpcClient) -> Dict[str, Any]:
    ticket_id = payload.get("ticket_id") or payload.get("id") or "unknown_ticket"
    customer_email = payload.get("customer_email") or "customer"
    valid, reason = evaluate_refund_policy(payload, virtual_now, policy)

    if valid:
        # Auto-approve & reply to customer
        reply_text = f"Hello,\n\nYour refund request has been approved in accordance with our policy.\n\n{policy.reply_signature}"
        rpc.call_world("helpdesk_reply", {
            "ticket_id": ticket_id,
            "body": reply_text,
            "recipient": customer_email
        }, idempotency_key=f"reply-approve-{ticket_id}")

        rpc.call_world("helpdesk_set_status", {
            "ticket_id": ticket_id,
            "status": "resolved"
        }, idempotency_key=f"status-resolve-{ticket_id}")

        return {"status": "handled", "summary": f"Refund request auto-approved for ticket {ticket_id}."}
    else:
        # Escalate to human operator
        escalation_note = f"Policy check failed: {reason}. Escalated for human review."
        rpc.call_world("helpdesk_note", {
            "ticket_id": ticket_id,
            "body": escalation_note
        }, idempotency_key=f"note-escalate-{ticket_id}")

        rpc.call_world("helpdesk_set_status", {
            "ticket_id": ticket_id,
            "status": "escalated"
        }, idempotency_key=f"status-escalate-{ticket_id}")

        for ch in policy.escalation_channels:
            rpc.call_world("teamchat_post", {
                "channel": ch,
                "message": f"⚠️ Refund escalation for ticket #{ticket_id}: {reason}"
            }, idempotency_key=f"chat-escalate-{ticket_id}-{ch}")

        return {"status": "handled", "summary": f"Refund escalated to {policy.escalation_channels} for ticket {ticket_id}: {reason}"}
