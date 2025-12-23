"""Tech stack detection from repository files."""

import re
from pathlib import Path
from typing import Optional

from ..models import TechStack


# Extension to language mapping
EXTENSION_TO_LANGUAGE = {
    ".cs": "C#",
    ".xaml": "XAML",
    ".js": "JavaScript",
    ".jsx": "JavaScript (React)",
    ".ts": "TypeScript",
    ".tsx": "TypeScript (React)",
    ".vue": "Vue.js",
    ".py": "Python",
    ".go": "Go",
    ".swift": "Swift",
    ".kt": "Kotlin",
    ".java": "Java",
    ".rb": "Ruby",
    ".rs": "Rust",
    ".cpp": "C++",
    ".c": "C",
    ".h": "C/C++ Headers",
    ".sql": "SQL",
    ".html": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".json": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".xml": "XML",
    ".md": "Markdown",
}


class TechStackAnalyser:
    """Analyse repository to detect technology stack."""

    def analyse(
        self,
        file_extensions: dict[str, int],
        project_files: dict[str, str],
    ) -> TechStack:
        """Analyse file extensions and project files to detect tech stack.

        Args:
            file_extensions: Dict of {extension: count}
            project_files: Dict of {filepath: content}

        Returns:
            TechStack with detected technologies
        """
        tech_stack = TechStack()

        # Detect languages from file extensions
        tech_stack.languages = self._detect_languages(file_extensions)

        # Detect frameworks from project files
        frameworks, tools, patterns = self._analyse_project_files(project_files)
        tech_stack.frameworks = frameworks
        tech_stack.tools = tools
        tech_stack.patterns = patterns

        return tech_stack

    def _detect_languages(self, extensions: dict[str, int]) -> dict[str, int]:
        """Map file extensions to languages with counts."""
        languages: dict[str, int] = {}

        # Ignore non-code extensions
        ignore_extensions = {
            ".json",
            ".yaml",
            ".yml",
            ".xml",
            ".md",
            ".txt",
            ".gitignore",
            ".editorconfig",
            ".png",
            ".jpg",
            ".svg",
            ".ico",
        }

        for ext, count in extensions.items():
            if ext in ignore_extensions:
                continue
            if ext in EXTENSION_TO_LANGUAGE:
                lang = EXTENSION_TO_LANGUAGE[ext]
                languages[lang] = languages.get(lang, 0) + count

        # Sort by count descending
        return dict(sorted(languages.items(), key=lambda x: -x[1]))

    def _analyse_project_files(
        self, project_files: dict[str, str]
    ) -> tuple[list[str], list[str], list[str]]:
        """Analyse project config files for frameworks and tools."""
        frameworks: set[str] = set()
        tools: set[str] = set()
        patterns: set[str] = set()

        for filepath, content in project_files.items():
            filename = Path(filepath).name

            if filename.endswith(".csproj"):
                f, t, p = self._analyse_csproj(content)
                frameworks.update(f)
                tools.update(t)
                patterns.update(p)

            elif filename == "package.json":
                f, t, p = self._analyse_package_json(content)
                frameworks.update(f)
                tools.update(t)
                patterns.update(p)

            elif filename == "go.mod":
                frameworks.add("Go Modules")
                tools.add("Go")

            elif filename == "Cargo.toml":
                frameworks.add("Cargo")
                tools.add("Rust")

            elif filename in ("requirements.txt", "pyproject.toml"):
                f, t, p = self._analyse_python_project(content, filename)
                frameworks.update(f)
                tools.update(t)
                patterns.update(p)

        return sorted(frameworks), sorted(tools), sorted(patterns)

    def _analyse_csproj(
        self, content: str
    ) -> tuple[list[str], list[str], list[str]]:
        """Analyse .NET .csproj file."""
        frameworks: list[str] = []
        tools: list[str] = ["dotnet"]
        patterns: list[str] = []

        # .NET version
        if "net9.0" in content:
            frameworks.append(".NET 9")
        elif "net8.0" in content:
            frameworks.append(".NET 8")
        elif "net7.0" in content:
            frameworks.append(".NET 7")
        elif "net6.0" in content:
            frameworks.append(".NET 6")

        # MAUI
        if "UseMaui" in content or "<UseMaui>true</UseMaui>" in content:
            frameworks.append(".NET MAUI")
            patterns.append("Cross-Platform Mobile")

        # Xamarin
        if "Xamarin" in content:
            frameworks.append("Xamarin")
            patterns.append("Cross-Platform Mobile")

        # Common packages
        if "CommunityToolkit.Mvvm" in content:
            frameworks.append("MVVM Toolkit")
            patterns.append("MVVM")

        if "Microsoft.Extensions.DependencyInjection" in content:
            patterns.append("Dependency Injection")

        if "SQLite" in content or "sqlite" in content.lower():
            frameworks.append("SQLite")
            patterns.append("Local Database")

        if "Newtonsoft.Json" in content or "System.Text.Json" in content:
            patterns.append("JSON Serialisation")

        if "EntityFramework" in content or "Microsoft.EntityFrameworkCore" in content:
            frameworks.append("Entity Framework Core")
            patterns.append("ORM")

        if "xunit" in content.lower() or "nunit" in content.lower() or "mstest" in content.lower():
            tools.append("Unit Testing")

        if "Moq" in content:
            tools.append("Mocking Framework")

        # Azure
        if "Azure" in content:
            frameworks.append("Azure SDK")

        # Firebase
        if "Firebase" in content:
            frameworks.append("Firebase")

        return frameworks, tools, patterns

    def _analyse_package_json(
        self, content: str
    ) -> tuple[list[str], list[str], list[str]]:
        """Analyse Node.js package.json."""
        frameworks: list[str] = []
        tools: list[str] = ["npm"]
        patterns: list[str] = []

        # React
        if '"react"' in content:
            frameworks.append("React")
        if '"react-native"' in content:
            frameworks.append("React Native")
            patterns.append("Cross-Platform Mobile")

        # Vue
        if '"vue"' in content:
            frameworks.append("Vue.js")
        if '"nuxt"' in content:
            frameworks.append("Nuxt.js")

        # Angular
        if '"@angular/core"' in content:
            frameworks.append("Angular")

        # Next.js
        if '"next"' in content:
            frameworks.append("Next.js")

        # Express
        if '"express"' in content:
            frameworks.append("Express.js")
            patterns.append("REST API")

        # TypeScript
        if '"typescript"' in content:
            tools.append("TypeScript")

        # Testing
        if '"jest"' in content or '"mocha"' in content or '"vitest"' in content:
            tools.append("Unit Testing")

        # State management
        if '"redux"' in content or '"@reduxjs/toolkit"' in content:
            frameworks.append("Redux")
            patterns.append("State Management")
        if '"vuex"' in content or '"pinia"' in content:
            patterns.append("State Management")

        return frameworks, tools, patterns

    def _analyse_python_project(
        self, content: str, filename: str
    ) -> tuple[list[str], list[str], list[str]]:
        """Analyse Python requirements.txt or pyproject.toml."""
        frameworks: list[str] = []
        tools: list[str] = ["Python"]
        patterns: list[str] = []

        content_lower = content.lower()

        # Web frameworks
        if "django" in content_lower:
            frameworks.append("Django")
            patterns.append("Web Framework")
        if "flask" in content_lower:
            frameworks.append("Flask")
            patterns.append("Web Framework")
        if "fastapi" in content_lower:
            frameworks.append("FastAPI")
            patterns.append("REST API")

        # Data science
        if "pandas" in content_lower:
            frameworks.append("Pandas")
            patterns.append("Data Analysis")
        if "numpy" in content_lower:
            frameworks.append("NumPy")
        if "scikit-learn" in content_lower or "sklearn" in content_lower:
            frameworks.append("scikit-learn")
            patterns.append("Machine Learning")

        # Testing
        if "pytest" in content_lower:
            tools.append("pytest")

        # CLI
        if "click" in content_lower or "typer" in content_lower:
            patterns.append("CLI Application")

        return frameworks, tools, patterns
