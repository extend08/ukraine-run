using UnrealBuildTool;

public class UkraineRun : ModuleRules
{
    public UkraineRun(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        CppStandard = CppStandardVersion.Cpp20;
        PublicDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", "InputCore", "Json", "ProceduralMeshComponent", "AudioMixer", "NonRealtimeAudioRenderer", "SignalProcessing",
            "MeshDescription", "StaticMeshDescription", "AnimationCore", "Niagara"
        });
    }
}
