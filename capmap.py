#!/usr/bin/env python3
"""
CapMap v0.1

A tiny, read-only capability mapper for clean Windows baseline images.

This script:

- Reads PATH (and optional extra directories).
- Looks for a small, curated list of Windows built-in executables by filename.
- Verifies that each detected executable is a readable, executable file.
- Maps each detected tool to a set of high-level capability verbs.
- Emits a JSON summary containing:
  - search_dirs: directories that were inspected
  - detected_tools: tools found, with capabilities and paths
  - capability_summary: capability verb -> list of tools
  - chain_hints: simple capability-chain hints, if applicable

Design constraints for v0.1:

- Does NOT execute any tools.
- Does NOT inspect registry, logs, WMI/ETW, ACLs, AD, or processes.
- Does NOT perform recursive scanning or system-wide enumeration.
- Uses only PATH and explicitly provided directories.
- Intended for use on gold/master or other clean baseline images.
"""

import argparse
import json
import os
import sys
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Set


@dataclass
class ToolDefinition:
    """
    Definition of a known Windows built-in tool and its capabilities.

    Attributes:
        exe_name: The executable filename (e.g., 'powershell.exe').
        description: Short human-readable description of the tool.
        capabilities: List of high-level capability verbs associated
            with this tool (e.g., 'filesystem_read', 'archive_files').
    """
    exe_name: str
    description: str
    capabilities: List[str]


@dataclass
class DetectedTool:
    """
    Representation of a tool detected in the current PATH / extra dirs.

    Attributes:
        exe_name: Executable filename.
        description: Short description of the tool.
        capabilities: List of capability verbs.
        full_path: Absolute path to the executable.
        readable: True if the current user can read the file.
        executable: True if the current user can execute the file.
    """
    exe_name: str
    description: str
    capabilities: List[str]
    full_path: str
    readable: bool
    executable: bool


def get_tool_catalog() -> Dict[str, ToolDefinition]:
    """
    Build and return a static catalog of Windows built-in tools and
    their associated capability verbs.

    Keys in the returned dictionary are lowercased executable names
    for case-insensitive lookup.

    Returns:
        Dictionary mapping lowercased exe_name to ToolDefinition.
    """
    catalog: Dict[str, ToolDefinition] = {}

    def add_tool(exe_name: str,
                 description: str,
                 capabilities: List[str]) -> None:
        """
        Add a tool to the catalog.

        Args:
            exe_name: Executable filename.
            description: Short description.
            capabilities: List of capability verbs.
        """
        key = exe_name.lower()
        catalog[key] = ToolDefinition(
            exe_name=exe_name,
            description=description,
            capabilities=list(capabilities),
        )

    # Script engines and shells
    add_tool(
        "powershell.exe",
        "PowerShell scripting engine",
        ["filesystem_read", "script_execution", "registry_read"],
    )
    add_tool(
        "pwsh.exe",
        "PowerShell (Core) scripting engine",
        ["filesystem_read", "script_execution", "registry_read"],
    )
    add_tool(
        "cmd.exe",
        "Windows command shell",
        ["filesystem_read", "script_execution"],
    )

    # Archivers
    add_tool(
        "tar.exe",
        "Built-in archiver",
        ["archive_files"],
    )
    add_tool(
        "compact.exe",
        "NTFS compression utility",
        ["archive_files"],
    )

    # Transfer / encoding / hashing utilities
    add_tool(
        "certutil.exe",
        "Certificate utility (encoding, hashing, remote retrieval)",
        ["encode_files", "hash_files", "outbound_transfer"],
    )
    add_tool(
        "bitsadmin.exe",
        "Background Intelligent Transfer Service (BITS) manager",
        ["outbound_transfer"],
    )
    add_tool(
        "curl.exe",
        "HTTP client for data transfer",
        ["outbound_transfer"],
    )

    # System information / diagnostics / logging
    add_tool(
        "wmic.exe",
        "WMI command-line interface",
        ["system_info_collect", "process_query"],
    )
    add_tool(
        "systeminfo.exe",
        "Displays operating system configuration information",
        ["system_info_collect"],
    )
    add_tool(
        "wevtutil.exe",
        "Windows event log utility",
        ["collect_event_logs"],
    )

    return catalog


def get_search_dirs(extra_dirs: Optional[List[str]] = None) -> List[str]:
    """
    Build the list of directories to search for tools.

    Includes:
        - Directories from PATH.
        - Optional extra directories passed via --extra-dir.

    Duplicate directories are removed while preserving order.

    Args:
        extra_dirs: Optional list of extra directories to include.

    Returns:
        List of absolute directory paths to search.
    """
    path_env = os.environ.get("PATH", "")
    path_dirs = [p for p in path_env.split(os.pathsep) if p]

    candidates: List[str] = list(path_dirs)
    if extra_dirs:
        candidates.extend(extra_dirs)

    seen: Set[str] = set()
    unique_dirs: List[str] = []
    for directory in candidates:
        abs_dir = os.path.abspath(directory)
        if abs_dir not in seen:
            seen.add(abs_dir)
            unique_dirs.append(abs_dir)

    return unique_dirs


