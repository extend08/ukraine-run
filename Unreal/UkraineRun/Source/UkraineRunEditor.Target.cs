using UnrealBuildTool;

public class UkraineRunEditorTarget : TargetRules
{
    public UkraineRunEditorTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.Latest;
        IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
        ExtraModuleNames.Add("UkraineRun");
    }
}
