#include "GridMode.h"
#include "RelayHall.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HttpModule.h"
#include "Interfaces/IHttpRequest.h"
#include "Interfaces/IHttpResponse.h"
#include "Serialization/JsonSerializer.h"
#include "Modules/ModuleManager.h"
#include "InputCoreTypes.h"
#include "Components/SpotLightComponent.h"
#include "Components/AudioComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Sound/SoundWaveProcedural.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

namespace GridAudio {
 enum class ECue { Step, Relay, Reject, Start, Win, Loss };
 static void Play(UObject* Context,ECue Cue,bool Muted) {
  if(Muted || !GEngine || !FApp::CanEverRender()) return;
  constexpr int32 Rate=24000;
  const bool Step=Cue==ECue::Step, Finale=Cue==ECue::Win||Cue==ECue::Loss;
  const float Length=Step?.135f:(Finale?1.12f:.43f);
  TArray<int16> Samples; Samples.SetNumUninitialized(FMath::RoundToInt(Length*Rate));
  FRandomStream Noise(171+int32(Cue));
  float Filtered=0;
  for(int32 I=0;I<Samples.Num();I++) {
   const float T=float(I)/Rate;
   Filtered=.66f*Filtered+.34f*(Noise.FRand()*2-1);
   const float Strike=FMath::Exp(-38*T)*(.72f*Filtered+.32f*FMath::Sin(2*PI*(Step?83.f:132.f)*T));
   float V=Strike;
   if(Cue==ECue::Relay || Cue==ECue::Start || Cue==ECue::Win) {
    constexpr float Chord[]={392,493.88f,587.33f,783.99f};
    const int32 Notes=Finale?4:2;
    for(int32 K=0;K<Notes;K++){
     const float U=T-.025f-K*(Finale?.145f:.082f);
     if(U>0) V+=.28f*FMath::Sin(2*PI*Chord[K]*(Cue==ECue::Relay?.75f:1)*U)*FMath::Exp(-(Finale?5:12)*U)*FMath::Min(1.f,U*150);
    }
   } else if(Cue==ECue::Reject || Cue==ECue::Loss) {
    V+=.17f*(FMath::Sin(2*PI*(202-47*T)*T)+FMath::Sin(2*PI*(150-34*T)*T))*FMath::Exp(-2*T);
   }
   Samples[I]=int16(FMath::Clamp(V,-1.f,1.f)*31000*FMath::Min(1.f,(Length-T)*42));
  }
  USoundWaveProcedural* Wave=NewObject<USoundWaveProcedural>();
  Wave->SetSampleRate(Rate); Wave->NumChannels=1; Wave->Duration=Length;
  Wave->QueueAudio(reinterpret_cast<const uint8*>(Samples.GetData()),Samples.Num()*sizeof(int16));
  if(auto* Audio=UGameplayStatics::SpawnSound2D(Context,Wave,Step?.32f:.76f))
   Audio->FadeOut(Length,0.f);
 }
}


IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, GridShift, "GridShift");

AGridMode::AGridMode(){
 HUDClass=AGridHUD::StaticClass();
 DefaultPawnClass=AGridTech::StaticClass();
}

