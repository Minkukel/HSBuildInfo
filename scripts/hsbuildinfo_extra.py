import datetime
import io
import json
import os
import re
import subprocess
import sys

from SCons.Script import AlwaysBuild
from SCons.Script import DefaultEnvironment
from SCons.Script import Import


Import("env", "pio_lib_builder", "projenv")


_SEMVER_PATTERN = re.compile(
    r"^v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
    r"(?:-((?:0|[1-9][0-9]*|[0-9A-Za-z-]*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9][0-9]*|[0-9A-Za-z-]*[A-Za-z-][0-9A-Za-z-]*))*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$"
)
_API_INCLUDE_PATTERN = re.compile(
    r"^\s*#\s*include\s*[<\"]HSBuildInfo\.h[>\"]",
    re.MULTILINE,
)
_SOURCE_EXTENSIONS = (".c", ".cc", ".cpp", ".cxx", ".ino")

_GIT_STATE_NAMES = {
    "available": "Available",
    "unavailable": "Unavailable",
    "no_repository": "NoRepository",
    "no_commits": "NoCommits",
    "unknown": "Unknown",
}

_DIRTY_STATE_NAMES = {
    "clean": "Clean",
    "dirty": "Dirty",
    "unknown": "Unknown",
}


def _git(cwd, arguments):
    command = ["git", "-C", cwd]
    command.extend(arguments)

    try:
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
        )
    except OSError:
        return None

    stdout, stderr = process.communicate()
    return process.returncode, stdout.rstrip("\r\n"), stderr.strip()


def _normalise_path(path):
    return os.path.normcase(os.path.realpath(os.path.abspath(path)))


def _find_repository(path):
    result = _git(path, ["rev-parse", "--show-toplevel"])

    if result is None:
        return "unavailable", ""

    return_code, output, error = result

    if return_code != 0:
        if "not a git repository" in error.lower():
            return "no_repository", ""
        return "unknown", ""

    return "available", _normalise_path(output)


def _dirty_state(repository_root, path=None):
    arguments = ["status", "--porcelain", "--untracked-files=normal"]

    if path:
        relative_path = os.path.relpath(path, repository_root)
        if relative_path != ".":
            arguments.extend(["--", relative_path.replace(os.sep, "/")])

    result = _git(repository_root, arguments)

    if result is None:
        return "unknown"

    return_code, output, _ = result

    if return_code != 0:
        return "unknown"

    return "dirty" if output else "clean"


def _repository_data(repository_root, status_path=None):
    head_result = _git(repository_root, ["rev-parse", "--verify", "HEAD"])
    if head_result is None:
        return {
            "state": "unavailable",
            "commit": "",
            "dirty": "unknown",
        }

    if head_result[0] == 0:
        state = "available"
        commit = head_result[1]
    else:
        error = head_result[2].lower()
        if "needed a single revision" in error:
            state = "no_commits"
        else:
            state = "unknown"
        commit = ""

    return {
        "state": state,
        "commit": commit,
        "dirty": (
            _dirty_state(repository_root, status_path)
            if state in ("available", "no_commits")
            else "unknown"
        ),
    }


