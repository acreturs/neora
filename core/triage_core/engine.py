"""Deterministische mSTaRT-Regel-Engine.

Das Sprachmodell entscheidet nie die Kategorie. Die Engine liest den Baum aus
knowledge/mstart.json und arbeitet mit drei Zuständen pro Feld (wahr, falsch,
unbekannt). Bei Unbekanntem liefert sie:
  - alle noch erreichbaren Kategorien,
  - eine vorläufige Kategorie (die dringlichste erreichbare, konservativ),
  - das nächste Feld, nach dem gefragt werden muss.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "knowledge"

# Reihenfolge für "vorläufig": schwarz wird nie vermutet, nur festgestellt.
_PROVISIONAL_ORDER = ["rot", "gelb", "gruen"]


def load_tree(path: Path | None = None) -> dict:
    return json.loads((path or KNOWLEDGE_DIR / "mstart.json").read_text(encoding="utf-8"))


def kreislauf(fields: dict) -> bool | None:
    puls = fields.get("radialispuls")
    rekap = fields.get("rekap_sek")
    if puls is False or (rekap is not None and rekap > 2):
        return False
    if puls is True:
        return True
    return None


@dataclass
class Decision:
    kategorie: str | None            # endgültig, wenn alles Nötige bekannt ist
    vorlaeufig: str                  # konservative Annahme bis dahin
    moeglich: list[str]              # noch erreichbare Kategorien
    naechstes_feld: str | None       # wonach als Nächstes gefragt wird
    frage: str | None
    pfad: list[str] = field(default_factory=list)  # durchlaufene Knoten mit Grund

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def _value(fields: dict, name: str):
    return kreislauf(fields) if name == "kreislauf" else fields.get(name)


def _node_hit(node: dict, v) -> bool | None:
    if v is None:
        return None
    if "groesser" in node:
        return v > node["groesser"]
    return v == node["wenn"]


def _walk(tree: dict, fields: dict, i: int, pfad: list[str]) -> tuple[set[str], str | None, list[str]]:
    """Gibt (erreichbare Kategorien, erstes unbekanntes Feld auf dem Weg, Pfad) zurück."""
    nodes = tree["baum"]
    while i < len(nodes):
        node = nodes[i]
        if "sonst" in node:
            return {node["sonst"]}, None, pfad + [f"{node['id']}: {node['grund']}"]
        hit = _node_hit(node, _value(fields, node["feld"]))
        if hit is True:
            return {node["dann"]}, None, pfad + [f"{node['id']}: {node['grund']}"]
        if hit is None:
            rest, _, _ = _walk(tree, fields, i + 1, pfad)
            return {node["dann"]} | rest, node["feld"], pfad + [f"{node['id']}: unbekannt"]
        pfad = pfad + [f"{node['id']}: nein"]
        i += 1
    raise ValueError("Baum ohne 'sonst'-Knoten")


def decide(fields: dict, tree: dict | None = None) -> Decision:
    tree = tree or load_tree()
    moeglich, offen, pfad = _walk(tree, fields, 0, [])
    if offen is None:
        kat = next(iter(moeglich))
        return Decision(kat, kat, [kat], None, None, pfad)
    frage_feld = "radialispuls" if offen == "kreislauf" else offen
    vorl = next((k for k in _PROVISIONAL_ORDER if k in moeglich), "rot")
    sortiert = [k for k in tree["schwere"] if k in moeglich]
    return Decision(None, vorl, sortiert, frage_feld, tree["felder"][frage_feld]["frage"], pfad)
