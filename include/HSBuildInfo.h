#pragma once

#include <cstddef>
#include <cstdint>
#include <string_view>

namespace HSBuildInfo
{
    enum class GitState : std::uint8_t
    {
        Available,
        Unavailable,
        NoRepository,
        NoCommits,
        Unknown
    };

    enum class DirtyState : std::uint8_t
    {
        Clean,
        Dirty,
        Unknown
    };

    struct FirmwareInfo
    {
        const char* version;
        const char* projectName;
        const char* environment;
        const char* buildDate;
        const char* buildTime;
    };

    struct GitInfo
    {
        GitState state;
        const char* branch;
        bool detached;
        const char* shortCommit;
        const char* commit;
        const char* exactTag;
        const char* previousTag;
        DirtyState dirty;
    };

    struct ModuleInfo
    {
        const char* name;
        const char* version;
        const char* commit;
        GitState gitState;
        DirtyState dirty;
    };

    const char* toString(GitState state) noexcept;
    const char* toString(DirtyState state) noexcept;

    const FirmwareInfo& getFirmwareInfo() noexcept;
    const GitInfo& getGitInfo() noexcept;
    const ModuleInfo* getModules(std::size_t& count) noexcept;
    const ModuleInfo* findModule(std::string_view name) noexcept;
    const char* getBuildId() noexcept;
}

#include <HSBuildInfoGenerated.h>
