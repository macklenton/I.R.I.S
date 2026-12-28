import os
import re
import json
import subprocess
import winreg
from pathlib import Path


# ============================================================
# CONFIGURATION
# ============================================================

START_MENU_LOCATIONS = [
    Path(os.environ.get("APPDATA", ""))
    / "Microsoft/Windows/Start Menu/Programs",

    Path(os.environ.get("PROGRAMDATA", ""))
    / "Microsoft/Windows/Start Menu/Programs",
]

UNINSTALL_REGISTRY_PATH = (
    r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
)

IGNORED_SHORTCUT_NAMES = {
    "uninstall",
    "readme",
    "documentation",
    "release notes",
    "help",
}

DOCUMENT_EXTENSIONS = {
    ".html",
    ".htm",
    ".pdf",
    ".txt",
    ".doc",
    ".docx",
    ".chm",
}

RESTRICTED_ARGUMENTS = (
    "/x",
    "/uninstall",
    "/remove",
    "--reset",
    "--reset-config",
    "--reset-plugins-cache",
)


# ============================================================
# TEXT AND PATH UTILITIES
# ============================================================

def _clean_text(value):
    if not isinstance(value, str):
        return ""

    return value.strip().strip("\x00")


def _normalise_name(value):
    return re.sub(r"\s+", " ", value).casefold().strip()


def _normalise_path(value):
    if not value:
        return ""

    try:
        expanded = os.path.expandvars(
            str(value).strip().strip('"')
        )

        return os.path.normcase(
            os.path.normpath(expanded)
        )

    except (OSError, ValueError):
        return str(value).casefold().strip()


# ============================================================
# SHORTCUT INSPECTION
# ============================================================

def _inspect_shortcut(shell, shortcut):
    """
    Read Windows shortcut metadata without executing its target.

    A shortcut is only an ordinary launch candidate when:
    - Its target exists.
    - Its target is an executable.
    - It has no arguments.
    - Its arguments do not indicate a restricted operation.
    """

    try:
        item = shell.CreateShortcut(str(shortcut))

        target = _clean_text(item.TargetPath)
        arguments = _clean_text(item.Arguments)
        working_directory = _clean_text(
            item.WorkingDirectory
        )

        expanded_target = os.path.expandvars(target)
        target_path = Path(expanded_target)

        extension = target_path.suffix.casefold()

        exists = bool(
            target
            and target_path.is_file()
        )

        argument_text = arguments.casefold()

        restricted = any(
            token in argument_text
            for token in RESTRICTED_ARGUMENTS
        )

        # Determine the shortcut type.

        if restricted:
            shortcut_type = "restricted"

        elif extension == ".url":
            shortcut_type = "website"

        elif extension in DOCUMENT_EXTENSIONS:
            shortcut_type = "documentation"

        elif extension == ".exe":
            shortcut_type = (
                "executable"
                if exists
                else "missing_executable"
            )

        else:
            shortcut_type = "non_executable"

        # Do not authorize shortcuts with arguments.
        # Operator will apply a separate execution policy.

        # Explicitly approved, harmless shortcut arguments.
        # Approval is scoped to the Chrome executable only.
        approved_arguments = {
            "chrome.exe": {
                "--source-shortcut-location=start-menu",
            },
        }

        allowed_arguments = approved_arguments.get(
            target_path.name.casefold(),
            set(),
        )

        arguments_allowed = (
            not arguments
            or arguments.casefold() in allowed_arguments
        )

        launchable = (
            shortcut_type == "executable"
            and exists
            and arguments_allowed
        )

        return {
            "target_path": str(target_path) if target else "",
            "arguments": arguments,
            "working_directory": working_directory,
            "target_exists": exists,
            "shortcut_type": shortcut_type,
            "launchable": launchable,
            "launch_path": (
                str(target_path)
                if launchable
                else ""
            ),
        }

    except Exception:
        return {
            "target_path": "",
            "arguments": "",
            "working_directory": "",
            "target_exists": False,
            "shortcut_type": "unverified",
            "launchable": False,
            "launch_path": "",
        }


