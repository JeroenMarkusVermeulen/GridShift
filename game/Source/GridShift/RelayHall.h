#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RelayHall.generated.h"

class UBoxComponent;
class UPointLightComponent;
class UInstancedStaticMeshComponent;
class UStaticMeshComponent;
class UMaterialInstanceDynamic;

UCLASS()
class GRIDSHIFT_API ARelayHall : public AActor {
 GENERATED_BODY()
public:
 ARelayHall();
 virtual void BeginPlay() override;
 int32 Aim(FVector Eye,FVector Direction) const;
 static FString Letter(int32 I){return FString(TEXT("ABCD")).Mid(I,1);}
 void Animate(const FString& Active,float Dt,bool bLost=false);
 bool HasBlenderHall() const { return bSectorReady; }
 void Reject(int32 I);
 void ClearFeedback() { AlertEnd=0; for(auto& Panel:Panels) Panel.FlashUntil=0; }
private:
 struct FPanel {
  UBoxComponent* Body=nullptr;
  USceneComponent* Lever=nullptr;
  UPointLightComponent* Lamp=nullptr;
  UPointLightComponent* NearLight=nullptr;
  UMaterialInstanceDynamic* Strip=nullptr;
  double FlashUntil=0;
  float Travel=0;
  int32 Mode=-1;
 };
 // Registered components belong to this actor. Each strip is held by its two meshes.
 FPanel Panels[4];
 bool BuildSector();
 void PrepareLighting();
 bool bSectorReady=false;
 USceneComponent* Fans[4]={};
 TArray<UPointLightComponent*> Emergency;
 TArray<UMaterialInstanceDynamic*> EmergencyMaterials;
 double AlertEnd=0;
 float Rotor=0, Alarm=0;
 UPROPERTY() TObjectPtr<UStaticMesh> Cube;
 UPROPERTY() TObjectPtr<UStaticMesh> Cylinder;
 UPROPERTY() TObjectPtr<UMaterialInterface> Finish;
 TMap<FString,UInstancedStaticMeshComponent*> Batches;
 UMaterialInstanceDynamic* Surface(FLinearColor Tint,float Glow=0);
 void Part(FVector Pos,FVector Size,FLinearColor Tint,FRotator Rot=FRotator::ZeroRotator,bool Round=false,float Glow=0);
 void Detail(USceneComponent* Parent,FVector Pos,FVector Size,UMaterialInterface* Material,FRotator Rot=FRotator::ZeroRotator,bool Round=false);
 UBoxComponent* Solid(FVector Pos,FVector Size);
 UPointLightComponent* Light(FVector Pos,FLinearColor Color,float Power,float Radius,bool Shadows=false);
 void Label(FVector Pos,float Yaw,const FString& Text,float Size);
 void Cabinet(int32 I);
};
