"""Validate a strict General Contract Management import file and optional source manifest."""

import argparse
import json
import re
import unicodedata
from pathlib import Path


TRANSLATIONS = {"translation", "translation_tc"}
REQUIRED = {"title", "content"}
FORBIDDEN_ID_CHARS = set("\"'&<>\\")
RESERVED_IDS = {
    "$contract", "__proto__", "constructor", "prototype", "toString", "toLocaleString",
    "hasOwnProperty", "isPrototypeOf", "propertyIsEnumerable", "valueOf",
    "__defineGetter__", "__defineSetter__", "__lookupGetter__", "__lookupSetter__",
}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def reject_non_json(token):
    raise ValueError(f"invalid JSON literal {token!r}")


def load_json(path):
    return json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=unique_object,
        parse_constant=reject_non_json,
    )


def fold(text):
    return re.sub(r"(?<=[a-zA-Z])\s+(?=\d)", "", text.strip()).upper()


def heading_warnings(key, title, short):
    # Advisory only. Browser output and an independent source inventory are authoritative.
    title = title.strip()
    aliases = {fold(key)}
    if short:
        aliases.add(fold(short + " " + key))

    def matches(text):
        if fold(text) in aliases:
            return True
        m = re.fullmatch(r"(?:(.+?)\s+)?(?:sub[- ]?clause|clause)\s+(.+)", text, re.I)
        if m and (not m[1] or fold(m[1]) == fold(short)):
            return fold(m[2]) == fold(key)
        m = re.fullmatch(r"第\s*(.+?)\s*[条條]", text)
        return bool(m and fold(m[1]) == fold(key))

    if matches(title):
        return []
    first, *parts = re.split(r"[:：]|[.．、·–—-](?=\s|$)", title, maxsplit=2)
    if matches(first.strip()):
        if parts and matches(parts[0].strip()):
            return ["repeated heading number"]
        return []
    if re.fullmatch(r"SCHEDULE-\d+", key, re.I):
        return ["technical schedule key: check source label and internal links"]
    if any(matches(title[:m.start()]) for m in re.finditer(r"\s+", title[:160])):
        return ["possible missing separator; check for a duration or amount"]
    return ["heading number missing, different or unsupported; check bookmark and graph"]


