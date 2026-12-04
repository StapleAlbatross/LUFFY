import re
import subprocess
from pathlib import Path

ROOT = Path.cwd()
README = ROOT / "README.md"
SECTION_TITLE = "### 📝 Complete TODO List"
ITEM_RE = re.compile(r"^- \[ \] \*\*(?P<path>[^*]+):(?P<line>\d+)\*\* - (?P<text>.*)$")


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def parse_todos(relative_path: str):
    path = ROOT / relative_path
    text = path.read_text(encoding="utf-8", errors="replace")
    todos = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        match = re.match(r"^\s*#\s*TODO\b(.*)$", line)
        if not match:
            continue
        remainder = match.group(1).strip()
        if remainder.startswith("("):
            closing = remainder.find(")")
            if closing != -1:
                todo_text = remainder[: closing + 1] + remainder[closing + 1 :]
            else:
                todo_text = remainder
        else:
            if remainder.startswith(":"):
                remainder = remainder[1:].strip()
            todo_text = remainder
        todo_text = re.sub(r"^(\([^)]*\))\s*:\s*", r"\1 ", todo_text.strip()).strip()
        if todo_text:
            todos.append((line_number, todo_text))
    return todos


def main() -> None:
    all_python_files = git("ls-files", "--", "*.py").splitlines()
    print(f"Scanned {len(all_python_files)} tracked Python files")

    todo_by_file = {}
    for relative_path in all_python_files:
        if (ROOT / relative_path).is_file():
            todo_by_file[relative_path] = parse_todos(relative_path)

    changed_python_files = [
        path
        for path in git("diff", "--name-only", "origin/main...HEAD", "--", "*.py").splitlines()
        if path.endswith(".py")
    ]
    print("Changed Python files since main:", changed_python_files)
    if not changed_python_files:
        raise SystemExit("No Python file changes found between origin/main and HEAD")

    lines = README.read_text(encoding="utf-8").splitlines()
    section_start = next(i for i, line in enumerate(lines) if line.strip() == SECTION_TITLE)
    section_end = next(
        (i for i in range(section_start + 1, len(lines)) if lines[i].startswith("## ")),
        len(lines),
    )

    changed_set = set(changed_python_files)
    inserted = set()
    updated_lines = lines[: section_start + 1]

    for index in range(section_start + 1, section_end):
        line = lines[index]
        match = ITEM_RE.match(line)
        if match and match.group("path") in changed_set:
            path = match.group("path")
            if path not in inserted:
                for line_number, todo_text in sorted(todo_by_file.get(path, [])):
                    updated_lines.append(f"- [ ] **{path}:{line_number}** - {todo_text}")
                inserted.add(path)
            continue
        updated_lines.append(line)

    for path in changed_python_files:
        if path not in inserted:
            for line_number, todo_text in sorted(todo_by_file.get(path, [])):
                updated_lines.append(f"- [ ] **{path}:{line_number}** - {todo_text}")
            inserted.add(path)

    updated_lines.extend(lines[section_end:])
    README.write_text("\n".join(updated_lines) + "\n", encoding="utf-8")

    for path in changed_python_files:
        print(f"\n{path}: {len(todo_by_file.get(path, []))} current TODO(s)")
        for line_number, todo_text in sorted(todo_by_file.get(path, [])):
            print(f"  {line_number}: {todo_text}")

    changed_readme = git("diff", "--name-only", "--", "README.md")
    if "README.md" not in changed_readme:
        raise SystemExit("README.md was not modified")
    print("\nREADME.md updated successfully")


if __name__ == "__main__":
    main()
