using UnrealBuildTool;
public class GridShiftTarget : TargetRules {
 public GridShiftTarget(TargetInfo Target):base(Target){
 Type=TargetType.Game;
 DefaultBuildSettings = BuildSettingsVersion.V8;
 IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
 ExtraModuleNames.Add("GridShift");
 }
}