def _find_shortcuts():
    """
    Discover Start Menu shortcuts and inspect their targets.

    This function never executes shortcuts.
    """

    shortcuts = []

    try:
        import win32com.client

        shell = win32com.client.Dispatch(
            "WScript.Shell"
        )

    except Exception:
        shell = None

    for root in START_MENU_LOCATIONS:

        if not root.is_dir():
            continue

        for current, directories, files in os.walk(
            root,
            followlinks=False,
        ):

            directories[:] = [
                directory
                for directory in directories
                if not directory.startswith(".")
            ]

            for filename in files:

                if Path(filename).suffix.casefold() != ".lnk":
                    continue

                shortcut = Path(current) / filename
                name = shortcut.stem

                if (
                    _normalise_name(name)
                    in IGNORED_SHORTCUT_NAMES
                ):
                    continue

                try:
                    if (
                        not shortcut.is_file()
                        or shortcut.is_symlink()
                    ):
                        continue

                    relative = shortcut.relative_to(root)

                    if shell is not None:
                        metadata = _inspect_shortcut(
                            shell,
                            shortcut,
                        )
                    else:
                        metadata = {
                            "target_path": "",
                            "arguments": "",
                            "working_directory": "",
                            "target_exists": False,
                            "shortcut_type": "unverified",
                            "launchable": False,
                            "launch_path": "",
                        }

                    shortcuts.append({
                        "name": name,
                        "shortcut_path": str(shortcut),
                        "category": (
                            ""
                            if str(relative.parent) == "."
                            else str(relative.parent)
                        ),
                        "source": "start_menu",
                        **metadata,
                    })

                except (OSError, ValueError):
                    continue

    return shortcuts


# ============================================================
# WINDOWS REGISTRY DISCOVERY
# ============================================================

def _read_registry_entries():
    """
    Read installed application metadata from Windows registry.

    Registry discovery is strictly read-only.
    """

    applications = []

    registry_views = []

    for attribute in (
        "KEY_WOW64_64KEY",
        "KEY_WOW64_32KEY",
    ):

        view = getattr(winreg, attribute, 0)

        if view not in registry_views:
            registry_views.append(view)

    registry_roots = [
        winreg.HKEY_CURRENT_USER,
        winreg.HKEY_LOCAL_MACHINE,
    ]

    seen_keys = set()

    for registry_root in registry_roots:

        for view in registry_views:

            try:
                with winreg.OpenKey(
                    registry_root,
                    UNINSTALL_REGISTRY_PATH,
                    0,
                    winreg.KEY_READ | view,
                ) as uninstall_key:

                    entry_count = winreg.QueryInfoKey(
                        uninstall_key
                    )[0]

                    for index in range(entry_count):

                        try:
                            subkey_name = winreg.EnumKey(
                                uninstall_key,
                                index,
                            )

                            identity = (
                                int(registry_root),
                                int(view),
                                subkey_name.casefold(),
                            )

                            if identity in seen_keys:
                                continue

                            seen_keys.add(identity)

                            with winreg.OpenKey(
                                uninstall_key,
                                subkey_name,
                                0,
                                winreg.KEY_READ | view,
                            ) as application_key:

                                values = {}

                                value_names = (
                                    "DisplayName",
                                    "Publisher",
                                    "DisplayVersion",
                                    "InstallLocation",
                                    "DisplayIcon",
                                    "SystemComponent",
                                    "ReleaseType",
                                    "ParentKeyName",
                                    "WindowsInstaller",
                                    "UninstallString",
                                )

                                for value_name in value_names:

                                    try:
                                        value, _ = (
                                            winreg.QueryValueEx(
                                                application_key,
                                                value_name,
                                            )
                                        )

                                        values[value_name] = value

                                    except OSError:
                                        continue

                                name = _clean_text(
                                    values.get("DisplayName")
                                )

                                if not name:
                                    continue

                                if values.get(
                                    "SystemComponent"
                                ) in (1, "1"):

                                    continue

                                if values.get("ParentKeyName"):
                                    continue

                                release_type = _clean_text(
                                    values.get("ReleaseType")
                                ).casefold()

                                if release_type in {
                                    "update",
                                    "hotfix",
                                    "security update",
                                }:
                                    continue

                                applications.append({
                                    "name": name,

                                    "publisher": _clean_text(
                                        values.get("Publisher")
                                    ),

                                    "version": _clean_text(
                                        values.get("DisplayVersion")
                                    ),

                                    "install_location": _clean_text(
                                        values.get("InstallLocation")
                                    ),

                                    "display_icon": _clean_text(
                                        values.get("DisplayIcon")
                                    ),

                                    "registry_key": subkey_name,

                                    "windows_installer": (
                                        str(
                                            values.get(
                                                "WindowsInstaller",
                                                ""
                                            )
                                        ) == "1"
                                    ),

                                    "source": "windows_registry",
                                })

                        except (
                            OSError,
                            ValueError,
                            TypeError,
                        ):
                            continue

            except OSError:
                continue

    return applications


