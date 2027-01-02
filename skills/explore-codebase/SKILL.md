---
name: explore-codebase
description: Navigate and understand codebase structure using the knowledge graph
---

## Explore Codebase

Use the code-review-graph MCP tools to explore and understand the codebase.

### Steps

1. Run `list_graph_stats_tool` to see overall codebase metrics.
2. Run `get_architecture_overview_tool` for high-level community structure.
3. Use `list_communities_tool` to find major modules, then `get_community_tool` for details.
4. Use `semantic_search_nodes_tool` to find specific functions or classes.
5. Use `query_graph_tool` with patterns like `callers_of`, `callees_of`, `imports_of` to trace relationships.
6. Use `list_flows_tool` and `get_flow_tool` to understand execution paths.

### Tips

- Start broad (stats, architecture) then narrow down to specific areas.
- Use `children_of` on a file to see all its functions and classes.
- Use `find_large_functions_tool` to identify complex code.

## Source-first fallback

If the code-review-graph MCP tools are unavailable, continue with `search_files` and `read_file` instead of blocking. Start from the application entrypoint and dependency manifests, then trace each relevant symbol to its definition and callers.

For permission or authentication questions, inspect the router dependencies, auth/tenant dependencies, user/group/membership models, admin or API-key dependencies, and public routes. Treat `created_by`/`operator_*` fields as audit metadata unless the code also enforces access with them.

For framework or worker-lifecycle questions, verify the project's actual dependency versions and imported API generation before consulting current stable documentation. A redesigned stable major release may not describe the version the code uses; prefer matching versioned official docs and state the mismatch explicitly.

## Token Efficiency Rules
- Start with `get_minimal_context_tool(task="<your task>")` before other graph tools.
- Use `detail_level="minimal"` on all calls. Only escalate to "standard" when minimal is insufficient.
- Target: complete any review/debug/refactor task in ≤5 tool calls and ≤800 total output tokens.
- Read the implementation and its tests before changing code. The graph narrows scope; it does not replace the source.
