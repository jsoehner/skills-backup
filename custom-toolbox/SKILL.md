---
name: custom-toolbox
description: This skill provides a collection of custom PowerShell-based tools designed to augment or replace standard file manipulation operations. These tools are stored in the local `tools` directory and are executed via the `pwsh` tool.
metadata:
  model: opus
---
# Custom Toolbox Skill

This skill provides a collection of custom PowerShell-based tools designed to augment or replace standard file manipulation operations. These tools are stored in the local `tools` directory and are executed via the `pwsh` tool.

## Tool Registry

| Tool Name | Description | Command |
| :--- | :--- | :--- |
| `Replace-Content` | Robust string/regex replacement. Handles multi-line content and preserves UTF8 encoding. | `pwsh -File C:\Users\jsoehner\tools\Replace-Content.ps1 -Path <Path> -OldText <OldText> -NewText <NewText> [-Regex]` |
| `Failure-Memory-Protocol` | Automatic logging of persistent tool failures into ChromaDB. | Triggered automatically when any tool fails 3+ consecutive times. |

## Usage Instructions

To use a tool from this toolbox:
1. Identify the required tool from the registry above.
2. Execute the corresponding `pwsh` command.
3. If a tool is missing or needs an update, modify the `.ps1` script in `C:\Users\jsoehner\tools\` and update this registry.

## Failure Memory Protocol
Whenever a tool fails 3 or more times consecutively, the agent MUST:
1. **Summarize the Failure**: Compile the command, the attempted inputs, the error messages, and the count of failures.
2. **Capture to Memory**: Use the `memory-capture` skill to save this summary into the `inbox` directory.
    - **Header**: `# Chroma Context: <Tool Name> Failure Log`
    - **Type**: `Troubleshooting / Bug Report`
    - **Summary**: `<Summary of why it's failing and what has been tried>`
3. **Report to User**: Inform the user that the failure has been logged to the memory system for later analysis.

## Implementation Details
- **Location:** `C:\Users\jsoehner\tools\`
- **Execution Environment:** PowerShell 7+
- **Encoding:** UTF8