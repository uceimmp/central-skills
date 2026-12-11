from __future__ import annotations

import os
from pathlib import Path
import tomllib


def load_config(path: str | Path | None = None) -> dict:
    """Load TOML config if present, otherwise return an empty mapping."""
    if path is None:
        path = os.environ.get("CENTRAL_SKILLS_CONFIG")
    if not path:
        return {}

    config_path = Path(path).expanduser()
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")
    with config_path.open("rb") as handle:
        return tomllib.load(handle)


def setting(config: dict, cli_value: str | None, key: str, env_name: str, default: str) -> str:
    """Resolve cli -> config -> environment -> default."""
    if cli_value is not None:
        return cli_value
    if key in config:
        return str(config[key])
    env_value = os.environ.get(env_name)
    return env_value if env_value else default
