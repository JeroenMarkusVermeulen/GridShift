#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/Character.h"
#include "GameFramework/HUD.h"
#include "GridMode.generated.h"

class ARelayHall;

UCLASS()
class GRIDSHIFT_API AGridMode : public AGameModeBase {
 GENERATED_BODY()
public:
 AGridMode();
};

UCLASS()
class GRIDSHIFT_API AGridTech : public ACharacter {
 GENERATED_BODY()
public:
 AGridTech();
 virtual void BeginPlay() override;
 virtual void Tick(float DeltaSeconds) override;
 FString Prompt() const;
 FString ClockText() const;
 friend class AGridHUD;
private:
 UPROPERTY() TObjectPtr<ARelayHall> Hall;
 void Send(int32 Index);
 void ApplyState(const FString& Payload, int32 Index);
 void ResetPosition();
 bool Busy=false, Online=false, Solo=false, StartRequested=false, Muted=false;
 int32 Room=0, Rev=0, Faults=0, Focus=-1, Pending=-1;
 double NextRead=0, Until=0, Started=0, DurationMs=0, StepAt=0;
 FString Active, State, Notice, TargetStation, BaseURL;
};

UCLASS()
class GRIDSHIFT_API AGridHUD : public AHUD {
 GENERATED_BODY()
public:
 virtual void DrawHUD() override;
};
