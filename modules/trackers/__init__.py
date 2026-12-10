"""EOS optional ``trackers`` module: Selective Working-Set Tracker & CRM Bridge.

100% pure Python 3.10+ stdlib + PyYAML with zero network imports.
"""
from __future__ import annotations

try:
    from .bridge import (
        CARD_SCHEMA,
        DEFAULT_TRACKER_IMPORT_LIMIT,
        EXTERNAL_SYNC_AUTHOR,
        MAX_THIN_CARD_CHARS,
        MAX_TRACKER_IMPORT_LIMIT,
        MODULE_NAME,
        SUPPORTED_PROVIDERS,
        TRACKER_EXPORT_MARKER,
        TRACKER_GATE_VERDICTS,
        evaluate_tracker_import_gate,
        export_status,
        extract_pagination_info,
        register_cli,
        scan_text_for_pii,
        site_snapshot,
        sync_import,
        sync_plan,
        validate,
    )
    from .observability import (
        OBSERVABILITY_PROVIDERS,
        scrub_observability_payload,
        scrub_observability_text,
    )
except ImportError:  # pragma: no cover - direct path loading fallback
    from bridge import (  # type: ignore[no-redef]
        CARD_SCHEMA,
        DEFAULT_TRACKER_IMPORT_LIMIT,
        EXTERNAL_SYNC_AUTHOR,
        MAX_THIN_CARD_CHARS,
        MAX_TRACKER_IMPORT_LIMIT,
        MODULE_NAME,
        SUPPORTED_PROVIDERS,
        TRACKER_EXPORT_MARKER,
        TRACKER_GATE_VERDICTS,
        evaluate_tracker_import_gate,
        export_status,
        extract_pagination_info,
        register_cli,
        scan_text_for_pii,
        site_snapshot,
        sync_import,
        sync_plan,
        validate,
    )
    from observability import (  # type: ignore[no-redef]
        OBSERVABILITY_PROVIDERS,
        scrub_observability_payload,
        scrub_observability_text,
    )

__all__ = [
    "CARD_SCHEMA",
    "DEFAULT_TRACKER_IMPORT_LIMIT",
    "EXTERNAL_SYNC_AUTHOR",
    "MAX_THIN_CARD_CHARS",
    "MAX_TRACKER_IMPORT_LIMIT",
    "MODULE_NAME",
    "OBSERVABILITY_PROVIDERS",
    "SUPPORTED_PROVIDERS",
    "TRACKER_EXPORT_MARKER",
    "TRACKER_GATE_VERDICTS",
    "evaluate_tracker_import_gate",
    "export_status",
    "extract_pagination_info",
    "register_cli",
    "scan_text_for_pii",
    "scrub_observability_payload",
    "scrub_observability_text",
    "site_snapshot",
    "sync_import",
    "sync_plan",
    "validate",
]
