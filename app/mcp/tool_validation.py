from jsonschema import Draft202012Validator, SchemaError, ValidationError


def validate_tool_arguments(
  input_schema: dict,
  arguments: dict,    
) -> None:
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be an object.")
    try:
        Draft202012Validator.check_schema(input_schema)
        validator = Draft202012Validator(input_schema)
        validator.validate(arguments)
    
    except SchemaError as exc:
        raise ValueError(
            "The stored MCP tool schema is invalid."
        ) from exc
    except ValidationError as exc:
        raise ValueError(
            f"Invalid tool arguments: {exc.message}"
        ) from exc
