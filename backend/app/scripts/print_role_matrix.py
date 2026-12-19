"""Print the Company Workspace permission matrix as Markdown, for docs/ROLES.md.

    python -m app.scripts.print_role_matrix

"yes" is a default grant. "yes*" is a default grant the RBAC ceiling withholds:
it is never advertised to the person's screens, and a route that runs
`rbac.authorize` refuses it, while a route gated by `require_capability` alone
still accepts it. Every other cell is "no": deny by default.
"""
from app.services import capabilities as caps
from app.services.role_hierarchy import ROLE_LABELS


def render() -> str:
    lines = [
        "| Permission | " + " | ".join(ROLE_LABELS.values()) + " |",
        "|---|" + "---|" * len(ROLE_LABELS),
    ]
    for capability in caps.ALL_CAPABILITIES:
        cells = []
        for role in ROLE_LABELS:
            if not caps.DEFAULT_PERMISSION_MATRIX[role].get(capability, False):
                cells.append("no")
            elif caps.permits(caps.invariant_for(role, capability)):
                cells.append("yes")
            else:
                cells.append("yes*")
        # A platform-only capability belongs to no company role.
        if set(cells) != {"no"}:
            lines.append(f"| `{capability}` | " + " | ".join(cells) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(render())
