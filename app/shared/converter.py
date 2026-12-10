import re


def convert_string_to_int(value: str, default: int = 0) -> int:
    """Parse an integer string, returning default on parse failure."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def camel_to_snake(name: str) -> str:
    """Convert CamelCase or mixed identifiers into snake_case."""
    step1 = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", name)
    return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", step1).lower()


def to_crud_slug(name: str) -> str:
    """Convert a table or model name into a kebab-case CRUD slug."""
    return camel_to_snake(name).replace("_", "-")
