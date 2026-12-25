from fastapi import HTTPException
from jsonschema import Draft202012Validator, ValidationError


def validate_tool_arguments(
    *,
    arguments: dict,
    input_schema: dict,
) -> None:
    if not isinstance(arguments, dict):
        raise HTTPException(
            status_code=400,
            detail="Tool arguments must be a JSON object.",
        )

    try:
        Draft202012Validator.check_schema(input_schema)
        validator = Draft202012Validator(input_schema)
        validator.validate(arguments)
    except ValidationError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid tool arguments: {exc.message}",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail="Invalid tool input schema.",
        ) from exc


def requires_human_approval(
    risk_level: str,
    requires_approval: bool,
) -> bool:
    if risk_level not in {"read", "write", "destructive", "unknown"}:
        return True

    if risk_level != "read":
        return True

    return requires_approval
