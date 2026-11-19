"""The API against review/contract/openapi.yaml, which the web app is built from (design, Section 12).
It compares what both sides must agree on: paths, methods, the success status, and the field names of bodies."""

from pathlib import Path

import yaml

CONTRACT = yaml.safe_load((Path(__file__).resolve().parents[2] / "contract" / "openapi.yaml").read_text(encoding="utf-8"))
METHODS = {"get", "post", "put", "patch", "delete"}


def operations(document):
    return {
        (method.upper(), path): operation
        for path, item in document["paths"].items()
        for method, operation in item.items()
        if method in METHODS
    }


def resolve(document, schema):
    while "$ref" in schema:
        schema = document["components"]["schemas"][schema["$ref"].rsplit("/", 1)[-1]]
    return schema


def shape(document, schema):
    """A schema reduced to the field names of its objects, recursively, and to which values are lists."""
    schema = resolve(document, schema)
    if "allOf" in schema:
        merged = {}
        for part in schema["allOf"]:
            merged.update(shape(document, part))
        return merged
    options = [o for o in schema.get("anyOf", []) + schema.get("oneOf", []) if resolve(document, o).get("type") != "null"]
    if len(options) == 1:
        return shape(document, options[0])
    if schema.get("type") == "array":
        return [shape(document, schema.get("items", {}))]
    if "properties" in schema:
        return {name: shape(document, field) for name, field in schema["properties"].items()}
    if "additionalProperties" in schema:
        return "map"
    return "value"


def body(document, content):
    for media_type in ("application/json", "multipart/form-data"):
        schema = content.get(media_type, {}).get("schema")
        if schema:  # an empty schema says nothing to compare, as for a file
            return shape(document, schema)
    return None


def success(document, operation):
    code = min(code for code in operation["responses"] if code.startswith("2"))
    return code, body(document, operation["responses"][code].get("content", {}))


def request(document, operation):
    return body(document, operation.get("requestBody", {}).get("content", {}))


def test_every_route_is_in_the_contract(app):
    assert set(operations(app.openapi())) - set(operations(CONTRACT)) == set()


def test_every_route_matches_the_contract(app):
    ours, theirs = app.openapi(), operations(CONTRACT)
    mismatches = {}
    for key, operation in operations(ours).items():
        if key not in theirs:
            continue  # reported by the test above
        if success(ours, operation) != success(CONTRACT, theirs[key]):
            mismatches[key + ("response",)] = (success(ours, operation), success(CONTRACT, theirs[key]))
        if request(ours, operation) != request(CONTRACT, theirs[key]):
            mismatches[key + ("request",)] = (request(ours, operation), request(CONTRACT, theirs[key]))
    assert mismatches == {}