def _main_git_info(project_dir):
    repository_state, repository_root = _find_repository(project_dir)

    if repository_state != "available":
        return {
            "state": repository_state,
            "repo_state": repository_state,
            "branch": "",
            "detached": False,
            "short_commit": "",
            "commit": "",
            "exact_tag": "",
            "previous_tag": "",
            "dirty": "unknown",
            "root": "",
        }

    repository = _repository_data(repository_root)
    state = repository["state"]
    repository_state = repository["state"]
    commit = repository["commit"]

    branch_result = _git(
        repository_root,
        ["symbolic-ref", "--quiet", "--short", "HEAD"],
    )
    branch = ""
    detached = False

    if branch_result is not None and branch_result[0] == 0:
        branch = branch_result[1]
    elif (
        branch_result is not None
        and not branch_result[2]
        and state == "available"
    ):
        detached = True
        branch = "DETACHED"
    elif branch_result is None:
        state = "unavailable"
    elif branch_result[2]:
        state = "unknown"

    short_commit = ""
    exact_tag = ""
    previous_tag = ""

    if state == "available":
        short_result = _git(
            repository_root,
            ["rev-parse", "--short=7", "HEAD"],
        )
        if short_result is not None and short_result[0] == 0:
            short_commit = short_result[1]

        exact_result = _git(
            repository_root,
            ["describe", "--tags", "--exact-match", "HEAD"],
        )
        if exact_result is not None and exact_result[0] == 0:
            exact_tag = exact_result[1]

        previous_target = "HEAD^" if exact_tag else "HEAD"
        previous_result = _git(
            repository_root,
            ["describe", "--tags", "--abbrev=0", previous_target],
        )
        if previous_result is not None and previous_result[0] == 0:
            previous_tag = previous_result[1]

    return {
        "state": state,
        "repo_state": repository_state,
        "branch": branch,
        "detached": detached,
        "short_commit": short_commit,
        "commit": commit,
        "exact_tag": exact_tag,
        "previous_tag": previous_tag,
        "dirty": repository["dirty"],
        "root": repository_root,
    }


def _module_git_info(module_path, main_git):
    module_path = _normalise_path(module_path)
    repository_state, repository_root = _find_repository(module_path)

    if repository_state != "available":
        return {
            "state": repository_state,
            "commit": "",
            "dirty": "unknown",
        }

    if main_git["root"] and repository_root == main_git["root"]:
        repository = {
            "state": main_git["repo_state"],
            "commit": main_git["commit"],
        }
    else:
        repository = _repository_data(repository_root)

    return {
        "state": repository["state"],
        "commit": repository["commit"],
        "dirty": _dirty_state(repository_root, module_path),
    }


def _option(environment, name, default=""):
    value = environment.GetProjectOption(name, default)

    if value is None:
        return default

    return str(value).strip()


def _build_time(environment):
    process_environment = environment.get("ENV", {})
    source_date_epoch = process_environment.get("SOURCE_DATE_EPOCH")

    if source_date_epoch is not None:
        try:
            timestamp = int(source_date_epoch)
        except (TypeError, ValueError):
            raise ValueError(
                "HSBuildInfo: SOURCE_DATE_EPOCH must be an integer."
            )

        build_time = datetime.datetime.fromtimestamp(
            timestamp,
            datetime.timezone.utc,
        )
    else:
        build_time = datetime.datetime.now()

    return build_time.strftime("%Y-%m-%d"), build_time.strftime("%H:%M:%S")


def _is_semver(version):
    return bool(_SEMVER_PATTERN.match(version))


def _build_id(version, git_info):
    safe_version = re.sub(r"[^A-Za-z0-9.+_-]+", "-", version).strip("-")
    commit = git_info["commit"] or "no-commit"
    dirty = git_info["dirty"]
    return "{}-{}-{}".format(safe_version or "unknown", commit, dirty)


def _c_string(value):
    return json.dumps(value, ensure_ascii=True)


def _enum_value(table, value):
    if value not in table:
        raise ValueError("HSBuildInfo: unsupported generated enum value.")

    return table[value]


def _library_json_version(builder):
    manifest_path = os.path.join(builder.path, "library.json")

    if not os.path.isfile(manifest_path):
        sys.stderr.write(
            "HSBuildInfo: library '{}' has no library.json; reporting "
            "UNKNOWN.\n".format(builder.name)
        )
        return "UNKNOWN"

    try:
        with io.open(manifest_path, "r", encoding="utf-8") as manifest_file:
            manifest = json.load(manifest_file)
    except (OSError, ValueError) as error:
        sys.stderr.write(
            "HSBuildInfo: cannot read library.json for '{}': {}; "
            "reporting UNKNOWN.\n".format(builder.name, error)
        )
        return "UNKNOWN"

    if not isinstance(manifest, dict) or manifest.get("name") != builder.name:
        sys.stderr.write(
            "HSBuildInfo: library.json name does not match resolved library "
            "'{}'; reporting UNKNOWN.\n".format(builder.name)
        )
        return "UNKNOWN"

    version = manifest.get("version")
    if not isinstance(version, str) or not _is_semver(version.strip()):
        sys.stderr.write(
            "HSBuildInfo: library '{}' has no valid semantic version in "
            "its own library.json; reporting UNKNOWN.\n".format(builder.name)
        )
        return "UNKNOWN"

    return version.strip()


