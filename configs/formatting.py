"""Adding a generic formatting file to control history based overflow issues. Will expand as time
and needs allow"""

def format_history(history, limit=20, max_chars=6000):
    rows = [r for r in (history or []) if r.get("agent_type") != "evaluator"]
    lines = []
    for row in rows[-limit:]:
        if row.get("user_prompt"):
            lines.append(f"User: {row['user_prompt']}")
        if row.get("agent_response"):
            lines.append(f"Assistant: {row['agent_response']}")
    text = "\n".join(lines)
    if len(text) > max_chars:
        text = "…(earlier conversation trimmed)…\n" + text[-max_chars:]
    return text or "(no prior conversation)"

def last_agent_used(history):
    """Most recent specialist that handled a turn, or None."""
    skip = {"router", "user", "evaluator"}
    for row in reversed(history or []):
        agent = row.get("agent_type")
        if agent and agent not in skip:
            return agent
    return None