AGridTech::AGridTech(){
 PrimaryActorTick.bCanEverTick=true;
 GetCapsuleComponent()->InitCapsuleSize(30,88);
 GetCharacterMovement()->MaxStepHeight=20;
 bUseControllerRotationYaw=true;
 auto* Eye=CreateDefaultSubobject<UCameraComponent>(TEXT("Eyes"));
 Eye->SetupAttachment(GetCapsuleComponent());
 Eye->SetRelativeLocation(FVector(0,0,72));
 Eye->bUsePawnControlRotation=true;
 Eye->FieldOfView=87;
 auto* Torch=CreateDefaultSubobject<USpotLightComponent>(TEXT("InspectionLamp"));
 Torch->SetupAttachment(Eye);
 Torch->SetRelativeLocation(FVector(10,8,-8));
 Torch->SetIntensityUnits(ELightUnits::Candelas);
 Torch->SetIntensity(11.f);
 Torch->SetLightColor(FLinearColor(.79f,.91f,1.f));
 Torch->SetInnerConeAngle(13); Torch->SetOuterConeAngle(32);
 Torch->SetAttenuationRadius(530.f);
 Torch->SetCastShadows(true);
 Torch->SetVisibility(false);
 auto& PP=Eye->PostProcessSettings;
 PP.bOverride_AutoExposureMethod=true;
 PP.AutoExposureMethod=AEM_Manual;
 PP.bOverride_AutoExposureApplyPhysicalCameraExposure=true;
 PP.AutoExposureApplyPhysicalCameraExposure=false;
 PP.bOverride_AutoExposureBias=true;
 PP.AutoExposureBias=0;
 PP.bOverride_BloomIntensity=true;
 PP.BloomIntensity=.65f;
 PP.bOverride_VignetteIntensity=true;
 PP.VignetteIntensity=.31f;
 PP.bOverride_AmbientOcclusionIntensity=true;
 PP.AmbientOcclusionIntensity=1.15f;
 PP.bOverride_MotionBlurAmount=true;
 PP.MotionBlurAmount=0;
}

void AGridTech::ResetPosition(){
 GetCharacterMovement()->StopMovementImmediately();
 SetActorLocationAndRotation(FVector(-590,0,91),FRotator::ZeroRotator,false,nullptr,ETeleportType::TeleportPhysics);
 if(Controller) Controller->SetControlRotation(FRotator(-2,0,0));
}

void AGridTech::BeginPlay(){
 Super::BeginPlay();
 int32 Port=8741;
 FParse::Value(FCommandLine::Get(),TEXT("GridPort="),Port);
 BaseURL=FString::Printf(TEXT("http://127.0.0.1:%d/api/"),FMath::Clamp(Port,1024,65535));
 Hall=GetWorld()->SpawnActor<ARelayHall>();
 UE_LOG(LogTemp,Display,TEXT("GridShift: player spawned, API %s"),*BaseURL);
 ResetPosition();
 if(auto* PC=Cast<APlayerController>(Controller)){
  PC->SetInputMode(FInputModeGameOnly());
  PC->bShowMouseCursor=false;
 }
}

void AGridTech::Tick(float Dt){
 Super::Tick(Dt);
 auto* PC=Cast<APlayerController>(Controller);
 if(!PC || !IsValid(Hall)) return;
 if(PC->WasInputKeyJustPressed(EKeys::Escape) && GetWorld()->WorldType==EWorldType::Game){
  UKismetSystemLibrary::QuitGame(this,PC,EQuitPreference::Quit,false);
  return;
 }
 if(PC->WasInputKeyJustPressed(EKeys::F)){
  if(auto* Torch=FindComponentByClass<USpotLightComponent>()) Torch->SetVisibility(!Torch->IsVisible());
 }
 if(PC->WasInputKeyJustPressed(EKeys::M)) Muted=!Muted;
 if(PC->WasInputKeyJustPressed(EKeys::Enter) && Online && State!=TEXT("live")) StartRequested=true;
 if(PC->WasInputKeyJustPressed(EKeys::R) || GetActorLocation().Z < -120) ResetPosition();
 float DX=0,DY=0;
 PC->GetInputMouseDelta(DX,DY);
 FRotator Look=PC->GetControlRotation().GetNormalized();
 Look.Yaw+=DX*.14f+Dt*95*(int(PC->IsInputKeyDown(EKeys::Right))-int(PC->IsInputKeyDown(EKeys::Left)));
 Look.Pitch=FMath::Clamp(Look.Pitch+DY*.14+Dt*69*(int(PC->IsInputKeyDown(EKeys::Up))-int(PC->IsInputKeyDown(EKeys::Down))),-80.,80.);
 PC->SetControlRotation(Look);
 const FVector Forward=FRotator(0,Look.Yaw,0).Vector();
 GetCharacterMovement()->MaxWalkSpeed=PC->IsInputKeyDown(EKeys::LeftShift)?465.f:255.f;
 AddMovementInput(Forward,int(PC->IsInputKeyDown(EKeys::W))-int(PC->IsInputKeyDown(EKeys::S)));
 AddMovementInput(FVector::CrossProduct(FVector::UpVector,Forward),
                  int(PC->IsInputKeyDown(EKeys::D))-int(PC->IsInputKeyDown(EKeys::A)));
 Focus=Hall->Aim(GetActorLocation()+FVector(0,0,72),Look.Vector());
 const double Now=FPlatformTime::Seconds();
 if(Online && State==TEXT("live") && Focus>=0 && !Active.Contains(ARelayHall::Letter(Focus))
    && (PC->WasInputKeyJustPressed(EKeys::E)||PC->WasInputKeyJustPressed(EKeys::LeftMouseButton))){
  Pending=Focus;
 }
 if(Pending!=Focus || !Online || State!=TEXT("live")) Pending=-1;
 if(Now>StepAt && GetVelocity().Size2D()>68 && GetCharacterMovement()->IsMovingOnGround()){
  StepAt=Now+(GetVelocity().Size2D()>300?.28:.44);
  GridAudio::Play(this,GridAudio::ECue::Step,Muted);
 }
 if(!Busy && StartRequested) {
  StartRequested=false;
  if(Online && State!=TEXT("live")) Send(-2);
 } else if(!Busy && Pending>=0){
  const int32 Index=Pending;
  Pending=-1;
  if(!Active.Contains(ARelayHall::Letter(Index))) Send(Index);
 } else if(!Busy && Now>=NextRead) Send(-1);
 Hall->Animate(Active,Dt,State==TEXT("lost"));
}

