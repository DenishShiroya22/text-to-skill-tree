"""Present nested schemas inline without changing their validation contracts."""

from copy import deepcopy
from functools import lru_cache

from pydantic import BaseModel


def inline_schema(schema: dict) -> dict:
    definitions = schema.get("$defs", {})

    def expand(node):
        if isinstance(node, list):
            return [expand(item) for item in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            name = node["$ref"].removeprefix("#/$defs/")
            return expand({**definitions[name], **{k: v for k, v in node.items() if k != "$ref"}})
        result = {}
        for key, value in node.items():
            if key in {"$defs", "title"}:
                continue
            if key == "properties":
                # Property names are data keys, even when a field is named title.
                result[key] = {name: expand(field) for name, field in value.items()}
            else:
                result[key] = expand(value)
        return result

    result = expand(deepcopy(schema))
    if "title" in schema:
        result["title"] = schema["title"]
    return result


@lru_cache(maxsize=100)
def provider_model(model: type[BaseModel]) -> type[BaseModel]:
    if "$defs" not in model.model_json_schema():
        return model

    class InlineSchema(model):
        model_config = {**model.model_config, "title": model.__name__}

        @classmethod
        def model_json_schema(cls, *args, **kwargs):
            return inline_schema(super().model_json_schema(*args, **kwargs))

    InlineSchema.__name__ = model.__name__
    InlineSchema.__qualname__ = model.__qualname__
    return InlineSchema
