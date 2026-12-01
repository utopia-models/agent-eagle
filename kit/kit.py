"""The resource kit as code (T-004186): map.yaml of utopia-models/resource-kit (checked out at /srv/resource-kit) loaded by Eagle Eye.

`copy_kinds` in the map names the copy entry each kind of client message copies (follow_up, scheduling, proposal,
payment_ask, onboarding). Drafts and roost rows cite that entry id; the Resources view lists entries by domain.
"""
import os
from pathlib import Path

import yaml

KIT_MAP = Path("/srv/resource-kit") / "map.yaml"


def path():
    for c in (os.environ.get("FLEET_RESOURCE_KIT"), KIT_MAP):
        if c and Path(c).is_file():
            return Path(c)
    raise FileNotFoundError(f"resource kit map.yaml not found ($FLEET_RESOURCE_KIT, then {KIT_MAP})")


def load(p=None):
    return yaml.safe_load(Path(p or path()).read_text())


def entry_for(kind, doc=None):
    """The copy entry (dict) a message of this kind copies; KeyError for an unknown kind."""
    doc = doc or load()
    eid = doc["copy_kinds"][kind]
    return next(e for e in doc["entries"] if e["id"] == eid)


def cite(kind, doc=None):
    return entry_for(kind, doc)["id"]


def resources(doc=None):
    """{domain: [entry summary]} for the Resources view, in map order."""
    doc = doc or load()
    out = {d: [] for d in doc.get("domains", [])}
    for e in doc["entries"]:
        ptr = e.get("pointers") or {}
        urls = [v for v in (ptr.values() if isinstance(ptr, dict) else []) if isinstance(v, str) and v.startswith("http")]
        out.setdefault(e.get("domain"), []).append({"id": e["id"], "target": e.get("target"), "copy": e.get("copy"), "status": e.get("status"),
                                                    "how": e.get("how"), "url": urls[0] if urls else None})
    return {"domains": out, "copy_kinds": doc.get("copy_kinds", {})}
