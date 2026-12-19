"""Print the Company Workspace permission matrix as Markdown, for docs/ROLES.md.

    python -m app.scripts.print_role_matrix

"yes" is a default grant the RBAC ceiling allows, which is exactly what
`rbac.has_capability` enforces and `/auth/me` advertises. Every other cell is
"no": deny by default.
"""
from app.services import capabilities as caps
from app.services.role_hierarchy import ROLE_LABELS


def render() -> str:
    lines = [
        "| Permission | " + " | ".join(ROLE_LABELS.values()) + " |",
        "|---|" + "---|" * len(ROLE_LABELS),
    ]
    for capability in caps.ALL_CAPABILITIES:
        cells = [
            "yes"
            if caps.DEFAULT_PERMISSION_MATRIX[role].get(capability, False)
            and caps.permits(caps.invariant_for(role, capability))
            else "no"
            for role in ROLE_LABELS
        ]
        # A platform-only capability belongs to no company role.
        if set(cells) != {"no"}:
            lines.append(f"| `{capability}` | " + " | ".join(cells) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(render())
