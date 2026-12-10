#include <HSBuildInfoPrint.h>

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

    void printFirmwareInfo(Print& out)
    {
        const FirmwareInfo& firmware = getFirmwareInfo();

        out.println();
        out.println("=== Firmware Build Info ===");
        out.printf("Project:     %s\n", firmware.projectName);
        out.printf("Version:     %s\n", firmware.version);
        out.printf("Environment: %s\n", firmware.environment);
        out.printf("Build date:  %s\n", firmware.buildDate);
        out.printf("Build time:  %s\n", firmware.buildTime);
    }

    void printGitInfo(Print& out)
    {
        const GitInfo& git = getGitInfo();

        out.println();
        out.println("=== Git Info ===");
        out.printf("State:       %s\n", toString(git.state));
        out.printf("Branch:      %s\n", git.branch);
        out.printf("Detached:    %s\n", git.detached ? "YES" : "NO");
        out.printf("Commit:      %s\n", git.commit);
        out.printf("Short hash:  %s\n", git.shortCommit);
        out.printf("Exact tag:   %s\n", git.exactTag);
        out.printf("Previous:    %s\n", git.previousTag);
        out.printf("Dirty state: %s\n", toString(git.dirty));
    }

    void printBuildId(Print& out)
    {
        out.println();
        out.println("=== Build ID ===");
        out.println(getBuildId());
    }

    void printModules(Print& out)
    {
        std::size_t count = 0;
        const ModuleInfo* modules = getModules(count);

        out.printf("\n=== Modules (%u) ===\n", static_cast<unsigned>(count));

        for (std::size_t i = 0; i < count; ++i)
        {
            out.printf(
                "%s: version=%s, commit=%s, git=%s, dirty=%s\n",
                modules[i].name,
                modules[i].version,
                modules[i].commit,
                toString(modules[i].gitState),
                toString(modules[i].dirty)
            );
        }
    }

    void printAll(Print& out)
    {
        printFirmwareInfo(out);
        printGitInfo(out);
        printBuildId(out);
        printModules(out);
    }
}
