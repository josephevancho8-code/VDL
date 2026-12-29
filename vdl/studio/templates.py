"""Language-specific starter templates for VDL projects."""

import re
from dataclasses import dataclass


class ProjectTemplateError(ValueError):
    """Raised when a requested project template is unavailable."""


@dataclass(frozen=True)
class ProjectTemplate:
    language: str
    framework: str | None
    entry_point: str
    files: dict[str, str]

    def generate_files(self, project_name, entry_point=None):
        selected_entry = entry_point or self.entry_point
        generated = dict(self.files)

        if selected_entry != self.entry_point:
            generated[selected_entry] = generated.pop(self.entry_point)

        safe_name = re.sub(
            r"[^a-z0-9_]+", "_", project_name.lower()
        ).strip("_") or "vdl_project"

        return {
            path: content.replace("{{project_name}}", safe_name).replace(
                "{{entry_point}}", selected_entry
            )
            for path, content in generated.items()
        }


_TEMPLATES = {
    ("python", None): ProjectTemplate(
        "python", None, "main.py",
        {
            "main.py": '''"""Entry point for {{project_name}}."""


def main():
    print("Hello from VDL!")


if __name__ == "__main__":
    main()
''',
            "README.md": "# {{project_name}}\n\nA Python project created with VDL Studio.\n\nRun with `python3 main.py`.\n",
        },
    ),

    ("cpp", None): ProjectTemplate(
        "cpp", None, "src/main.cpp",
        {
            "src/main.cpp": '''#include <iostream>

int main() {
    std::cout << "Hello from VDL!" << std::endl;
    return 0;
}
''',
            "include/.gitkeep": "",
            "CMakeLists.txt": '''cmake_minimum_required(VERSION 3.16)
project({{project_name}} LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_executable({{project_name}} {{entry_point}})
target_include_directories({{project_name}} PRIVATE include)
''',
            "README.md": "# {{project_name}}\n\nA C++ project created with VDL Studio.\n\nBuild with CMake.\n",
        },
    ),

    ("dart", None): ProjectTemplate(
        "dart", None, "bin/main.dart",
        {
            "bin/main.dart": '''void main() {
  print('Hello from VDL!');
}
''',
            "pubspec.yaml": '''name: {{project_name}}
description: A Dart project created with VDL Studio.
version: 0.1.0
publish_to: none

environment:
  sdk: '>=3.0.0 <4.0.0'
''',
            "README.md": "# {{project_name}}\n\nA Dart project created with VDL Studio.\n\nRun with `dart run bin/main.dart`.\n",
        },
    ),

    ("dart", "flutter"): ProjectTemplate(
        "dart", "flutter", "lib/main.dart",
        {
            "lib/main.dart": '''import 'package:flutter/material.dart';

void main() {
  runApp(const VDLApp());
}

class VDLApp extends StatelessWidget {
  const VDLApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: '{{project_name}}',
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: Colors.blue),
        useMaterial3: true,
      ),
      home: const HomePage(),
    );
  }
}

class HomePage extends StatelessWidget {
  const HomePage({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('VDL Starter App')),
      body: const Center(
        child: Text('Hello from VDL and Flutter!'),
      ),
    );
  }
}
''',
            "pubspec.yaml": '''name: {{project_name}}
description: A Flutter project created with VDL Studio.
publish_to: none
version: 0.1.0+1

environment:
  sdk: '>=3.0.0 <4.0.0'

dependencies:
  flutter:
    sdk: flutter

dev_dependencies:
  flutter_test:
    sdk: flutter

flutter:
  uses-material-design: true
''',
            "README.md": "# {{project_name}}\n\nA Flutter project created with VDL Studio.\n\nRun `flutter pub get` when ready.\n",
        },
    ),
}


def resolve_template(language, framework=None):
    if not isinstance(language, str) or not language.strip():
        raise ProjectTemplateError(
            "Project language must be a non-empty string."
        )

    language = language.strip().lower()

    if isinstance(framework, str):
        framework = framework.strip().lower()

    if language in {"c++", "cxx"}:
        language = "cpp"

    if language == "flutter":
        language = "dart"
        framework = "flutter"

    template = _TEMPLATES.get((language, framework))

    if template is None:
        if language in {"python", "cpp", "dart"}:
            raise ProjectTemplateError(
                f"Unsupported framework for {language}: {framework!r}"
            )
        raise ProjectTemplateError(
            f"Unsupported project language: {language!r}"
        )

    return template


def available_templates():
    """Return supported language/framework combinations."""
    return tuple(_TEMPLATES.keys())
