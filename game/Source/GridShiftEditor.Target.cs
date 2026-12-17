using UnrealBuildTool;
public class GridShiftEditorTarget : TargetRules {
 public GridShiftEditorTarget(TargetInfo Target):base(Target){
 Type=TargetType.Editor;
 DefaultBuildSettings = BuildSettingsVersion.V8;
 IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
 ExtraModuleNames.Add("GridShift");
 }
}
