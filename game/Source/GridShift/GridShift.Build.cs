using UnrealBuildTool;
public class GridShift : ModuleRules {
 public GridShift(ReadOnlyTargetRules Target):base(Target){
 PCHUsage=PCHUsageMode.UseExplicitOrSharedPCHs;
 PublicDependencyModuleNames.AddRange(new string[]{"Core","CoreUObject","Engine","InputCore","HTTP","Json","ProceduralMeshComponent"});
 }
}