def validate(path, manifest_path=None, short_name=None):
    if short_name is not None and not short_name.strip():
        raise ValueError("empty short name")
    warnings = []
    manifest = load_json(manifest_path) if manifest_path else None
    if manifest_path and not isinstance(manifest, dict):
        raise ValueError("expected a manifest object")
    rows = None
    if manifest_path and isinstance(manifest.get("entries"), dict):
        rows = manifest["entries"]
        links = manifest.get("links", [])
        if not isinstance(links, list):
            raise ValueError("links must be an array")
        for link in links:
            if (not isinstance(link, dict) or not isinstance(link.get("from"), str)
                    or link["from"] not in rows or ("item" in link) == ("to" in link)
                    or any(not isinstance(v, str) or not v.strip() for v in link.values())
                    or link.keys() - {"from", "to", "item", "contract"}
                    or ("item" in link and "contract" in link)
                    or ("to" in link and "contract" not in link and link["to"] not in rows)):
                raise ValueError("invalid link or unknown local endpoint")
        declared = manifest.get("shortName")
        if not isinstance(declared, str) or not declared.strip() or not rows:
            raise ValueError("extended manifest requires shortName and nonempty entries")
        if short_name and fold(declared) != fold(short_name):
            raise ValueError("short name differs from source")
        short_name = declared.strip()
        manifest = {}
        for key, row in rows.items():
            if not isinstance(row, dict) or any(not isinstance(row.get(f), str) or not row[f].strip()
                                               for f in ("sourceNumber", "sourceLocation", "expectedTitle")):
                raise ValueError(f"{key}: incomplete source entry")
            if not isinstance(row.get("sourceTitle"), str):
                raise ValueError(f"{key}: sourceTitle must be a string")
            if "graphTitle" in row and (not isinstance(row["graphTitle"], str) or not row["graphTitle"].strip()):
                raise ValueError(f"{key}: invalid graphTitle")
            number = re.sub(r"^(?:sub[- ]?clause|clause|article)\s+", "", row["sourceNumber"].strip(), flags=re.I)
            number = re.sub(r"^第\s*(.+?)\s*[条條]$", r"\1", number)
            if fold(number) != fold(key) and not re.fullmatch(r"SCHEDULE-\d+", key, re.I):
                warnings.append(f"{key}: verify source number mapping at {row['sourceLocation']}")
            if " ".join(row["sourceTitle"].split()) not in " ".join(row["expectedTitle"].split()):
                warnings.append(f"{key}: check original wording at {row['sourceLocation']}")
            manifest[key] = row.get("translations")
    if path.suffix.lower() != ".txt":
        raise ValueError("contract filename must end in .txt")
    data = load_json(path)
    if not isinstance(data, dict) or not data:
        raise ValueError("expected a nonempty JSON object keyed by clause ID")

    if "$contract" in data:
        meta = data.pop("$contract")
        if (not isinstance(meta, dict) or set(meta) != {"name", "shortName"} or
                any(not isinstance(v, str) or not v.strip() for v in meta.values()) or not data):
            raise ValueError("expected only name and shortName in $contract, plus contract entries")
        if short_name and fold(meta["shortName"]) != fold(short_name):
            raise ValueError("metadata short name differs from source")
        short_name = meta["shortName"].strip()
    short = (short_name or "").strip()
    aliases = {}
    coverage = {}
    for clause_id, clause in data.items():
        if (
            not clause_id
            or clause_id in RESERVED_IDS
            or any(char in FORBIDDEN_ID_CHARS or char.isspace() or ord(char) < 32 for char in clause_id)
        ):
            raise ValueError(f"unsafe clause ID {clause_id!r}; confirm a technical key mapping")
        clause_id.encode("utf-8")
        if not isinstance(clause, dict):
            raise ValueError(f"{clause_id!r}: expected an object")
        missing = REQUIRED - clause.keys()
        unknown = clause.keys() - REQUIRED - TRANSLATIONS
        if missing or unknown:
            raise ValueError(f"{clause_id!r}: missing {sorted(missing)}, unsupported {sorted(unknown)}")
        for field, value in clause.items():
            if not isinstance(value, str) or (field in REQUIRED and not value.strip()):
                raise ValueError(f"{clause_id!r}: {field} must be a string and required fields cannot be blank")
            value.encode("utf-8")
        if rows and clause_id in rows and clause["title"] != rows[clause_id]["expectedTitle"]:
            raise ValueError(f"{clause_id}: title differs from source inventory")
        warnings.extend(f"{clause_id}: {msg}" for msg in heading_warnings(clause_id, clause["title"], short))
        alias = unicodedata.normalize("NFKC", clause_id).upper()
        alias = re.sub(r"^第|[条條]$", "", alias)
        candidates = {alias}
        if short:
            candidates.add(re.sub("^" + re.escape(short.upper()) + r"(?=\d)", "", alias))
        for candidate in sorted(candidates):
            other = aliases.setdefault(candidate, clause_id)
            if other != clause_id:
                warnings.append(f"{clause_id} and {other}: possible ambiguous reference {candidate}")
        coverage[clause_id] = {field for field in TRANSLATIONS if clause.get(field, "").strip()}

    if manifest_path:
        missing_ids = manifest.keys() - coverage.keys()
        extra_ids = coverage.keys() - manifest.keys()
        if missing_ids or extra_ids:
            raise ValueError(f"clause IDs differ from source: missing {sorted(missing_ids)}, extra {sorted(extra_ids)}")
        for clause_id, fields in manifest.items():
            if not isinstance(fields, list) or any(not isinstance(field, str) or field not in TRANSLATIONS for field in fields):
                raise ValueError(f"{clause_id!r}: invalid source manifest field list")
            if len(set(fields)) != len(fields):
                raise ValueError(f"{clause_id!r}: manifest fields must be unique strings")
            if coverage[clause_id] != set(fields):
                raise ValueError(f"{clause_id!r}: expected {sorted(fields)}, found {sorted(coverage[clause_id])}")

    return {
        "entries": len(data),
        "warnings": warnings,
        "translation": sum("translation" in fields for fields in coverage.values()),
        "translation_tc": sum("translation_tc" in fields for fields in coverage.values()),
        "source_manifest_checked": manifest_path is not None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--short-name")
    args = parser.parse_args()
    try:
        summary = validate(args.contract, args.manifest, args.short_name)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Validation failed: {error}\n")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
