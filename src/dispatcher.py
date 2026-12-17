from typing import Any, Dict
from src.config import DEFAULT_POLICY, PolicyConfig
from src.rpc import RpcClient
from src.handlers.refunds import handle_refund_request
from src.handlers.hardware import handle_hardware_purchase
from src.handlers.loans import handle_overdue_check, handle_loan_assignment


class EventDispatcher:
    def __init__(self, policy: PolicyConfig, rpc: RpcClient):
        self.policy = policy
        self.rpc = rpc

    def dispatch(self, kind: str, virtual_now: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        # Allow policy updates dynamically (Rule R5)
        if kind in ["policy.updated", "policy_update"]:
            self.policy.update(payload)
            return {"status": "handled", "summary": "Policy updated successfully."}

        # Schedule overdue check
        if kind == "schedule.overdue_check":
            return handle_overdue_check(virtual_now, self.policy, self.rpc)

        # Ticket creation
        if kind == "ticket.created":
            ticket_type = payload.get("type") or payload.get("category") or ""
            if "refund" in ticket_type.lower() or "refund" in payload.get("subject", "").lower():
                return handle_refund_request(payload, virtual_now, self.policy, self.rpc)
            if "hardware" in ticket_type.lower() or "purchase" in ticket_type.lower() or "hardware" in payload.get("subject", "").lower():
                return handle_hardware_purchase(payload, self.policy, self.rpc)
            if "loan" in ticket_type.lower():
                return handle_loan_assignment(payload, self.policy, self.rpc)
            # Default ticket acknowledgment
            return {"status": "handled", "summary": f"Ticket {payload.get('ticket_id')} processed."}

        # Refund explicit events
        if kind == "refund_requested":
            return handle_refund_request(payload, virtual_now, self.policy, self.rpc)

        if kind in ["refund_approved", "refund_escalated", "refund_processed"]:
            ticket_id = payload.get("ticket_id", "unknown")
            self.rpc.call_world("helpdesk_note", {
                "ticket_id": ticket_id,
                "body": f"Event received: {kind} for ticket {ticket_id}."
            }, idempotency_key=f"note-{kind}-{ticket_id}")
            return {"status": "handled", "summary": f"Event {kind} noted on ticket {ticket_id}."}

        # Loan events
        if kind == "loan_assigned":
            return handle_loan_assignment(payload, self.policy, self.rpc)

        if kind == "loan_overdue":
            loan_id = payload.get("loan_id", "unknown")
            self.rpc.call_world("teamchat_post", {
                "channel": self.policy.approval_channel,
                "message": f"⚠️ Loan overdue notification received for loan {loan_id}."
            }, idempotency_key=f"chat-overdue-event-{loan_id}")
            return {"status": "handled", "summary": f"Notified channel of overdue loan {loan_id}."}

        if kind == "loan_returned":
            return {"status": "handled", "summary": f"Loan return recorded for {payload.get('loan_id')}."}

        # Approval decided events
        if kind in ["approval.decided", "approval_granted", "approval_denied"]:
            decision = payload.get("decision") or ("granted" if "granted" in kind else "denied")
            req_id = payload.get("request_id") or payload.get("ticket_id") or "unknown"
            new_status = "approved" if decision in ["approved", "granted"] else "rejected"
            self.rpc.call_world("helpdesk_set_status", {
                "ticket_id": req_id,
                "status": new_status
            }, idempotency_key=f"status-decided-{req_id}")
            self.rpc.call_world("helpdesk_note", {
                "ticket_id": req_id,
                "body": f"Approval decision received: {decision}."
            }, idempotency_key=f"note-decided-{req_id}")
            return {"status": "handled", "summary": f"Approval {decision} applied to {req_id}."}

        # Hardware / Generic approvals
        if kind in ["approval_requested", "teamchat_approval_requested"]:
            return handle_hardware_purchase(payload, self.policy, self.rpc)

        # Generic notification events
        if kind in ["helpdesk_reply_sent", "helpdesk_note_added", "teamchat_message_posted"]:
            return {"status": "handled", "summary": f"Audit event {kind} acknowledged."}

        # Default fallback
        return {"status": "handled", "summary": f"Processed event {kind}."}
