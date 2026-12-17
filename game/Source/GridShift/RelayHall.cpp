#include "RelayHall.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"
#include "Misc/PackageName.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"

namespace {
 const FLinearColor Hull(.072f,.135f,.19f),Black(.012f,.02f,.03f),Edge(.21f,.31f,.37f);
 const FLinearColor Yellow(.99f,.54f,.018f),Copper(.8f,.14f,.02f),Ice(.35f,.83f,1);
 const FLinearColor Green(.015f,1,.26f),Red(1,.035f,.002f);
 const FRotator AlongY(0,0,90),AlongX(90,0,0);
 double Lane(int32 I){return (I-1.5)*230.;}
}

ARelayHall::ARelayHall(){
 RootComponent=CreateDefaultSubobject<USceneComponent>(TEXT("HallRoot"));
 static ConstructorHelpers::FObjectFinder<UStaticMesh> Box(TEXT("/Engine/BasicShapes/Cube.Cube"));
 static ConstructorHelpers::FObjectFinder<UStaticMesh> Tube(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
 Cube=Box.Object; Cylinder=Tube.Object;
}

UMaterialInstanceDynamic* ARelayHall::Surface(FLinearColor Tint,float Glow){
 auto* M=UMaterialInstanceDynamic::Create(Finish,this);
 M->SetVectorParameterValue(TEXT("Color"),Tint);
 M->SetScalarParameterValue(TEXT("Glow"),Glow);
 return M;
}

// Batch repeated steelwork by shape and finish. Only simple invisible boxes block the player.
void ARelayHall::Part(FVector Pos,FVector Size,FLinearColor Tint,FRotator Rot,bool Round,float Glow){
 const FString Key=Tint.ToString()+FString::Printf(TEXT("_%d_%.2f"),int(Round),Glow);
 auto*& B=Batches.FindOrAdd(Key);
 if(!B){
  B=NewObject<UInstancedStaticMeshComponent>(this);
  B->SetupAttachment(RootComponent);
  B->SetStaticMesh(Round?Cylinder:Cube);
  B->SetCollisionEnabled(ECollisionEnabled::NoCollision);
  B->SetCanEverAffectNavigation(false);
  B->SetMaterial(0,Surface(Tint,Glow));
  B->SetCastShadow(Glow==0);
  B->RegisterComponent();
 }
 B->AddInstance(FTransform(Rot,Pos,Size/100.));
}
void ARelayHall::Detail(USceneComponent* Parent,FVector Pos,FVector Size,UMaterialInterface* Material,FRotator Rot,bool Round){
 auto* Mesh=NewObject<UStaticMeshComponent>(this);
 Mesh->SetupAttachment(Parent);
 Mesh->SetStaticMesh(Round?Cylinder:Cube);
 Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
 Mesh->SetRelativeTransform(FTransform(Rot,Pos,Size/100.));
 Mesh->SetMaterial(0,Material);
 Mesh->RegisterComponent();
}
UBoxComponent* ARelayHall::Solid(FVector Pos,FVector Size){
 auto* B=NewObject<UBoxComponent>(this);
 B->SetupAttachment(RootComponent);
 B->SetRelativeLocation(Pos);
 B->InitBoxExtent(Size*.5);
 B->SetCollisionProfileName(TEXT("BlockAll"));
 B->SetGenerateOverlapEvents(false);
 B->SetCanEverAffectNavigation(false);
 B->RegisterComponent();
 return B;
}
UPointLightComponent* ARelayHall::Light(FVector Pos,FLinearColor Color,float Power,float Radius,bool Shadows){
 auto* L=NewObject<UPointLightComponent>(this);
 L->SetupAttachment(RootComponent);
 L->SetRelativeLocation(Pos);
 L->SetLightColor(Color);
 L->SetIntensity(Power);
 L->SetAttenuationRadius(Radius);
 L->SetSourceRadius(12);
 L->SetCastShadows(Shadows);
 L->RegisterComponent();
 return L;
}
void ARelayHall::Label(FVector Pos,float Yaw,const FString& Text,float Size){
 auto* T=NewObject<UTextRenderComponent>(this);
 T->SetupAttachment(RootComponent);
 T->SetRelativeLocation(Pos);
 T->SetRelativeRotation(FRotator(0,Yaw,0));
 T->SetHorizontalAlignment(EHTA_Center);
 T->SetVerticalAlignment(EVRTA_TextCenter);
 T->SetWorldSize(Size);
 T->SetText(FText::FromString(Text));
 T->SetTextRenderColor(FColor(224,238,238));
 T->SetCollisionEnabled(ECollisionEnabled::NoCollision);
 T->RegisterComponent();
}
void ARelayHall::BeginPlay(){
 Super::BeginPlay();
 if (FPackageName::DoesPackageExist(TEXT("/Game/Grid/M_Sector07")))
  Finish=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Grid/M_Sector07.M_Sector07"));
 if(!Finish && FPackageName::DoesPackageExist(TEXT("/Game/Grid/M_Steel")))
  Finish=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Grid/M_Steel.M_Steel"));
 if(!Finish) Finish=LoadObject<UMaterialInterface>(nullptr,TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
 if(!Finish) Finish=Cube->GetMaterial(0);
 if (BuildSector()) {
  bSectorReady=true;
  PrepareLighting();
  Animate(TEXT(""),0);
  return;
 }
 UE_LOG(LogTemp,Error,TEXT("GridShift: Hall.gsmesh missing or invalid. Loading prototype."));
 // Original test geometry is available only as a recovery path.
 Solid({0,0,-12},{1600,1600,24});
 Part({0,0,-10},{1600,1600,18},Black);
 for(int X=-750;X<=750;X+=100) for(int Y=-750;Y<=750;Y+=100)
  Part(FVector(X,Y,-1),{99,99,2},(X+Y)%200?Hull:Hull*.83f);
 Part({0,0,510},{1620,1620,20},Black);
 for(int S : {-1,1}){
  auto Wall=[&](FVector P,FVector D){Solid(P,D); Part(P,D,Hull);};
  Wall(FVector(S*810,0,250),{20,1640,500});
  Wall(FVector(0,S*810,250),{1600,20,500});
  for(int N=-700;N<=700;N+=200){
   Part(FVector(N,789*S,250),{22,22,500},Edge);
   Part(FVector(789*S,N,250),{22,22,500},Edge);
   Part(FVector(N,S*755,56),{7,7,112},Yellow,FRotator::ZeroRotator,true);
   Part(FVector(N,S*755,6),{14,14,12},Black);
  }
  Solid(FVector(0,S*777,60),{1600,56,120});
  for(int Z : {54,110}) Part(FVector(0,S*755,Z),{6,6,1500},Yellow,AlongX,true);
  for(int Z : {230,280,330}){
   Part(FVector(0,S*745,Z),{37,37,1600},Z==280?Copper:Edge,AlongX,true);
   for(int X=-720;X<=720;X+=180) Part(FVector(X,S*745,Z),{44,44,12},Black,AlongX,true);
  }
  for(int X : {-175,175}){
   Part(FVector(X,S*325,.3),{6,650,.55},Yellow);
   Part(FVector(X+S*60,S*325,.3),{39,650,.5},Black);
   for(int Y=5;Y<650;Y+=6) Part(FVector(X+S*60,Y*S,.75),{38,2,.75},Edge);
  }
  Part(FVector(0,S*650,.3),{356,6,.55},Yellow);
  for(int Y : {-525,525}){
   Part(FVector(S*745,Y,229),{40,40,458},Edge,FRotator::ZeroRotator,true);
   Solid(FVector(S*745,Y,229),{46,46,458});
   for(int Z=24;Z<450;Z+=95) Part(FVector(S*745,Y,Z),{49,49,10},Black,FRotator::ZeroRotator,true);
  }
  // Blast doors and illuminated lintels on both end walls.
  Part(FVector(S*779,0,150),{24,360,300},Black);
  for(int D : {-1,1}) Part(FVector(S*763,D*80,140),{12,156,280},Edge);
  Part(FVector(S*765,0,310),{8,210,6},Ice,FRotator::ZeroRotator,false,6);
  Label(FVector(S*754,0,204),S==1?180:0,S==1?TEXT("SECTOR  07"):TEXT("GRIDSHIFT"),38);
  Solid(FVector(S*780,0,155),{52,360,310});
  Light(FVector(S*636,0,260),Ice,480,500);
 }
 for(int X=-600;X<=600;X+=300){
  Part(FVector(X,0,480),{24,1600,40},Edge);
  for(int Y : {-460,0,460}){
   Part(FVector(X,Y,439),{48,146,12},Black);
   Part(FVector(X,Y,431),{38,134,5},Ice,FRotator::ZeroRotator,false,9);
   for(int J=-60;J<=60;J+=20) Part(FVector(X,Y+J,427),{45,2,3},Edge);
  }
 }
 for(int X : {-85,-53,53,85}){
  Part(FVector(X,0,365),{16,16,1600},Copper,AlongY,true);
  for(int Y=-750;Y<800;Y+=150) Part(FVector(X,Y,365),{20,20,8},Edge,AlongY,true);
 }
 for(int Y : {-405,0,405}){
  Light(FVector(-290,Y,356),FLinearColor(.68f,.88f,1),1550,740,true);
  Light(FVector(305,Y,360),Ice,1250,720);
 }
 for(int I=0;I<4;I++) Cabinet(I);
}

void ARelayHall::Cabinet(int32 I){
 auto& P=Panels[I];
 const double Y=Lane(I);
 auto At=[Y](double X,double Offset,double Z){return FVector(X,Y+Offset,Z);};
 P.Body=Solid(At(0,0,124),{104,126,248});
 Part(At(0,0,7),{105,130,14},Black);
 Part(At(0,0,128),{90,120,232},Hull);
 Part(At(0,0,246),{96,126,7},Edge);
 Part(At(-46,0,127),{4,111,218},Black);
 Part(At(-49,0,127),{3,107,213},Hull);
 Label(At(-51,0,190),180,Letter(I),66);
 Label(At(46,0,190),0,Letter(I),45);
 Label(At(46,0,144),0,TEXT("SERVICE"),14);
 P.Strip=Surface(Black);
 for(int S : {-1,1}){
  Part(At(0,59*S,126),{96,6,230},Edge);
  Part(At(-52,S*52,128),{5,6,204},Black);
  Detail(RootComponent,At(-55,52*S,128),{2,3,200},P.Strip);
  Part(At(0,S*62,134),{72,2,182},Black);
  for(int Z=62;Z<=208;Z+=10) Part(At(0,S*63,Z),{64,2,4},Hull);
  for(int Z : {26,87,152,229}) Part(At(-53,S*44,Z),{3,3,3},Edge,AlongX,true);
  for(int Z : {50,135,210}) Part(At(48,S*43,Z),{6,6,24},Edge,FRotator::ZeroRotator,true);
  Part(At(S*18,0,304),{12,12,112},Copper,FRotator::ZeroRotator,true);
  for(int Z : {255,344}) Part(At(S*18,0,Z),{18,18,14},Black,FRotator::ZeroRotator,true);
 }
 for(int Z=35;Z<=61;Z+=6){
  Part(At(-52,0,Z),{3,70,3},Black);
  Part(At(46,0,Z),{3,70,3},Edge);
 }
 Part(At(-53,0,114),{6,55,72},Yellow);
 for(int S : {-1,1}) for(int J=-20;J<=20;J+=10)
  Part(At(-56.3,J,114+31*S),{1,5,10},Black,FRotator(0,0,30));
 Part(At(-57,0,114),{7,46,53},Black);
 Part(At(-63,0,114),{18,18,39},Edge,AlongY,true);
 P.Lever=NewObject<USceneComponent>(this);
 P.Lever->SetupAttachment(RootComponent);
 P.Lever->SetRelativeLocation(At(-64,0,114));
 P.Lever->RegisterComponent();
 for(int S : {-1,1}) Detail(P.Lever, FVector(-15,S*10,0),{31,5,6},Surface(Edge));
 Detail(P.Lever,{-30,0,0},{9,9,38},Surface(Yellow),AlongY,true);
 P.Lamp=Light(At(-84,0,112),Green,0,245);
}

int32 ARelayHall::Aim(FVector Eye,FVector Direction) const{
 FHitResult Hit;
 FCollisionQueryParams Query;
 if(auto* Player=GetWorld()->GetFirstPlayerController()){
  if (const APawn* Pawn = Player->GetPawn()) Query.AddIgnoredActor(Pawn);
 }
 if(!GetWorld()->LineTraceSingleByChannel(Hit,Eye,Eye+Direction*205,ECC_Visibility,Query)) return -1;
 for(int32 I=0;I<4;I++){
  if(Hit.GetComponent()!=Panels[I].Body || Hit.ImpactNormal.X>-.9) continue;
  const FVector Handle=Panels[I].Lever->GetComponentTransform().TransformPosition(FVector(-32,0,0));
  const double T=FVector::DotProduct(Handle-Eye,Direction);
  if(T>0 && FVector::Dist(Eye+Direction*T,Handle)<24) return I;
  if(FMath::Abs(Hit.ImpactPoint.Y-Lane(I))<35 && FMath::Abs(Hit.ImpactPoint.Z-114)<52) return I;
 }
 return -1;
}

void ARelayHall::Reject(int32 I){Panels[I].FlashUntil=FPlatformTime::Seconds()+.65;AlertEnd=FPlatformTime::Seconds()+1.25;}
void ARelayHall::Animate(const FString& Active,float Dt,bool bLost){
 if (bSectorReady) {
  Rotor=FMath::Fmod(Rotor + Dt*(bLost?14.f:65.f+18.f*Active.Len()),360.f);
  for(int32 I=0;I<4;I++) Fans[I]->SetRelativeRotation(FRotator(0,0,(I%2?-1:1)*Rotor));
  const double Clock=FPlatformTime::Seconds();
  const float TargetAlarm=(bLost||Clock<AlertEnd)? .84f+.16f*FMath::Sin(float(FMath::Fmod(Clock,10.0))*6.283185f):0.f;
  const float Next=FMath::FInterpConstantTo(Alarm,TargetAlarm,Dt,4.0f);
  if (!FMath::IsNearlyEqual(Alarm,Next)) {
   Alarm=Next;
   for (auto* L:Emergency) {
    L->SetLightColor(FMath::Lerp(FLinearColor(.32f,.68f,1.f), FLinearColor(1.f,.028f,.005f),Alarm));
   }
   for (auto* M:EmergencyMaterials) {
    M->SetVectorParameterValue(TEXT("Color"),FMath::Lerp(FLinearColor(.27f,.76f,1.f),FLinearColor(1.f,.026f,.003f),Alarm));
   }
  }
 }
 for(int32 I=0;I<4;I++){
  auto& P=Panels[I];
  if(!P.Lever) continue;
  const bool On=Active.Contains(Letter(I));
  const int32 Mode=On?1:(FPlatformTime::Seconds()<P.FlashUntil?2:0);
  if(Mode!=P.Mode){
   P.Mode=Mode;
   const FLinearColor C=Mode==1?Green:Mode==2?Red:FLinearColor(.024f,.047f,.05f);
   P.Strip->SetVectorParameterValue(TEXT("Color"),C);
   P.Strip->SetScalarParameterValue(TEXT("Glow"),Mode?8.f:0.f);
   P.Lamp->SetLightColor(C);
   P.Lamp->SetIntensity(Mode?(bSectorReady?2.45f:105.f):0.f);
   if (P.NearLight) {
    P.NearLight->SetLightColor(C);
    P.NearLight->SetIntensity(Mode?2.8f:0.f);
   }
  }
  P.Travel=FMath::FInterpConstantTo(P.Travel,On?1.f:Mode==2?.4f:0.f,Dt,3.8f);
  P.Lever->SetRelativeRotation(FRotator(63.f-126.f*P.Travel,0,0));
 }
}