def _selected_modules(environment, main_git):
    modules = []

    for builder in environment.GetLibBuilders():
        if not getattr(builder, "is_dependent", False):
            continue

        name = str(builder.name)
        version = _library_json_version(builder)

        module_git = _module_git_info(builder.path, main_git)
        if module_git["state"] != "available":
            sys.stderr.write(
                "HSBuildInfo: Git metadata for library '{}' is {}.\n".format(
                    name,
                    module_git["state"],
                )
            )
        elif module_git["dirty"] == "unknown":
            sys.stderr.write(
                "HSBuildInfo: dirty status for library '{}' is unknown.\n".format(
                    name
                )
            )

        modules.append(
            {
                "name": name,
                "version": version,
                "git": module_git,
            }
        )

    modules.sort(key=lambda item: (item["name"].casefold(), item["name"]))

    seen_names = set()
    for module in modules:
        if module["name"] in seen_names:
            raise RuntimeError(
                "HSBuildInfo: PlatformIO selected multiple libraries named "
                "'{}'. Module lookup would be ambiguous.".format(module["name"])
            )
        seen_names.add(module["name"])

    return modules


def _render_header(project_data, git_info, modules, build_id):
    lines = [
        "#pragma once",
        "",
        "namespace HSBuildInfo::generated",
        "{",
        "    inline constexpr FirmwareInfo firmwareInfo =",
        "    {",
        "        {}, {}, {}, {}, {}".format(
            _c_string(project_data["version"]),
            _c_string(project_data["project_name"]),
            _c_string(project_data["environment"]),
            _c_string(project_data["build_date"]),
            _c_string(project_data["build_time"]),
        ),
        "    };",
        "",
        "    inline constexpr GitInfo gitInfo =",
        "    {",
        "        GitState::{}, {}, {}, {}, {}, {}, {}, DirtyState::{}".format(
            _enum_value(_GIT_STATE_NAMES, git_info["state"]),
            _c_string(git_info["branch"]),
            "true" if git_info["detached"] else "false",
            _c_string(git_info["short_commit"]),
            _c_string(git_info["commit"]),
            _c_string(git_info["exact_tag"]),
            _c_string(git_info["previous_tag"]),
            _enum_value(_DIRTY_STATE_NAMES, git_info["dirty"]),
        ),
        "    };",
        "",
        "    inline constexpr ModuleInfo modules[] =",
        "    {",
    ]

    if modules:
        for module in modules:
            module_git = module["git"]
            lines.append(
                "        {{{}, {}, {}, GitState::{}, DirtyState::{}}},".format(
                    _c_string(module["name"]),
                    _c_string(module["version"]),
                    _c_string(module_git["commit"]),
                    _enum_value(_GIT_STATE_NAMES, module_git["state"]),
                    _enum_value(_DIRTY_STATE_NAMES, module_git["dirty"]),
                )
            )
    else:
        lines.append(
            '        {nullptr, "UNKNOWN", "", GitState::Unknown, '
            "DirtyState::Unknown},"
        )

    lines.extend(
        [
            "    };",
            "    inline constexpr std::size_t moduleCount = {};".format(
                len(modules)
            ),
            "    inline constexpr char buildId[] = {};".format(
                _c_string(build_id)
            ),
            "}",
            "",
        ]
    )

    return "\n".join(lines)


