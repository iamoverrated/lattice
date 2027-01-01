"""Guided Reticulum config parser/writer and diagnostics helpers."""

from __future__ import annotations

import glob
import sys
from pathlib import Path
from typing import Any

COMMUNITY_TCP_PRESETS: list[dict[str, Any]] = [
    {
        "name": "Local Node (127.0.0.1)",
        "target_host": "127.0.0.1",
        "target_port": 4242,
    },
    {
        "name": "RNS Testnet Amsterdam",
        "target_host": "amsterdam.connect.reticulum.network",
        "target_port": 4965,
    },
    {
        "name": "RNS Testnet Dublin",
        "target_host": "dublin.connect.reticulum.network",
        "target_port": 4965,
    },
    {
        "name": "Quad4 Frankfurt",
        "target_host": "frankfurt.rns.quad4.io",
        "target_port": 4965,
    },
    {
        "name": "Beleth RNS Hub",
        "target_host": "rns.beleth.net",
        "target_port": 4242,
    },
]


def resolve_rns_config_path(config_dir: str | None = None) -> Path:
    """Resolve the active Reticulum config file path."""
    if config_dir:
        return Path(config_dir) / "config"
    try:
        import RNS  # type: ignore[import-not-found]

        if getattr(RNS.Reticulum, "configpath", None):
            return Path(str(RNS.Reticulum.configpath))
    except Exception:
        pass
    return Path.home() / ".reticulum" / "config"


def list_serial_ports() -> list[dict[str, str]]:
    """Return available USB/serial ports for RNode setup."""
    ports: list[dict[str, str]] = []
    try:
        import serial.tools.list_ports  # type: ignore[import-not-found]

        for p in serial.tools.list_ports.comports():
            ports.append({
                "device": str(p.device),
                "description": str(p.description or p.device),
            })
        return ports
    except Exception:
        pass

    if sys.platform.startswith("linux"):
        for pattern in ("/dev/ttyUSB*", "/dev/ttyACM*", "/dev/serial/by-id/*"):
            for dev in sorted(glob.glob(pattern)):
                ports.append({"device": dev, "description": Path(dev).name})
    return ports


def _load_config_obj(config_path: Path) -> Any:
    from RNS.vendor.configobj import ConfigObj  # type: ignore[import-not-found]

    if config_path.is_file():
        return ConfigObj(str(config_path), encoding="utf-8")
    cfg = ConfigObj(encoding="utf-8")
    cfg.filename = str(config_path)
    return cfg


def _as_bool(value: Any, default: bool = True) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on", "enabled"}


def read_interfaces_config(config_dir: str | None = None) -> dict[str, Any]:
    """Read structured [interfaces] entries from the Reticulum config."""
    config_path = resolve_rns_config_path(config_dir)
    interfaces: list[dict[str, Any]] = []

    if config_path.is_file():
        try:
            cfg = _load_config_obj(config_path)
            raw_ifaces = cfg.get("interfaces", {})
            if isinstance(raw_ifaces, dict):
                for iface_name, section in raw_ifaces.items():
                    if not isinstance(section, dict):
                        continue
                    enabled = _as_bool(
                        section.get("interface_enabled", section.get("enabled")),
                        default=True,
                    )
                    fields = {
                        str(k): str(v)
                        for k, v in section.items()
                        if k not in {"type", "interface_enabled", "enabled"}
                    }
                    interfaces.append({
                        "name": str(iface_name),
                        "type": str(section.get("type", "Unknown")),
                        "enabled": enabled,
                        "fields": fields,
                    })
        except Exception:
            pass

    return {
        "config_path": str(config_path),
        "interfaces": interfaces,
        "presets": COMMUNITY_TCP_PRESETS,
        "serial_ports": list_serial_ports(),
    }


def read_reticulum_core_settings(config_dir: str | None = None) -> dict[str, Any]:
    """Read structured [reticulum] options from the Reticulum config."""
    config_path = resolve_rns_config_path(config_dir)
    defaults: dict[str, Any] = {
        "enable_transport": False,
        "share_instance": True,
        "shared_instance_port": 37428,
        "loglevel": 4,
    }
    if not config_path.is_file():
        return defaults
    try:
        cfg = _load_config_obj(config_path)
        ret = cfg.get("reticulum", {})
        if isinstance(ret, dict):
            defaults["enable_transport"] = _as_bool(ret.get("enable_transport"), default=False)
            defaults["share_instance"] = _as_bool(ret.get("share_instance"), default=True)
            try:
                defaults["shared_instance_port"] = int(ret.get("shared_instance_port", 37428))
            except Exception:
                pass
            try:
                defaults["loglevel"] = int(ret.get("loglevel", 4))
            except Exception:
                pass
    except Exception:
        pass
    return defaults


