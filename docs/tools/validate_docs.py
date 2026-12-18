#!/usr/bin/env python3
"""Phase 01 docs validator: relative links, anchors, mermaid block structure."""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MD = sorted(ROOT.rglob("*.md"))

link_re = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
mermaid_re = re.compile(r"```mermaid\n(.*?)```", re.S)

errors: list[str] = []
warnings: list[str] = []


def slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).strip().lower()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"\s+", "-", text)


anchors: dict[Path, set[str]] = {}
for f in MD:
    s = f.read_text(encoding="utf-8")
    a = set()
    for m in re.finditer(r"^#{1,6}\s+(.*)$", s, re.M):
        a.add(slug(m.group(1)))
    anchors[f] = a

link_count = 0
for f in MD:
    text = f.read_text(encoding="utf-8")
    for label, target in link_re.findall(text):
        if target.startswith(("http://", "https://", "mailto:", "dyn://")):
            continue
        link_count += 1
        if target.startswith("#"):
            if target[1:] not in anchors[f]:
                errors.append(f"{f.relative_to(ROOT)}: missing anchor {target}")
            continue
        path_part, _, frag = target.partition("#")
        dest = (f.parent / path_part).resolve()
        if not dest.exists():
            errors.append(f"{f.relative_to(ROOT)}: broken link -> {target}")
        elif frag and dest.suffix == ".md":
            if frag not in anchors.get(dest, set()):
                warnings.append(f"{f.relative_to(ROOT)}: anchor not found -> {target}")

mm = 0
for f in MD:
    for block in mermaid_re.findall(f.read_text(encoding="utf-8")):
        mm += 1
        stripped = block.strip()
        if not stripped:
            errors.append(f"{f.relative_to(ROOT)}: empty mermaid block")
            continue
        first = stripped.splitlines()[0].strip()
        if not re.match(r"^(flowchart|graph|sequenceDiagram|stateDiagram-v2|stateDiagram|erDiagram|classDiagram|journey|gantt|pie|mindmap|timeline)", first):
            errors.append(f"{f.relative_to(ROOT)}: unknown diagram type '{first}'")
        if stripped.count("[") != stripped.count("]"):
            errors.append(f"{f.relative_to(ROOT)}: unbalanced [ ] in mermaid block")
        if stripped.count('"') % 2:
            errors.append(f"{f.relative_to(ROOT)}: odd number of quotes in mermaid block")

print(f"markdown files : {len(MD)}")
print(f"relative links : {link_count}")
print(f"mermaid blocks : {mm}")
for w in warnings:
    print(f"WARN  {w}")
for e in errors:
    print(f"ERROR {e}")
print("RESULT:", "PASS" if not errors else f"FAIL ({len(errors)} errors)")
sys.exit(1 if errors else 0)
