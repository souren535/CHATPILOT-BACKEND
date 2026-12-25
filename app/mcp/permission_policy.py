from dataclasses import dataclass

@dataclass(frozen=True)
class ExecutionPolicy:
    allowed:bool
    requires_approval: bool
    reason: str

def evaluate_tool_execution(
    *,
    enabled: bool,
    is_available: bool,
    risk_level: str,
    requires_approval: bool,
) -> ExecutionPolicy:
    if not is_available:
        return ExecutionPolicy(
            allowed=False,
            requires_approval=True,
            reason="Tool is unavailable ."
        )
    
    if not enabled:
        return ExecutionPolicy(
            allowed=False,
            requires_approval=True,
            reason="Tool is disabled by the user ."
        )
    
    if risk_level not in {"read", "write", "destructive"}:
        return ExecutionPolicy(
            allowed=False,
            requires_approval=True,
            reason="Tool risk is unknown or unreviewed ."
        )
    
    
    if risk_level in {"write", "destructive"}:
        return ExecutionPolicy(
            allowed=True,
            requires_approval=True,
            reason="Modifying operations always require human approval.",
        )
    
    return ExecutionPolicy(
        allowed=True,
        requires_approval=requires_approval,
        reason=(
            "Read-only tool is eligible for execution ."
            if not requires_approval
            else "User approval is required"
        ),
    )
    