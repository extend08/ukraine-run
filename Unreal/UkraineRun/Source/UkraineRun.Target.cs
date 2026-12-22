using UnrealBuildTool;

public class UkraineRunTarget : TargetRules
{
    public UkraineRunTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.Latest;
        IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
        ExtraModuleNames.Add("UkraineRun");
    }
}
