from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_LAYOUTS = REPO_ROOT / "examples" / "layouts"
OXEY_ENGLISH = REPO_ROOT / ".external" / "oxeylyzer" / "static" / "layouts" / "english"
MANA_LAYOUTS = REPO_ROOT / ".external" / "mana2" / "data" / "layouts"

EXCLUDED_NAMES = {
    "_test",
    "_test3",
    "prb_test",
}


@dataclass(frozen=True)
class ImportedLayout:
    filename: str
    name: str
    rows: list[list[str]]


def _load_jsonc(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"//.*", "", text)
    text = re.sub(r",(?=\s*[}\]])", "", text)
    return json.loads(text)


def _validated_rows(rows: list[str] | None) -> list[list[str]] | None:
    if not isinstance(rows, list) or len(rows) != 3:
        return None
    tokens = [row.split() for row in rows]
    if any(len(row) != 10 for row in tokens):
        return None
    letters = [
        token
        for row in tokens
        for token in row
        if len(token) == 1 and token.isalpha() and token.islower()
    ]
    if len(set(letters)) != 26:
        return None
    return tokens


def _collect_oxey_imports(existing: set[str]) -> list[ImportedLayout]:
    imports: list[ImportedLayout] = []
    for path in sorted(OXEY_ENGLISH.glob("*.dof")):
        stem = path.stem
        if stem in EXCLUDED_NAMES or stem.lower() in existing:
            continue
        data = _load_jsonc(path)
        rows = _validated_rows(data.get("layers", {}).get("main"))
        if rows is None:
            continue
        imports.append(ImportedLayout(filename=f"{stem}.toml", name=data.get("name", stem), rows=rows))
    return imports


def _collect_mana_imports(existing: set[str]) -> list[ImportedLayout]:
    imports: list[ImportedLayout] = []
    for path in sorted(MANA_LAYOUTS.glob("*.jsonc")):
        stem = path.stem
        if stem in EXCLUDED_NAMES or stem.lower() in existing:
            continue
        data = _load_jsonc(path)
        fingers = data.get("layout", {}).get("fingers")
        if not isinstance(fingers, list) or len(fingers) != 6:
            continue
        chunks = [item.split() for item in fingers]
        if [len(chunk) for chunk in chunks] != [5, 5, 5, 5, 5, 5]:
            continue
        rows = _validated_rows(
            [
                " ".join(chunks[0] + chunks[1]),
                " ".join(chunks[2] + chunks[3]),
                " ".join(chunks[4] + chunks[5]),
            ]
        )
        if rows is None:
            continue
        imports.append(ImportedLayout(filename=f"{stem}.toml", name=stem, rows=rows))
    return imports


def _render_layout(layout: ImportedLayout) -> str:
    text_rows = "\n".join(f'{" ".join(row[:5])}   {" ".join(row[5:])}' for row in layout.rows)
    return (
        f'name = "{layout.name}"\n'
        'geometry = "wadf_wide_angle_v1"\n\n'
        "[positions]\n"
        'keys = """\n'
        f"{text_rows}\n"
        '"""\n'
    )


def main() -> int:
    existing = {path.stem.lower() for path in EXAMPLE_LAYOUTS.glob("*.toml")}
    imports = _collect_oxey_imports(existing)
    existing.update(layout.filename.removesuffix(".toml").lower() for layout in imports)
    imports.extend(_collect_mana_imports(existing))

    for layout in imports:
        target = EXAMPLE_LAYOUTS / layout.filename
        target.write_text(_render_layout(layout), encoding="utf-8")

    print(f"Imported {len(imports)} layouts.")
    for layout in imports:
        print(layout.filename)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