def update_reticulum_core_settings(
    enable_transport: bool,
    share_instance: bool,
    shared_instance_port: int = 37428,
    loglevel: int = 4,
    config_dir: str | None = None,
) -> dict[str, Any]:
    """Update structured [reticulum] options in the Reticulum config."""
    config_path = resolve_rns_config_path(config_dir)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    cfg = _load_config_obj(config_path)
    if "reticulum" not in cfg or not isinstance(cfg["reticulum"], dict):
        cfg["reticulum"] = {}
    ret = cfg["reticulum"]
    ret["enable_transport"] = "Yes" if enable_transport else "No"
    ret["share_instance"] = "Yes" if share_instance else "No"
    ret["shared_instance_port"] = str(int(shared_instance_port))
    ret["loglevel"] = str(max(0, min(7, int(loglevel))))
    cfg.write()
    return read_reticulum_core_settings(config_dir)


def upsert_interface_config(
    name: str,
    iface_type: str,
    enabled: bool = True,
    fields: dict[str, Any] | None = None,
    config_dir: str | None = None,
) -> dict[str, Any]:
    """Create or update a [[name]] section under [interfaces] in Reticulum config."""
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Interface name cannot be empty.")

    config_path = resolve_rns_config_path(config_dir)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    cfg = _load_config_obj(config_path)

    if "interfaces" not in cfg or not isinstance(cfg["interfaces"], dict):
        cfg["interfaces"] = {}

    section = cfg["interfaces"].get(clean_name)
    if not isinstance(section, dict):
        section = {}

    section["type"] = iface_type.strip()
    section["interface_enabled"] = "yes" if enabled else "no"
    section.pop("enabled", None)

    for k, v in (fields or {}).items():
        key = str(k).strip()
        if not key:
            continue
        val = "" if v is None else str(v).strip()
        if val == "":
            section.pop(key, None)
        else:
            section[key] = val

    cfg["interfaces"][clean_name] = section
    cfg.write()
    return read_interfaces_config(config_dir)


def apply_live_interface(
    name: str,
    enabled: bool,
    config_dir: str | None = None,
) -> bool:
    """Hot-apply an interface change in standalone RNS without restarting.

    Returns True if applied live, False when managed by an external rnsd.
    """
    try:
        import RNS  # type: ignore[import-not-found]
    except ImportError:
        return False

    rns = RNS.Reticulum.get_instance()
    if rns is None or getattr(rns, "is_connected_to_shared_instance", False):
        return False

    clean_name = name.strip()
    for iface in list(getattr(RNS.Transport, "interfaces", [])):
        if getattr(iface, "name", None) == clean_name:
            try:
                if hasattr(iface, "detach"):
                    iface.detach()
            except Exception:
                pass
            try:
                RNS.Transport.interfaces.remove(iface)
            except ValueError:
                pass

    if not enabled:
        return True

    config_path = resolve_rns_config_path(config_dir)
    cfg = _load_config_obj(config_path)
    raw_ifaces = cfg.get("interfaces", {})
    if not isinstance(raw_ifaces, dict) or clean_name not in raw_ifaces:
        return False

    section = raw_ifaces[clean_name]
    rns._synthesize_interface(section, clean_name)
    return True


def delete_interface_config(name: str, config_dir: str | None = None) -> dict[str, Any]:
    """Delete a named [[name]] section under [interfaces] in Reticulum config."""
    clean_name = name.strip()
    config_path = resolve_rns_config_path(config_dir)
    if config_path.is_file():
        cfg = _load_config_obj(config_path)
        raw_ifaces = cfg.get("interfaces")
        if isinstance(raw_ifaces, dict) and clean_name in raw_ifaces:
            del raw_ifaces[clean_name]
            cfg.write()
    return read_interfaces_config(config_dir)


def diagnose_rns_error(error: str | None, shared_instance: bool, connected: bool) -> str:
    """Return a clear, user-friendly diagnostic hint for RNS connection/port state."""
    if error:
        low = error.lower()
        if "address already in use" in low or "37428" in low or "shared instance" in low:
            return (
                "Port or shared-instance socket conflict detected. Another rnsd or "
                "Reticulum process may be holding the port, or share_instance=Yes is "
                "conflicting with an existing listener."
            )
        if "permission denied" in low or "tty" in low or "serial" in low:
            return (
                "Serial/interface permission error. On Linux, ensure your user is in "
                "the 'dialout' or 'uucp' group and no other program holds the RNode port."
            )
        return f"Reticulum initialization error: {error}"

    if not connected:
        return "Reticulum is offline. Check your interfaces in Network or Settings."
    if shared_instance:
        return "Connected to a local rnsd shared instance (interfaces are managed by rnsd)."
    return "Running in standalone Reticulum mode (Lattice manages interfaces directly)."
