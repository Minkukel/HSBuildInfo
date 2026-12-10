#pragma once

#include <Print.h>

#include <HSBuildInfo.h>

// Optional presentation helpers on top of the pure data API.
// They only depend on the Arduino Print interface (Serial, etc.),
// not on HSLogger.
namespace HSBuildInfo
{
    const char* toString(GitState state) noexcept;
    const char* toString(DirtyState state) noexcept;

    void printFirmwareInfo(Print& out);
    void printGitInfo(Print& out);
    void printBuildId(Print& out);
    void printModules(Print& out);
    void printAll(Print& out);
}