void AGridTech::Send(int32 Index){
 Busy=true;
 auto Req=FHttpModule::Get().CreateRequest();
 const bool Write=Index>=0;
 const bool StartSolo=Index==-2;
 Req->SetURL(BaseURL+(StartSolo?TEXT("start?solo=true"):Write?TEXT("switch"):TEXT("field")));
 Req->SetVerb((Write||StartSolo)?TEXT("POST"):TEXT("GET"));
 Req->SetTimeout(3.f);
 if(Write){
  Req->SetHeader(TEXT("Content-Type"),TEXT("application/json"));
  Req->SetContentAsString(FString::Printf(TEXT("{\"room\":%d,\"rev\":%d,\"node\":\"%s\"}"),Room,Rev,*ARelayHall::Letter(Index)));
 }
 Req->OnProcessRequestComplete().BindWeakLambda(this,[this,Index](FHttpRequestPtr, FHttpResponsePtr R, bool Ok){
  Busy=false;
  NextRead=FPlatformTime::Seconds()+.32;
  if(!Ok || !R.IsValid()){Online=false;return;}
  if(R->GetResponseCode()!=(Index==-2?201:200)){
   Notice=TEXT("Actie geweigerd. Stand vernieuwen...");
   Until=FPlatformTime::Seconds()+1.5;
   NextRead=0;
   return;
  }
  ApplyState(R->GetContentAsString(),Index);
 });
 if(!Req->ProcessRequest()){Busy=false; Online=false; NextRead=FPlatformTime::Seconds()+1;}
}

