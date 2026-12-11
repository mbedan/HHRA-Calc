"""Run configuration: default rules merged with a run's config.yaml."""
from __future__ import annotations

import copy
from importlib import resources
from pathlib import Path
from typing import Any, Callable

import yaml

ALLOWED_HQ = (0.1, 1.0)


def default_rules() -> dict[str, Any]:
    text = resources.files("hhra").joinpath("rules_default.yaml").read_text(encoding="utf-8")
    return yaml.safe_load(text)


def _merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for key, val in (override or {}).items():
        if isinstance(val, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], val)
        else:
            out[key] = val
    return out


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    cfg = default_rules()
    if path is not None:
        with open(path, encoding="utf-8") as fh:
            cfg = _merge(cfg, yaml.safe_load(fh) or {})
    return cfg


def validate_hq(value: Any) -> float:
    hq = float(value)
    if hq not in ALLOWED_HQ:
        raise ValueError(f"Target HQ must be 0.1 or 1, got {value!r}")
    return hq


def resolve_target_hq(cfg: dict[str, Any], ask: Callable[[str], str] = input) -> float:
    """Return the run's target HQ, asking the user when the config leaves it unset (R6.2)."""
    if cfg.get("target_hq") is not None:
        return validate_hq(cfg["target_hq"])
    while True:
        answer = ask("Target hazard quotient for risk-based screening levels (0.1 or 1): ").strip()
        try:
            cfg["target_hq"] = validate_hq(answer)
            return cfg["target_hq"]
        except ValueError as err:
            print(err)
