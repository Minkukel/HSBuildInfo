# HSBuildInfo

HSBuildInfo embeds firmware, Git and resolved PlatformIO library metadata as
compile-time constants. It targets PlatformIO, ESP32 and C++17. Runtime code
uses fixed data and has no dependency on HSLogger, HSHardwareInfo or Arduino
`String`.

## PlatformIO integration

Add HSBuildInfo as a project dependency and set the firmware version in the
selected environment:

```ini
[env:esp32dev]
platform = espressif32
board = esp32dev
framework = arduino
build_unflags = -std=gnu++11
build_flags = -std=gnu++17
lib_deps =
    https://github.com/Minkukel/HSBuildInfo.git
custom_hsbuildinfo_firmware_version = 2.1.0
custom_hsbuildinfo_project_name = PlantController
```

The version is required for traceable firmware. The project name is optional;
if omitted, HSBuildInfo uses the project directory name.
For release builds, pin the dependency to a published tag or commit.

Include the public API from application code to make PlatformIO's Library
Dependency Finder select the module:

```cpp
#include <HSBuildInfo.h>
```

The library manifest activates its `build.extraScript`. The script registers
an always-considered SCons target for the generated header, adds the generated
include directory to the project and library environments, and writes the
header only when its content changes. The output lives under the active
PlatformIO build directory and is not a maintained source file. No manual
`.pio` include path or project `extra_scripts` entry is required.

The generator runs when compilation needs the generated header. This is
deliberate: PlatformIO may load library `extraScript` files while it is still
enumerating candidate libraries. At the generated-header target's execution,
the LDF graph is resolved and the script records only library builders
selected for the active environment. The public header includes the generated
header, so translation units using HSBuildInfo depend on its generation
before compilation. The script also adds explicit SCons dependencies for
the runtime source and project source files that directly include the API.

## Firmware and Git metadata

Firmware version comes from `custom_hsbuildinfo_firmware_version`. Module
semantic versions come from each resolved library's `library.json` `version`
field. A missing or invalid version is reported as `UNKNOWN`; Git URL tags
are not treated as a substitute.

The main repository and each resolved module source are inspected separately:

- A module in the main repository uses the main repository commit and a
  path-scoped dirty check.
- A module in its own Git repository uses that repository's commit and dirty
  status.
- A missing repository, unavailable Git executable, or repository without
  commits is represented explicitly. Git command failures that cannot be
  classified are `Unknown`. Unknown dirty status is never reported as clean.
- Main repository data includes branch/detached state, full and short commit,
  exact tag and the nearest preceding reachable tag.

Only libraries selected by PlatformIO's LDF graph are inventoried. LDF can
miss dependencies hidden in source files depending on `lib_ldf_mode`, and its
graph does not prove that every selected library's code is retained by the
linker or used at runtime. See [ARCHITECTURE.md](./ARCHITECTURE.md) for these
boundaries and data provenance.

If `SOURCE_DATE_EPOCH` is set, its integer Unix timestamp is used and converted
to UTC. Otherwise, local build time is embedded. A changing timestamp changes
the generated content; identical content leaves the generated file untouched.

## Runtime API

```cpp
const HSBuildInfo::FirmwareInfo& firmware =
    HSBuildInfo::getFirmwareInfo();
const HSBuildInfo::GitInfo& git = HSBuildInfo::getGitInfo();

std::size_t moduleCount = 0;
const HSBuildInfo::ModuleInfo* modules =
    HSBuildInfo::getModules(moduleCount);

const HSBuildInfo::ModuleInfo* wifi =
    HSBuildInfo::findModule("HSWifiManager");
const char* buildId = HSBuildInfo::getBuildId();
```

`FirmwareInfo` has `version`, `projectName`, `environment`, `buildDate` and
`buildTime` fields. `GitInfo` exposes repository state, branch, detached
status, short/full commit, exact/previous tag and dirty state. Each
`ModuleInfo` provides name, semantic version, full commit, repository state
and dirty state. States use `GitState` and `DirtyState` enums; empty tag or
commit strings mean that value is not available. Returned strings refer to
static compile-time storage.

HSBuildInfo provides data only. Applications decide whether and how to log
or display it, for example:

```cpp
Serial.printf(
    "Firmware %s (%s), commit %s, dirty state %u\n",
    firmware.version,
    firmware.projectName,
    git.commit,
    static_cast<unsigned>(git.dirty)
);

for (std::size_t index = 0; index < moduleCount; ++index)
{
    Serial.printf(
        "%s %s, commit %s\n",
        modules[index].name,
        modules[index].version,
        modules[index].commit
    );
}
```

### Optional print helpers

`HSBuildInfoPrint.h` offers ready-made output on top of the data API. It
depends only on the Arduino `Print` interface (not on HSLogger); the core
`HSBuildInfo.h` stays free of Arduino headers.

```cpp
#include <HSBuildInfoPrint.h>

HSBuildInfo::printAll(Serial);          // everything below in one call
HSBuildInfo::printFirmwareInfo(Serial);
HSBuildInfo::printGitInfo(Serial);
HSBuildInfo::printBuildId(Serial);
HSBuildInfo::printModules(Serial);
```

`toString(GitState)` and `toString(DirtyState)` return static text.

The build ID combines firmware version, full commit (or `no-commit`) and
dirty state. It marks local modifications but is not a content hash of those
changes.
