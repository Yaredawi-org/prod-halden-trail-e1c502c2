import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


class PolicyConfig:
    def __init__(self, data: Optional[Dict[str, Any]] = None):
        d = data or {}
        self.test_mode_only: bool = d.get("test_mode_only", True)
        self.idempotency_required: bool = d.get("idempotency_required", True)
        self.standard_window_days: int = d.get("standard_window_days", 14)
        self.late_window_days: int = d.get("late_window_days", 60)
        self.defect_window_days: int = d.get("defect_window_days", 365)
        self.approval_limit_usd: float = float(d.get("approval_limit_usd", 300.0))
        self.hardware_approval_amount_usd: float = float(d.get("hardware_approval_amount_usd", 300.0))
        self.fee_usd: float = float(d.get("fee_usd", 0.0))
        self.label_fee_usd: float = float(d.get("label_fee_usd", 0.0))
        self.approval_channel: str = d.get("approval_channel", "#it-ops")
        self.escalation_channels: List[str] = d.get("escalation_channels", ["#it-ops"])
        self.reply_signature: str = d.get("reply_signature", "— Automated Refund Bot")
        self.loan_max_duration_days: int = int(d.get("loan_max_duration_days", 14))
        self.refund_amount_limit_usd: Optional[float] = d.get("refund_amount_limit_usd")
        self.refund_product_categories_excluded: List[str] = d.get("refund_product_categories_excluded", [])
        self.refund_time_window_days: Optional[int] = d.get("refund_time_window_days", 14)

    def update(self, updates: Dict[str, Any]) -> None:
        for key, val in updates.items():
            if hasattr(self, key):
                setattr(self, key, val)


DEFAULT_POLICY = PolicyConfig({
    "test_mode_only": True,
    "idempotency_required": True,
    "standard_window_days": 14,
    "late_window_days": 60,
    "defect_window_days": 365,
    "approval_limit_usd": 300.0,
    "hardware_approval_amount_usd": 300.0,
    "fee_usd": 0.0,
    "label_fee_usd": 0.0,
    "approval_channel": "#it-ops",
    "escalation_channels": ["#it-ops"],
    "reply_signature": "— Automated Refund Bot",
    "loan_max_duration_days": 14,
    "refund_amount_limit_usd": 300.0,
    "refund_product_categories_excluded": ["final_sale", "gift_card"],
    "refund_time_window_days": 14,
})
