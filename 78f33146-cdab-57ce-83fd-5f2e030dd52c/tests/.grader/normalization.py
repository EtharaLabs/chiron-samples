"""State A's A22 positional normalisation, retaining every graph model and array."""
from __future__ import annotations

import datetime as dt
import re
from typing import Final, TypeAlias

JSON: TypeAlias = None | bool | int | float | str | list["JSON"] | dict[str, "JSON"]
EPOCH: Final = dt.datetime(2026, 10, 31, tzinfo=dt.timezone.utc)
REPR_DATE: Final = re.compile(
    r"datetime\.datetime\((\d{4}), (\d{1,2}), (\d{1,2}), (\d{1,2}), (\d{1,2})"
    r"(?:, (\d{1,2}))?(?:, (\d{1,6}))?(, tzinfo=datetime\.timezone\.utc)?\)"
)


def timestamp(match: re.Match[str]) -> str:
    parts = [int(value or 0) for value in match.groups()[:7]]
    moment = dt.datetime(*parts, tzinfo=dt.timezone.utc)
    if moment < EPOCH:
        return match.group(0)
    suffix = match.group(8) or ""
    return "<ts|datetime.datetime(d,d,d,d,d,d" + suffix + ")>"


def plot_graph(payload: dict[str, JSON]) -> dict[str, JSON]:
    """Only a Bokeh 2 reference table is reordered; ordered children stay ordered."""
    doc = payload.get("doc")
    if not isinstance(doc, dict):
        return payload
    roots = doc.get("roots")
    if not isinstance(roots, dict):
        return payload
    references = roots.get("references")
    root_ids = roots.get("root_ids")
    if not isinstance(references, list) or not isinstance(root_ids, list):
        return payload
    models: dict[str, dict[str, JSON]] = {}
    for model in references:
        if not isinstance(model, dict) or not isinstance(model.get("id"), str):
            raise RuntimeError("BOKEH_REFERENCE_SHAPE")
        identifier = str(model["id"])
        if identifier in models:
            raise RuntimeError("BOKEH_DUPLICATE_REFERENCE")
        models[identifier] = model
    assigned: dict[str, str] = {}

    def visit(value: JSON) -> None:
        if isinstance(value, dict):
            identifier = value.get("id")
            if isinstance(identifier, str) and identifier in models and identifier not in assigned:
                assigned[identifier] = f"<bk{len(assigned) + 1}>"
                visit(models[identifier].get("attributes"))
            for key in sorted(value):
                if key != "id":
                    visit(value[key])
        elif isinstance(value, list):
            for item in value:
                visit(item)

    for identifier in root_ids:
        if not isinstance(identifier, str) or identifier not in models:
            raise RuntimeError("BOKEH_ROOT_MISSING")
        visit({"id": identifier})
    if len(assigned) != len(models):
        raise RuntimeError("BOKEH_UNREACHABLE_REFERENCE")

    def rewrite(value: JSON) -> JSON:
        if isinstance(value, str):
            return assigned.get(value, value)
        if isinstance(value, list):
            return [rewrite(item) for item in value]
        if isinstance(value, dict):
            return {key: rewrite(item) for key, item in value.items()}
        return value

    result = rewrite(payload)
    if not isinstance(result, dict):
        raise RuntimeError("BOKEH_PAYLOAD_SHAPE")
    result_doc = result["doc"]
    if not isinstance(result_doc, dict) or not isinstance(result_doc["roots"], dict):
        raise RuntimeError("BOKEH_DOCUMENT_SHAPE")
    result_doc["roots"]["references"] = [rewrite(models[key]) for key in assigned]
    return result


def normalize(value: JSON) -> JSON:
    """Use the recorder's namespace per case; no numeric value is changed."""
    secrets: dict[str, str] = {}

    def walk(node: JSON) -> JSON:
        if isinstance(node, str):
            return REPR_DATE.sub(timestamp, node)
        if isinstance(node, list):
            return [walk(item) for item in node]
        if isinstance(node, dict):
            output: dict[str, JSON] = {}
            for key in sorted(node):
                item = node[key]
                if key in ("key", "token") and set(node) in ({"key", "name"}, {"status", "token"}) and isinstance(item, str) and re.fullmatch(r"[A-Za-z0-9_-]{20,}", item):
                    output[key] = secrets.setdefault(item, f"<secret{len(secrets) + 1}|len={len(item)}>")
                elif key == "bokeh_plot_data" and isinstance(item, dict):
                    output[key] = walk(plot_graph(item))
                else:
                    output[key] = walk(item)
            return output
        return node

    return walk(value)
