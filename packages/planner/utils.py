def validate_cycle(cycle, total_cycles):
    """Validate cycle number"""
    if not isinstance(cycle, int) or not isinstance(total_cycles, int):
        raise ValueError("Cycle and total cycles must be integers")
    if cycle < 1 or cycle > total_cycles:
        raise ValueError("Cycle must be between 1 and total cycles")


def validate_goal(goal):
    """Validate goal"""
    if not isinstance(goal, str):
        raise ValueError("Goal must be a string")
    if not goal.startswith("/"):
        raise ValueError("Goal must start with /")