void AGridTech::ApplyState(const FString& Payload,int32 Index){
 TSharedPtr<FJsonObject> J;
 auto Reader=TJsonReaderFactory<>::Create(Payload);
 if(!FJsonSerializer::Deserialize(Reader,J)||!J.IsValid()) return;
 int32 Id,Version,Errors;
 FString On,Status;
 if(!J->TryGetNumberField(TEXT("room"),Id)||!J->TryGetNumberField(TEXT("rev"),Version)
    ||!J->TryGetNumberField(TEXT("faults"),Errors)||!J->TryGetStringField(TEXT("active"),On)
    ||!J->TryGetStringField(TEXT("status"),Status)) return;
 if(Id!=Room || Rev!=Version) Pending=-1;
 if(Id!=Room) {
  Until=0;
  if(Status==TEXT("live")){
   ResetPosition();
   GridAudio::Play(this,GridAudio::ECue::Start,Muted);
  }
  if(IsValid(Hall)) Hall->ClearFeedback();
 }
 Solo=false; Started=DurationMs=0;TargetStation.Empty();
 J->TryGetBoolField(TEXT("solo"),Solo);
 J->TryGetStringField(TEXT("target"),TargetStation);
 J->TryGetNumberField(TEXT("started"),Started);
 J->TryGetNumberField(TEXT("duration"),DurationMs);
 if(Status!=State && (Status==TEXT("won")||Status==TEXT("lost"))){
  GridAudio::Play(this,Status==TEXT("won")?GridAudio::ECue::Win:GridAudio::ECue::Loss,Muted);
 }
 if(Id!=Room||Version!=Rev) UE_LOG(LogTemp,Display,TEXT("GridShift: round %d rev %d %s, %d active, %d faults"),Id,Version,*Status,On.Len(),Errors);
 if(Index>=0){
  const bool Wrong=Errors>Faults;
  Notice=Wrong?TEXT("Verkeerde volgorde!"):TEXT("Station ")+ARelayHall::Letter(Index)+TEXT(" ingeschakeld");
  if(Wrong && IsValid(Hall)) Hall->Reject(Index);
  if(Status==TEXT("live")) GridAudio::Play(this,Wrong?GridAudio::ECue::Reject:GridAudio::ECue::Relay,Muted);
  Until=FPlatformTime::Seconds()+1.6;
 }
 Room=Id; Rev=Version; Faults=Errors; Active=On; State=Status; Online=true;
}

FString AGridTech::Prompt() const{
 if(!Online) return TEXT("Verbinding maken met de meldkamer...");
 if(State==TEXT("won")) return TEXT("Stroom hersteld");
 if(State==TEXT("lost")) return TEXT("Net uitgevallen");
 if(State!=TEXT("live")) return TEXT("Herstel de stroom in sector 07");
 if(Focus<0) return TEXT("Loop naar de voorkant van een kast en richt op de hendel");
 const FString N=ARelayHall::Letter(Focus);
 return Active.Contains(N)?TEXT("Station ")+N+TEXT(" is actief"):TEXT("[ E ]    Station ")+N+TEXT(" inschakelen");
}

FString AGridTech::ClockText() const{
 const FDateTime Now=FDateTime::UtcNow();
 const double Ms=State==TEXT("live")&&Started>0?Now.ToUnixTimestamp()*1000.+Now.GetMillisecond()-Started:DurationMs;
 const int32 T=int32(FMath::Clamp(Ms/1000.,0.,359999.));
 return FString::Printf(TEXT("%02d:%02d"),T/60,T%60);
}

