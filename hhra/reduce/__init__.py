"""Data reduction rules (see the 'Data reduction rules' tab of the design spec)."""
from .duplicates import resolve_duplicates

__all__ = ["resolve_duplicates"]