def detect_tools(search_dirs: List[str],
                 catalog: Dict[str, ToolDefinition]) -> List[DetectedTool]:
    """
    Detect tools from the catalog that are present in the search dirs.

    The detection is done by checking if the executable filename appears
    in the directory listing. If found, its full path, readability, and
    executability are recorded.

    Args:
        search_dirs: Directories to inspect for known tools.
        catalog: Tool catalog keyed by lowercased exe_name.

    Returns:
        List of DetectedTool instances.
    """
    detected: List[DetectedTool] = []
    found_paths: Dict[str, str] = {}

    for directory in search_dirs:
        try:
            entries = os.listdir(directory)
        except (FileNotFoundError, PermissionError):
            # If we cannot list the directory, just skip it.
            continue

        lower_entries = {entry.lower() for entry in entries}
        for exe_key, tool_def in catalog.items():
            if exe_key in lower_entries and exe_key not in found_paths:
                full_path = os.path.join(directory, tool_def.exe_name)
                found_paths[exe_key] = full_path

    for exe_key, full_path in found_paths.items():
        tool_def = catalog[exe_key]

        is_file = os.path.isfile(full_path)
        if not is_file:
            # Skip entries that are not regular files.
            continue

        readable = os.access(full_path, os.R_OK)
        executable = os.access(full_path, os.X_OK)

        detected.append(
            DetectedTool(
                exe_name=tool_def.exe_name,
                description=tool_def.description,
                capabilities=list(tool_def.capabilities),
                full_path=os.path.abspath(full_path),
                readable=readable,
                executable=executable,
            )
        )

    return detected


def build_capability_summary(
    detected_tools: List[DetectedTool],
) -> Dict[str, List[str]]:
    """
    Build a summary mapping capability verb -> list of tools.

    Args:
        detected_tools: List of DetectedTool instances.

    Returns:
        Dictionary mapping capability verb to list of exe_name strings.
    """
    summary: Dict[str, List[str]] = {}
    for tool in detected_tools:
        for cap in tool.capabilities:
            summary.setdefault(cap, []).append(tool.exe_name)
    return summary


def build_chain_hints(
    capability_summary: Dict[str, List[str]],
) -> List[Dict[str, object]]:
    """
    Build simple capability-chain hints based on capabilities present.

    v0.1 implements a single pattern:

        filesystem_read -> archive_files -> outbound_transfer

    If all three verbs are present in the capability summary, a basic
    chain hint is returned.

    Args:
        capability_summary: Mapping capability -> list of tools.

    Returns:
        List of chain hint dictionaries suitable for JSON output.
    """
    hints: List[Dict[str, object]] = []

    pattern = [
        "filesystem_read",
        "archive_files",
        "outbound_transfer",
    ]
    if all(cap in capability_summary for cap in pattern):
        possible_tools: List[str] = []
        for cap in pattern:
            possible_tools.extend(capability_summary.get(cap, []))

        # Deduplicate while preserving order.
        seen: Set[str] = set()
        unique_tools: List[str] = []
        for name in possible_tools:
            if name not in seen:
                seen.add(name)
                unique_tools.append(name)

        hints.append(
            {
                "pattern": pattern,
                "possible_with": unique_tools,
                "note": (
                    "This baseline supports staging (filesystem_read → "
                    "archive_files) and outbound data transfer "
                    "(outbound_transfer). Consider this when designing "
                    "monitoring or hardening strategies."
                ),
            }
        )

    return hints


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    """
    Parse command-line arguments.

    Args:
        argv: Optional list of arguments for testing. If None, sys.argv[1:]
            will be used.

    Returns:
        Parsed argparse.Namespace object.
    """
    parser = argparse.ArgumentParser(
        description=(
            "CapMap v0.1 - Read-only capability mapper for Windows "
            "baseline images. Inspects PATH (and optional extra "
            "directories) for known built-in tools and reports the "
            "capabilities they imply."
        )
    )
    parser.add_argument(
        "--extra-dir",
        dest="extra_dirs",
        action="append",
        help=(
            "Additional directory to search for tools. "
            "Can be specified multiple times."
        ),
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print JSON output.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    """
    Main entry point for CapMap v0.1.

    Args:
        argv: Optional list of command-line arguments for testing.

    Returns:
        Exit code (0 on success, non-zero on error).
    """
    args = parse_args(argv)
    catalog = get_tool_catalog()
    search_dirs = get_search_dirs(args.extra_dirs)

    detected_tools = detect_tools(search_dirs, catalog)
    capability_summary = build_capability_summary(detected_tools)
    chain_hints = build_chain_hints(capability_summary)

    output: Dict[str, object] = {
        "search_dirs": search_dirs,
        "detected_tools": [asdict(tool) for tool in detected_tools],
        "capability_summary": capability_summary,
        "chain_hints": chain_hints,
        "warnings": [],
    }

    # Add simple warnings if a tool exists but is not fully accessible.
    for tool in detected_tools:
        if not tool.readable or not tool.executable:
            output["warnings"].append(
                {
                    "exe_name": tool.exe_name,
                    "full_path": tool.full_path,
                    "note": (
                        "Tool detected but current user may not have full "
                        "read/execute access. Effective capability at "
                        "runtime may differ."
                    ),
                }
            )

    if args.pretty:
        print(json.dumps(output, indent=2, sort_keys=True))
    else:
        print(json.dumps(output))

    return 0


if __name__ == "__main__":
    sys.exit(main())
