from dataclasses import dataclass

@dataclass(frozen=True)
class ToolRisk:
    level: str
    requires_approval: bool

READ_KEYWORDS = {
    "read", "get", "list", "search", "find",
    "fetch", "retrieve", "view", "query",
}

WRITE_KEYWORDS = {
    "create", "write", "update", "edit", "modify",
    "insert", "upload", "send", "post", "publish",
}

DESTRUCTIVE_KEYWORDS = {
    "delete", "remove", "drop", "destroy",
    "purge", "truncate", "revoke",
}

def classify_tool_risk(
    tool_name: str,
    description: str | None = None,
) -> ToolRisk:
    text = f"{tool_name} {description or ''}".lower()
    words = set(text.replace("-", "_").replace(".", "_").split("_"))
    
    if words & DESTRUCTIVE_KEYWORDS:
        return ToolRisk(
            level="destructive",
            requires_approval=True,
        )
    
    if words & WRITE_KEYWORDS:
        return ToolRisk(
            level="write",
            requires_approval=True,
        )
    
    if words & READ_KEYWORDS:
        return ToolRisk(
            level="read",
            requires_approval=True,
        )
    
    return ToolRisk(
        level="unknown",
        requires_approval=True
    )
    