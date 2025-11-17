CapMap v0.1

A tiny, read-only Python script that maps capabilities exposed by Windows built-in tools on clean baseline images.

⸻

What CapMap Does

CapMap gives you a quick snapshot of which Windows built-in executables are visible in PATH on a clean system and what high-level capabilities those tools imply.

It’s useful when you are:
	•	building or reviewing a gold/master image
	•	validating a fresh enterprise build
	•	evaluating OEM baseline systems after imaging
	•	doing quarterly baseline rebuilds
	•	hardening a Windows fleet before deployment

CapMap is intentionally small, static, and predictable.
It does not scan the OS, execute commands, or require elevation.

⸻

Why CapMap Exists

Windows ships with many built-in utilities—scripting engines, archive tools, transfer utilities, encoding/hashing tools, diagnostics tools, and more.

These tools collectively form a capability surface users inherit before they install anything.

CapMap helps you understand:
	•	what capabilities are present just because of PATH
	•	which verbs your baseline exposes
	•	where simple behavior chains might exist
	•	how Windows or OEM updates shift capabilities over time

CapMap is a strategic baselining tool, not a real-time operations or monitoring tool.

Clean, low-entropy systems (gold/master images, fresh laptops, OEM baselines) provide the most accurate signal.

⸻

Running CapMap on Windows

You can run capmap.py on any modern Windows 10/11 system with no installation required.

You have three simple options:

⸻

Option 1 — Python via Microsoft Store (Quickest)

Windows includes a Python launcher.
Open a terminal and run:

python

Windows will prompt you to install Python from the Store.

After that:

python capmap.py --pretty

No admin rights. No system changes.

⸻

Option 2 — Python Embeddable ZIP (Recommended for Baseline Labs)

Python.org provides a portable, no-install ZIP version of Python.
	1.	Download the “Windows embeddable package” ZIP (64-bit).
	2.	Extract it anywhere.
	3.	Place capmap.py in the same folder.
	4.	Run:

python.exe capmap.py --pretty

No PATH edits.
No registry writes.
No footprint on the system.

Perfect for gold/master image labs, quarterly rebuild systems, and OEM evaluation units.

⸻

Option 3 — Full Python Install (Dev Only)

If preferred:

python capmap.py

Not required for normal CapMap usage.

⸻

Dependencies

CapMap v0.1 uses only the Python standard library:
	•	os
	•	json
	•	argparse
	•	dataclasses

No pip installs.
No external modules.

⸻

How CapMap Works (v0.1)

CapMap performs a simple static analysis:
	1.	Reads PATH
	2.	Looks for a curated list of Windows built-ins
e.g., powershell.exe, certutil.exe, bitsadmin.exe, wmic.exe, tar.exe, 7z.exe
	3.	Checks minimal accessibility (file exists + readable + executable)
	4.	Maps each tool → capability verbs
Examples:
	•	filesystem_read
	•	script_execution
	•	archive_files
	•	encode_files
	•	outbound_transfer
	•	system_info_collect
	5.	Outputs JSON describing:
	•	detected tools
	•	capability summary
	•	simple static chain hints
	6.	Adds a small number of chain hints
Example:

filesystem_read → archive_files → outbound_transfer



CapMap does not execute anything.
It does not access registry, logs, WMI, ACLs, AD, or system configuration.

⸻

Usage

python capmap.py [--extra-dir <path>] [--pretty]

Examples:

python capmap.py --pretty
python capmap.py --extra-dir C:\OEM\Utils --pretty


⸻

Example Output

{
  "detected_tools": [
    {
      "exe_name": "powershell.exe",
      "capabilities": ["filesystem_read", "script_execution", "registry_read"],
      "full_path": "C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe",
      "readable": true,
      "executable": true
    }
  ],
  "capability_summary": {
    "filesystem_read": ["powershell.exe"]
  },
  "chain_hints": [
    {
      "pattern": [
        "filesystem_read",
        "archive_files",
        "outbound_transfer"
      ],
      "note": "This baseline supports staging (read → archive) and outbound data transfer."
    }
  ]
}


⸻

Intended Environment

CapMap v0.1 is designed for:
	•	gold/master images
	•	freshly imaged enterprise laptops
	•	OEM baseline build units
	•	quarterly rebuild systems
	•	clean lab VMs

Using CapMap on lived-in or random endpoints produces low-value, noisy results.

⸻

Current Limitations (By Design)

CapMap v0.1:
	•	only evaluates Windows built-in tools
	•	does not run commands
	•	does not scan the system
	•	does not inspect registry/logs/ACLs
	•	does not identify privileges or roles
	•	does not act like Seatbelt, BloodHound, or any recon tool
	•	is not a detection engine
	•	is not meant for production deployment

These constraints keep CapMap simple, safe, and predictable.

⸻

Future Directions (Optional)

Future versions may explore:
	•	expanded Windows tool catalog
	•	OEM utility mapping (static)
	•	baseline comparisons
	•	additional capability verbs
	•	more static chain patterns

None of these affect the simplicity of v0.1.

⸻

Summary

CapMap v0.1 provides a clear, static view of what a Windows baseline exposes through its built-in tools.

It’s simple, predictable, and designed for baseline engineering workflows — not for endpoint operations.