def _find_windows_start_apps():
    """
    Discover Windows Start Apps using their registered AppIDs.

    This is read-only. It does not launch applications.
    """

    powershell = (
        Path(os.environ.get("SystemRoot", r"C:\Windows"))
        / "System32"
        / "WindowsPowerShell"
        / "v1.0"
        / "powershell.exe"
    )

    if not powershell.is_file():
        return []

    command = (
        "Get-StartApps | "
        "Select-Object Name, AppID | "
        "ConvertTo-Json -Compress"
    )

    try:
        result = subprocess.run(
            [
                str(powershell),
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                command,
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
            shell=False,
        )

        if result.returncode != 0 or not result.stdout.strip():
            return []

        records = json.loads(result.stdout)

        if isinstance(records, dict):
            records = [records]

        if not isinstance(records, list):
            return []

        applications = []

        for record in records:
            if not isinstance(record, dict):
                continue

            name = _clean_text(record.get("Name"))
            app_id = _clean_text(record.get("AppID"))

            # Accept only a simple Windows Application User Model ID.
                        # Accept standard Windows AppIDs and verified
            # GUID-based IDs generated for desktop shortcuts.

            standard_app_id = re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9._-]*"
                r"(?:![A-Za-z0-9][A-Za-z0-9._-]*)?",
                app_id,
                re.IGNORECASE,
            )

            generated_app_id = re.fullmatch(
                r"Microsoft\.AutoGenerated\."
                r"\{[0-9A-Fa-f]{8}-"
                r"[0-9A-Fa-f]{4}-"
                r"[0-9A-Fa-f]{4}-"
                r"[0-9A-Fa-f]{4}-"
                r"[0-9A-Fa-f]{12}\}",
                app_id,
                re.IGNORECASE,
            )

            if not (standard_app_id or generated_app_id):
                continue

            if not name:
                continue

            applications.append({
                "name": name,
                "app_id": app_id,
                "source": "windows_start_apps",
            })

        return applications

    except (
        OSError,
        subprocess.SubprocessError,
        json.JSONDecodeError,
        ValueError,
    ):
        return []


# ============================================================
# APPLICATION MERGING
# ============================================================

def _merge_applications(registry_entries, shortcuts, start_apps):
    """
    Merge matching registry and Start Menu records.

    Exact normalized names are used for matching.
    Different names are retained as separate records.
    """

    discovered = {}

    # Add registry records first.

    for application in registry_entries:

        key = _normalise_name(
            application["name"]
        )

        if not key:
            continue

        if key not in discovered:

            discovered[key] = {
                **application,
                "launch_path": "",
                "shortcut_path": "",
                "category": "",
                "has_start_menu_shortcut": False,
                "sources": ["windows_registry"],
                "target_path": "",
                "arguments": "",
                "working_directory": "",
                "target_exists": False,
                "shortcut_type": "registry_only",
                "launchable": False,
            }

    # Merge Start Menu shortcuts.

    for shortcut in shortcuts:

        key = _normalise_name(
            shortcut["name"]
        )

        if not key:
            continue

        existing = discovered.get(key)

        if existing:

            existing["shortcut_path"] = (
                shortcut["shortcut_path"]
            )

            existing["category"] = (
                shortcut["category"]
            )

            for field in (
                "target_path",
                "arguments",
                "working_directory",
                "target_exists",
                "shortcut_type",
                "launchable",
                "launch_path",
            ):

                existing[field] = shortcut.get(field)

            existing["has_start_menu_shortcut"] = True

            if "start_menu" not in existing["sources"]:
                existing["sources"].append(
                    "start_menu"
                )

        else:

            discovered[key] = {
                **shortcut,
                "publisher": "",
                "version": "",
                "install_location": "",
                "display_icon": "",
                "registry_key": "",
                "windows_installer": False,
                "has_start_menu_shortcut": True,
                "sources": ["start_menu"],
            }

    # Merge Windows Start Apps using their verified AppIDs.

    # Merge Windows Start Apps using IDs discovered directly
    # from Windows. The launch route is stored separately from
    # shortcut safety classification.

    for start_app in start_apps:
        key = _normalise_name(start_app["name"])

        if not key:
            continue

        existing = discovered.get(key)

        if existing:
            existing["windows_app_id"] = start_app["app_id"]
            existing["has_windows_start_app"] = True
            existing["launch_method"] = "windows_start_app"
            existing["launchable"] = True

            if "windows_start_apps" not in existing["sources"]:
                existing["sources"].append("windows_start_apps")

            # Do not overwrite shortcut_type or shortcut metadata.
            # A verified Windows Start App is an independent
            # launch route, not proof that its shortcut is safe.

        else:
            discovered[key] = {
                "name": start_app["name"],
                "publisher": "",
                "version": "",
                "install_location": "",
                "display_icon": "",
                "registry_key": "",
                "windows_installer": False,
                "launch_path": "",
                "shortcut_path": "",
                "category": "",
                "has_start_menu_shortcut": False,
                "has_windows_start_app": True,
                "sources": ["windows_start_apps"],
                "target_path": "",
                "arguments": "",
                "working_directory": "",
                "target_exists": False,
                "shortcut_type": "windows_start_app",
                "launch_method": "windows_start_app",
                "launchable": True,
                "windows_app_id": start_app["app_id"],
            }

    return list(discovered.values())