def _write_if_changed(path, content):
    encoded_content = content.encode("utf-8")

    if os.path.isfile(path):
        with open(path, "rb") as current_file:
            if current_file.read() == encoded_content:
                return

    output_directory = os.path.dirname(path)
    if not os.path.isdir(output_directory):
        os.makedirs(output_directory)

    temporary_path = path + ".tmp"
    with open(temporary_path, "wb") as output_file:
        output_file.write(encoded_content)

    os.replace(temporary_path, path)


def _generate_header(target, source, env):
    project_dir = env.subst("$PROJECT_DIR")
    environment_name = env.subst("$PIOENV")
    firmware_version = _option(
        env,
        "custom_hsbuildinfo_firmware_version",
        "UNKNOWN",
    )
    project_name = _option(
        env,
        "custom_hsbuildinfo_project_name",
        "",
    )

    if not firmware_version:
        sys.stderr.write(
            "HSBuildInfo: firmware version is not configured; reporting "
            "UNKNOWN.\n"
        )
        firmware_version = "UNKNOWN"
    elif not _is_semver(firmware_version):
        sys.stderr.write(
            "HSBuildInfo: firmware version '{}' is not semantic version "
            "syntax; reporting UNKNOWN.\n".format(firmware_version)
        )
        firmware_version = "UNKNOWN"

    if not project_name:
        project_name = os.path.basename(os.path.normpath(project_dir))

    build_date, build_time = _build_time(env)
    main_git = _main_git_info(project_dir)

    if main_git["state"] != "available":
        sys.stderr.write(
            "HSBuildInfo: main repository Git state is {}.\n".format(
                main_git["state"]
            )
        )
    elif main_git["dirty"] == "unknown":
        sys.stderr.write(
            "HSBuildInfo: main repository dirty status is unknown.\n"
        )

    modules = _selected_modules(env, main_git)
    project_data = {
        "version": firmware_version,
        "project_name": project_name,
        "environment": environment_name,
        "build_date": build_date,
        "build_time": build_time,
    }
    content = _render_header(
        project_data,
        main_git,
        modules,
        _build_id(firmware_version, main_git),
    )

    _write_if_changed(target[0].get_abspath(), content)
    return 0


def _project_sources_using_api(project_environment):
    source_directory = project_environment.subst("$PROJECT_SRC_DIR")
    sources = []

    for root, _, filenames in os.walk(source_directory):
        for filename in filenames:
            if not filename.lower().endswith(_SOURCE_EXTENSIONS):
                continue

            source_path = os.path.join(root, filename)
            with io.open(
                source_path,
                "r",
                encoding="utf-8",
                errors="replace",
            ) as source_file:
                if _API_INCLUDE_PATTERN.search(source_file.read()):
                    sources.append(project_environment.File(source_path))

    return sources


global_environment = DefaultEnvironment()

if not global_environment.get("__HSBUILDINFO_SCRIPT_REGISTERED", False):
    global_environment["__HSBUILDINFO_SCRIPT_REGISTERED"] = True

    build_directory = os.path.abspath(
        global_environment.subst("$BUILD_DIR")
    )
    generated_include_directory = os.path.join(
        build_directory,
        "hsbuildinfo",
        "include",
    )
    generated_header = os.path.join(
        generated_include_directory,
        "HSBuildInfoGenerated.h",
    )

    global_environment.PrependUnique(CPPPATH=[generated_include_directory])
    env.PrependUnique(CPPPATH=[generated_include_directory])
    projenv.PrependUnique(CPPPATH=[generated_include_directory])
    for library_builder in global_environment.GetLibBuilders():
        library_builder.env.PrependUnique(
            CPPPATH=[generated_include_directory]
        )

    header_target = global_environment.Command(
        generated_header,
        [],
        _generate_header,
    )
    AlwaysBuild(header_target)

    runtime_source = os.path.join(
        pio_lib_builder.src_dir,
        "HSBuildInfo.cpp",
    )
    if os.path.isfile(runtime_source):
        env.Depends(env.File(runtime_source), header_target)

    api_sources = _project_sources_using_api(projenv)
    if api_sources:
        projenv.Depends(api_sources, header_target)
