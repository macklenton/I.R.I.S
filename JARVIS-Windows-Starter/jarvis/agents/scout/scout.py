from .web_intelligence import search_web, research_web, extract_webpages
from .file_intelligence import (
    search_filename,
    search_content,
    read_text_file,
    project_structure,
)


class Scout:
    """IRIS's read-only file intelligence agent."""

    def __init__(self, config):
        self.roots = config["search_roots"]
    def search_internet(self, query):
        return search_web(query)
    def search_internet(self, query):
        return search_web(query)

    def research_topic(self, query):
        return research_web(query)

    def read_webpage(self, url):
        return extract_webpages(url)

    def find_files(self, query):
        results = search_filename(query, self.roots)

        if not results:
            return f"SCOUT: No files found matching '{query}'."

        lines = [
            f"SCOUT: Found {len(results)} matching files:"
        ]

        lines.extend(
            f"{i}. {path}"
            for i, path in enumerate(results, 1)
        )

        return "\n".join(lines)

    def search_inside_files(self, query):
        results = search_content(query, self.roots)

        if not results:
            return f"SCOUT: No matches found for '{query}'."

        lines = [
            f"SCOUT: Found {len(results)} matching files:"
        ]

        for i, (path, line_number, excerpt) in enumerate(results, 1):
            lines.append(
                f"{i}. {path}\n"
                f"   Line: {line_number}\n"
                f"   Match: {excerpt}"
            )

        return "\n".join(lines)

    def inspect_file(self, path):
        content, error = read_text_file(path, self.roots)

        if error:
            return f"SCOUT: {error}"

        return (
            f"SCOUT FILE INSPECTION\n"
            f"File: {path}\n"
            f"{'-' * 45}\n"
            f"{content[:12000]}"
        )

    def inspect_project(self, path):
        items, error = project_structure(path, self.roots)

        if error:
            return f"SCOUT: {error}"

        return "SCOUT PROJECT ANALYSIS\n\n" + "\n".join(items)