# ============================================================
# APPLICATION CLASSIFICATION
# ============================================================

def _classify_application(application):
    """
    Assign a broad category using application and shortcut metadata.
    """

    name = application["name"].casefold()

    category = application.get(
        "category",
        "",
    ).casefold()

    publisher = application.get(
        "publisher",
        "",
    ).casefold()

    shortcut_type = application.get(
        "shortcut_type",
        "",
    )

    # Restricted shortcuts must never be treated as normal apps.

    if shortcut_type == "restricted":
        return "restricted"

    if shortcut_type == "documentation":
        return "support"

    if shortcut_type == "website":
        return "website"

    if shortcut_type in {
        "non_executable",
        "missing_executable",
        "unverified",
    }:
        return "unverified"

    # System tools.

    if any(term in category for term in (
        "administrative tools",
        "system tools",
    )):
        return "system"

    if any(term in name for term in (
        "control panel",
        "command prompt",
        "powershell",
        "disk cleanup",
        "computer management",
        "event viewer",
        "character map",
        "task manager",
        "registry editor",
        "resource monitor",
        "services",
        "administrative tools",
        "performance monitor",
        "system configuration",
        "system information",
        "task scheduler",
        "windows defender firewall",
    )):
        return "system"

    # Documentation and support.

    if any(term in name for term in (
        "documentation",
        "readme",
        "release notes",
        "manuals",
        "module docs",
        "website",
    )):
        return "support"

    # Developer tools.

    if any(term in name for term in (
        "python",
        "git",
        "node.js",
        "visual studio code",
        "github copilot",
    )):
        return "developer"

    if "microsoft" in publisher:
        return "microsoft"

    return "application"


# ============================================================
# PUBLIC APPLICATION DISCOVERY API
# ============================================================

def discover_applications():
    """
    Build a read-only application catalogue.

    This function:
    - Reads Windows registry metadata.
    - Inspects Start Menu shortcuts.
    - Merges exact matching records.
    - Classifies discovered entries.

    It never launches applications.
    It never executes shortcut arguments.
    It never modifies the Windows registry.
    """

    registry_entries = _read_registry_entries()

    shortcuts = _find_shortcuts()

    start_apps = _find_windows_start_apps()

    applications = _merge_applications(
        registry_entries,
        shortcuts,
        start_apps,
    )

    for application in applications:

        application["category_type"] = (
            _classify_application(application)
        )

    applications.sort(
        key=lambda item: item["name"].casefold()
    )

    return {
        "count": len(applications),
        "registry_count": len(registry_entries),
        "shortcut_count": len(shortcuts),
        "applications": applications,
        "start_app_count": len(start_apps),
    }


def search_applications(query, applications=None):
    """
    Search applications by name or publisher.

    An existing catalogue can be supplied to avoid
    repeating Windows discovery.
    """

    needle = _normalise_name(query)

    if not needle:
        return []

    if applications is None:

        applications = discover_applications()[
            "applications"
        ]

    return [
        application
        for application in applications

        if (
            needle in _normalise_name(
                application["name"]
            )
            or needle in _normalise_name(
                application.get("publisher", "")
            )
        )
    ]