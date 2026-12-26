"""Compatibility re-export for the centralized Phase 7 PermissionPolicy."""

from app.security.permission_policy import (
    PermissionPolicy,
    PolicyDecision,
    PolicyDecisionType,
)

__all__ = ["PermissionPolicy", "PolicyDecision", "PolicyDecisionType"]
