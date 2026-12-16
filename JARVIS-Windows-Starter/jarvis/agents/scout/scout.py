from .web_intelligence import (
    search_web,
    research_web,
    extract_webpages,
)

from .file_intelligence import (
    search_filename,
    search_folders,
    search_content,
    read_text_file,
    project_structure,
    list_folders as list_local_folders,
)

from .programming_research import research_programming


class Scout:
    """IRIS's strictly read-only intelligence agent."""

    def __init__(self, config):
        self.roots = config["search_roots"]

    # ========================================================
    # INTERNET INTELLIGENCE
    # ========================================================

    def search_internet(self, query):
        return search_web(query)

    def research_topic(self, query):
        return research_web(query)

    def read_webpage(self, url):
        return extract_webpages(url)

    def research_programming(self, query):
        return research_programming(query)

    # ========================================================
    # LOCAL FILE INTELLIGENCE
    # ========================================================

    def list_folders(self, limit=200):
        folders, truncated = list_local_folders(
            self.roots,
            limit=limit,
        )

        if not folders:
            return "SCOUT: No accessible folders were found."

        lines = [
            f"SCOUT: Found {len(folders)} folders:"
        ]

        lines.extend(
            f"{index}. {folder}"
            for index, folder in enumerate(folders, 1)
        )

        if truncated:
            lines.append(
                f"\nOutput limited to {limit} folders. "
                "Navigate into individual folders or use a more specific search."
            )

        return "\n".join(lines)

    def find_folders(self, query, limit=50):
        results = search_folders(query, self.roots, limit=limit)

        if not results:
            return f"SCOUT: No folders found matching '{query}'."

        lines = [
            f"SCOUT: Found {len(results)} folders matching '{query}':"
        ]

        lines.extend(
            f"{index}. {path}"
            for index, path in enumerate(results, 1)
        )

        return "\n".join(lines)

    def find_files(self, query):
        results = search_filename(query, self.roots)

        if not results:
            return f"SCOUT: No files found matching '{query}'."

        lines = [
            f"SCOUT: Found {len(results)} matching files:"
        ]

        lines.extend(
            f"{index}. {path}"
            for index, path in enumerate(results, 1)
        )

        return "\n".join(lines)

    def find_file_matches(self, query, limit=50):
        """Return structured file paths for the dashboard."""
        return search_filename(query, self.roots, limit=limit)

    def find_folder_matches(self, query, limit=50):
        """Return structured folder paths for the dashboard."""
        return search_folders(query, self.roots, limit=limit)

    def search_inside_files(self, query):
        results = search_content(query, self.roots)

        if not results:
            return f"SCOUT: No matches found for '{query}'."

        lines = [
            f"SCOUT: Found {len(results)} matching files:"
        ]

        for index, (path, line_number, excerpt) in enumerate(results, 1):
            lines.append(
                f"{index}. {path}\n"
                f"   Line: {line_number}\n"
                f"   Match: {excerpt}"
            )

        return "\n".join(lines)

    def inspect_file(self, path):
        content, error = read_text_file(path, self.roots)

        if error:
            return f"SCOUT: {error}"

        return (
            "SCOUT FILE INSPECTION\n"
            f"File: {path}\n"
            f"{'-' * 45}\n"
            f"{content[:12000]}"
        )

    def inspect_project(self, path):
        items, error = project_structure(path, self.roots)

        if error:
            return f"SCOUT: {error}"

        return (
            "SCOUT PROJECT ANALYSIS\n\n"
            + "\n".join(items)
        )