void AGridHUD::DrawHUD(){
 Super::DrawHUD();
 auto* Tech=Cast<AGridTech>(GetOwningPawn());
 if(!Tech || !Canvas || !GEngine || Canvas->SizeY<1 || Canvas->SizeX<1) return;
 const float K=FMath::Min(Canvas->SizeX/1280.f,Canvas->SizeY/720.f);
 const float W=Canvas->SizeX/K,H=Canvas->SizeY/K,C=W*.5f;
 const FLinearColor Mint(.13f,1,.60f),Ink(.003f,.009f,.019f,.88f),White(.92f,.98f,1),
                    MutedText(.52f,.67f,.75f),Red(1,.17f,.072f),Gold(1,.64f,.085f);
 const bool Live=Tech->State==TEXT("live"), Lost=Tech->State==TEXT("lost"),Won=Tech->State==TEXT("won");
 const bool Notice=FPlatformTime::Seconds()<Tech->Until;
 auto Box=[&](float X,float Y,float Width,float Height,FLinearColor Color){
  DrawRect(Color,X*K,Y*K,Width*K,Height*K);
 };
 auto Label=[&](const FString& S,float X,float Y,float Ht,FLinearColor Tint,float Anchor=0.f,float MaxWidth=600.f) {
  float TW=0,TH=0;
  auto* Face=GEngine->GetMediumFont();
  GetTextSize(S,TW,TH,Face,1);
  const float Scale=K*FMath::Min(Ht/FMath::Max(TH,1.f),MaxWidth/FMath::Max(TW,1.f));
  DrawText(S,Tint,X*K-TW*Scale*Anchor,Y*K-TH*Scale*.5f,Face,Scale);
 };
 Box(26,24,276,65,Ink);
 Box(26,24,4,65,Tech->Online?Mint:Gold);
 Label(TEXT("GRIDSHIFT    /    07"),45,45,21,White);
 Label(!Tech->Online?TEXT("VERBINDING ZOEKEN"):Tech->Room==0?TEXT("SCHAKELHAL   /   GEREED"):
       FString::Printf(TEXT("%s    /    RONDE %02d    /    %s"),Tech->Solo?TEXT("SOLO"):TEXT("TEAM"),Tech->Room,*Tech->ClockText()),45,70,15,MutedText,0,246);
 Box(W-296,24,270,65,Ink);
 for(int32 I=0;I<4;I++){
  const FString Station=ARelayHall::Letter(I);
  const bool On=Tech->Active.Contains(Station);
  const float X=W-282+35*I;
  Box(X,40,29,32,On?Mint:FLinearColor(.033f,.067f,.09f));
  Label(Station,X+14.5f,56,19,On?Ink:White,.5f);
 }
 Label(TEXT("FOUTEN"),W-123,44,14,MutedText);
 for(int32 I=0;I<3;I++) Box(W-123+I*28,62,23,6,I<Tech->Faults?Red:FLinearColor(.12f,.18f,.21f));

 if (IsValid(Tech->Hall) && !Tech->Hall->HasBlenderHall()) {
  Box(C-215,25,430,30,Ink);
  Label(TEXT("Model ontbreekt    /    Controleer Sector07"),C,40,16,Gold,.5f);
 }
 if(!Tech->Online || !Live){
  const FLinearColor Accent=Lost?Red:Tech->Online?Mint:Gold;
  Box(C-309,H-182,618,112,Ink);Box(C-309,H-182,618,3,Accent);
  Label(Tech->Prompt(),C,H-150,29,Accent,.5f,582);
  const FString Stats=FString::Printf(TEXT("%d van 4 aan     /     %d fouten     /     %s"),Tech->Active.Len(),Tech->Faults,*Tech->ClockText());
  Label(!Tech->Online?TEXT("Controleer of de lokale server draait."):Lost||Won?Stats:TEXT("Zet de vier stations in de juiste volgorde aan. Drie fouten en het net valt uit."),C,H-119,17,White,.5f,572);
  Label(Tech->Online?TEXT("ENTER   Solo starten       /       Samen spelen? Start via de meldkamer."):TEXT("De verbinding wordt automatisch hersteld."),C,H-90,17,MutedText,.5f,576);
 } else {
  const bool InReach=Tech->Focus>=0;
  Box(C-9,H*.5f-1,18,2,Ink);Box(C-1,H*.5f-9,2,18,Ink);
  Box(C-2,H*.5f-2,4,4,InReach?Mint:White);
  if(InReach){
   Box(C-12,H*.5f-5,2,10,Mint);Box(C+10,H*.5f-5,2,10,Mint);
  }
  Box(C-263,H-144,526,75,Ink);
  const FString Brief=Tech->Solo?TEXT("VOLGENDE STATION    /    ")+Tech->TargetStation:TEXT("VOLG DE MELDKAMER");
  Label(Notice?Tech->Notice:Brief,C,H-123,16,Notice&&Tech->Notice.StartsWith(TEXT("Verkeerde"))?Red:Mint,.5f,502);
  Label(Tech->Prompt(),C,H-92,21,InReach?Gold:White,.5f,502);
 }
 Box(C-401,H-52,802,30,Ink);
 Label(Tech->Muted?TEXT("WASD   Lopen     Shift   Rennen     F   Lamp     R   Ingang     M   Geluid aan     Esc   Stop"):
       TEXT("WASD   Lopen     Shift   Rennen     F   Lamp     R   Ingang     M   Geluid uit     Esc   Stop"),C,H-37,16,MutedText,.5f,772);
}
