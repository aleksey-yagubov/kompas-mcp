"""Validation of the deliberately small JSON Schema subset used by our tools."""
import math
from .errors import ToolError

def validate(value, schema, path="arguments"):
    kind = schema.get("type")
    valid = {
        "object": lambda: isinstance(value, dict),
        "array": lambda: isinstance(value, list),
        "string": lambda: isinstance(value, str),
        "number": lambda: type(value) in (int, float) and math.isfinite(value),
        "integer": lambda: type(value) is int,
        "boolean": lambda: type(value) is bool,
    }
    if kind in valid and not valid[kind]():
        raise ToolError(f"{path}: expected {kind}", "invalid_arguments")
    if "enum" in schema and value not in schema["enum"]:
        raise ToolError(f"{path}: expected one of {schema['enum']}", "invalid_arguments")
    if kind == "object":
        props = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                raise ToolError(f"{path}.{key}: required", "invalid_arguments")
        for key, item in value.items():
            if key not in props and schema.get("additionalProperties") is False:
                raise ToolError(f"{path}.{key}: unknown argument", "invalid_arguments")
            if key in props:
                validate(item, props[key], f"{path}.{key}")
    if kind == "array":
        for i, item in enumerate(value):
            validate(item, schema.get("items", {}), f"{path}[{i}]")
        for key, compare in (("minItems", lambda a,b:a<b), ("maxItems", lambda a,b:a>b)):
            if key in schema and compare(len(value), schema[key]):
                raise ToolError(f"{path}: violates {key}", "invalid_arguments")
    if kind in ("integer", "number"):
        for key, compare in (("minimum", lambda a,b:a<b), ("maximum", lambda a,b:a>b),
                             ("exclusiveMinimum", lambda a,b:a<=b)):
            if key in schema and compare(value, schema[key]):
                raise ToolError(f"{path}: violates {key}={schema[key]}", "invalid_arguments")
    if kind == "string" and len(value) > schema.get("maxLength", 1000000):
        raise ToolError(f"{path}: string too long", "invalid_arguments")
