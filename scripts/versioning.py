
import json
import re
import subprocess
import sys
from pathlib import Path


LIBRARY_FILE = "library.json"

# Conventional Commit types that trigger a version change.
VERSION_RULES = {
    "feat": "minor",
    "fix": "patch",
    "perf": "patch",
}

COMMIT_PATTERN = re.compile(
    r"^(?P<type>[a-z]+)(?:\([^)]+\))?(?P<breaking>!)?:"
)

VERSION_PATTERN = re.compile(
    r"^(?P<major>0|[1-9]\d*)\."
    r"(?P<minor>0|[1-9]\d*)\."
    r"(?P<patch>0|[1-9]\d*)$"
)


def git(*args):
    return subprocess.check_output(
        ["git", *args],
        text=True,
        encoding="utf-8"
    ).strip()


def git_optional(*args):
    result = subprocess.run(
        ["git", *args],
        text=True,
        encoding="utf-8",
        capture_output=True
    )

    if result.returncode != 0:
        return None

    return result.stdout.strip()


def parse_version(data):
    library = json.loads(data)
    version = library.get("version")

    match = VERSION_PATTERN.match(version or "")

    if not match:
        raise ValueError(
            f"Ongeldige library-versie: {version}"
        )

    return library, tuple(
        int(match.group(key))
        for key in ("major", "minor", "patch")
    )


def format_version(version):
    return ".".join(str(value) for value in version)


def bump_version(version, level):
    major, minor, patch = version

    if level == "major":
        return major + 1, 0, 0

    if level == "minor":
        return major, minor + 1, 0

    if level == "patch":
        return major, minor, patch + 1

    raise ValueError(f"Onbekend versietype: {level}")


def get_commit_level(message):
    lines = message.splitlines()

    if not lines:
        return None

    header = lines[0].strip()
    match = COMMIT_PATTERN.match(header)

    breaking = (
        match is not None and match.group("breaking") == "!"
    ) or any(
        re.match(r"^BREAKING CHANGE:", line.strip())
        for line in lines[1:]
    )

    if breaking:
        return "major"

    if not match:
        return None

    return VERSION_RULES.get(match.group("type"))


def bump():
    message_file = Path(sys.argv[2])
    message = message_file.read_text(encoding="utf-8")

    head_data = git_optional(
        "show", f"HEAD:{LIBRARY_FILE}"
    )

    if head_data is None:
        raise RuntimeError(
            "Geen bestaande HEAD-versie gevonden. "
            "Controleer de eerste commit handmatig."
        )

    staged_data = git(
        "show", f":{LIBRARY_FILE}"
    )

    _, head_version = parse_version(head_data)
    library, staged_version = parse_version(staged_data)

    # Een handmatige versieaanpassing heeft altijd voorrang.
    if staged_version != head_version:
        print(
            f"Versionering: handmatige versieaanpassing "
            f"{format_version(head_version)} -> "
            f"{format_version(staged_version)}"
        )
        return

    # Bepaal of het commit type een versieaanpassing vereist.
    level = get_commit_level(message)

    if level is None:
        print(
            "Versionering: geen automatische "
            "versieaanpassing nodig."
        )
        return

    expected_version = bump_version(
        head_version, level
    )

    library["version"] = format_version(
        expected_version
    )

    output = json.dumps(
        library,
        indent=4,
        ensure_ascii=False
    ) + "\n"

    Path(LIBRARY_FILE).write_text(
        output,
        encoding="utf-8"
    )

    subprocess.run(
        ["git", "add", "--", LIBRARY_FILE],
        check=True
    )

    print(
        f"Versionering: {format_version(head_version)} "
        f"-> {format_version(expected_version)}"
    )


def create_tag():
    current_data = git(
        "show", f"HEAD:{LIBRARY_FILE}"
    )

    _, current_version = parse_version(current_data)
    version = format_version(current_version)
    tag = f"v{version}"

    parent = git_optional("rev-parse", "HEAD^")

    if parent is not None:
        previous_data = git_optional(
            "show", f"HEAD^:{LIBRARY_FILE}"
        )

        if previous_data is not None:
            _, previous_version = parse_version(
                previous_data
            )

            if current_version == previous_version:
                return

    if git_optional("rev-parse", "-q", "--verify", f"refs/tags/{tag}"):
        print(f"WAARSCHUWING: tag {tag} bestaat al.")
        return

    subprocess.run(
        [
            "git", "tag", "-a", tag,
            "-m", f"Release {tag}"
        ],
        check=True
    )

    print(f"Git-tag aangemaakt: {tag}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Gebruik: versioning.py bump|tag")

    try:
        if sys.argv[1] == "bump":
            bump()
        elif sys.argv[1] == "tag":
            create_tag()
        else:
            sys.exit("Onbekende opdracht.")

    except Exception as error:
        print(f"Versionering fout: {error}")
        sys.exit(1)
