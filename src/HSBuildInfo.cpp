#include <HSBuildInfo.h>

namespace HSBuildInfo
{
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
