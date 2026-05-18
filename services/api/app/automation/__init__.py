"""
Automation policy facade — wraps sandboxed subprocess helpers.

WHY: satisfies the modular layout (`automation/` package) without duplicating
logic already implemented in `app/services/automation.py`.
"""

from app.services import automation

__all__ = ["automation"]
