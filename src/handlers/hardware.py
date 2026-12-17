from typing import Any, Dict
from src.config import PolicyConfig
from src.rpc import RpcClient


def handle_hardware_purchase(payload: Dict[str, Any], policy: PolicyConfig, rpc: RpcClient) -> Dict[str, Any]:
    ticket_id = payload.get("ticket_id") or payload.get("id") or "req-hw"
    cost = float(payload.get("amount_usd") or payload.get("cost") or payload.get("amount", 0.0))
    item_name = payload.get("item_name") or payload.get("hardware_type") or "Hardware Item"
    requester = payload.get("requester") or payload.get("user") or "employee"

    threshold = policy.hardware_approval_amount_usd or policy.approval_limit_usd

    if cost > threshold:
        # Post for human approval in #it-ops channel
        rpc.call_world("teamchat_request_approval", {
            "channel": policy.approval_channel,
            "request_id": ticket_id,
            "summary": f"Hardware purchase approval request: {item_name} for {requester} at ${cost:.2f} (exceeds ${threshold:.2f})",
            "approver_group": "it-ops"
        }, idempotency_key=f"hw-approval-{ticket_id}")

        rpc.call_world("helpdesk_set_status", {
            "ticket_id": ticket_id,
            "status": "pending_approval"
        }, idempotency_key=f"hw-status-pending-{ticket_id}")

        return {"status": "handled", "summary": f"Purchase of {item_name} (${cost:.2f}) exceeds ${threshold:.2f}; posted for approval in {policy.approval_channel}."}
    else:
        # Directly allow / record note
        rpc.call_world("helpdesk_note", {
            "ticket_id": ticket_id,
            "body": f"Hardware purchase of {item_name} (${cost:.2f}) is within pre-approved limit (${threshold:.2f})."
        }, idempotency_key=f"hw-autoapprove-{ticket_id}")

        rpc.call_world("helpdesk_set_status", {
            "ticket_id": ticket_id,
            "status": "approved"
        }, idempotency_key=f"hw-status-approved-{ticket_id}")

        return {"status": "handled", "summary": f"Purchase of {item_name} (${cost:.2f}) auto-approved under threshold ${threshold:.2f}."}
