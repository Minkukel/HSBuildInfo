#include <HSBuildInfo.h>

namespace HSBuildInfo
{
    const char* toString(GitState state) noexcept
    {
        switch (state)
        {
            case GitState::Available:    return "Available";
            case GitState::Unavailable:  return "Unavailable";
            case GitState::NoRepository: return "NoRepository";
            case GitState::NoCommits:    return "NoCommits";
            case GitState::Unknown:      return "Unknown";
        }

        return "Unknown";
    }

    const char* toString(DirtyState state) noexcept
    {
        switch (state)
        {
            case DirtyState::Clean: return "Clean";
            case DirtyState::Dirty: return "Dirty";
            case DirtyState::Unknown: return "Unknown";
        }

        return "Unknown";
    }

    const FirmwareInfo& getFirmwareInfo() noexcept
    {
        return generated::firmwareInfo;
    }

    const GitInfo& getGitInfo() noexcept
    {
        return generated::gitInfo;
    }

    const ModuleInfo* getModules(std::size_t& count) noexcept
    {
        count = generated::moduleCount;

        if (count == 0)
        {
            return nullptr;
        }

        return generated::modules;
    }

    const ModuleInfo* findModule(std::string_view name) noexcept
    {
        for (std::size_t index = 0; index < generated::moduleCount; ++index)
        {
            const ModuleInfo& module = generated::modules[index];

            if (name == module.name)
            {
                return &module;
            }
        }

        return nullptr;
    }

    const char* getBuildId() noexcept
    {
        return generated::buildId;
    }
}
