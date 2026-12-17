#include "RelayHall.h"
#include "ProceduralMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "Misc/Compression.h"
#include "Misc/Crc.h"
#include "Misc/Paths.h"

namespace GridSector
{
 // The binary is produced by tools/export_sector07.py. The axis swap there also
 // changes Blender's counterclockwise winding to Unreal's clockwise winding.
 struct FVertex {
  float X,Y,Z;
  int8 Nx,Ny,Nz;
  uint8 Shade;
  int16 U,V;
 };
 static_assert(sizeof(FVertex)==20);
 struct FHeader {uint32 Part,Material,Vertices,Indices;};
 struct FFinish {float R,G,B,Metal,Rough,Glow;};
 constexpr FFinish Palette[]={
  {0,0,0,0,0,0},
  {.055f,.106f,.151f,.56f,.39f,0}, {.053f,.088f,.10f,.5f,.39f,0},
  {.27f,.34f,.38f,.71f,.29f,0}, {.016f,.032f,.047f,.55f,.37f,0},
  {.008f,.012f,.018f,.04f,.69f,0}, {.56f,.25f,.065f,.73f,.31f,0},
  {1,.45f,.008f,.34f,.33f,0}, {.89f,.082f,.009f,.18f,.38f,0},
  {.87f,.88f,.79f,.12f,.47f,.08f}, {.44f,.50f,.53f,.78f,.24f,0},
  {.061f,.09f,.12f,.49f,.31f,0}, {.072f,.095f,.126f,.17f,.72f,0},
  {.54f,.018f,.012f,.32f,.38f,0}, {1,.94f,.8f,.08f,.41f,.75f},
  {.27f,.76f,1,0,.24f,9}, {0,0,0,0,0,0},
  {1,.062f,.006f,.1f,.35f,5}, {1,.49f,.14f,.12f,.28f,5},
  {.028f,.062f,.068f,.35f,.18f,0}, {.007f,.01f,.014f,0,.76f,0},
  {.013f,.52f,.59f,.24f,.39f,.16f}, {.13f,.46f,.81f,0,.44f,2}
 };
 constexpr const TCHAR* PartNames[]={
  TEXT("Deck"),TEXT("Bulkheads"),TEXT("Overhead"),TEXT("West"),TEXT("East"),TEXT("North"),TEXT("South"),TEXT("Fixtures"),
  TEXT("Station_A"),TEXT("Station_B"),TEXT("Station_C"),TEXT("Station_D"),
  TEXT("Lever_A"),TEXT("Lever_B"),TEXT("Lever_C"),TEXT("Lever_D"),
  TEXT("Rotor_NW"),TEXT("Rotor_NE"),TEXT("Rotor_SW"),TEXT("Rotor_SE")
 };
 static uint32 Number(const uint8* Data) {
  uint32 V; FMemory::Memcpy(&V,Data,4); return V;
 }
 // Validate all ranges and indices before adding components to the actor.
 static bool Read(TArray<uint8>& Raw) {
  TArray<uint8> Encoded;
  const FString Path=FPaths::ProjectContentDir()/TEXT("Sector07/Hall.gsmesh");
  if(!FFileHelper::LoadFileToArray(Encoded,*Path) || Encoded.Num()<13 ||
     FMemory::Memcmp(Encoded.GetData(),"GS07",4)!=0) return false;
  const uint32 Num=Number(Encoded.GetData()+4);
  if(Num<248 || Num>128u*1024u*1024u) return false;
  Raw.SetNumUninitialized(Num);
  if(!FCompression::UncompressMemory(NAME_Zlib,Raw.GetData(),Num,Encoded.GetData()+12,Encoded.Num()-12)) return false;
  if(FCrc::MemCrc32(Raw.GetData(),Raw.Num())!=Number(Encoded.GetData()+8)) return false;
  const uint32 Count=Number(Raw.GetData());
  if(Count<20 || Count>500 || Number(Raw.GetData()+4)!=20) return false;
  uint32 PartMask=0,SignalMask=0;
  int64 Cursor=248;
  for(uint32 I=0;I<Count;I++){
   if(Cursor+sizeof(FHeader)>Num) return false;
   FHeader H;
   FMemory::Memcpy(&H,Raw.GetData()+Cursor,sizeof(H));
   Cursor+=sizeof(H);
   if(H.Part>=20 || !H.Material || H.Material==23 || H.Material>27 ||
      !H.Vertices || !H.Indices || H.Indices%3 || H.Vertices>2000000 || H.Indices>4000000) return false;
   if(H.Material>=24){
    if(H.Part!=H.Material-16) return false;
    SignalMask |= 1u<<(H.Material-24);
   }
   PartMask|=1u<<H.Part;
   Cursor+=H.Vertices*sizeof(FVertex);
   if(Cursor+H.Indices*4>Num) return false;
   for(uint32 J=0;J<H.Indices;J++,Cursor+=4)
    if(Number(Raw.GetData()+Cursor)>=H.Vertices) return false;
  }
  return Cursor==Num && PartMask==0xFFFFF && SignalMask==15;
 }
}

bool ARelayHall::BuildSector(){
 using namespace GridSector;
 TArray<uint8> Data;
 if(!Read(Data)) return false;
 const uint32 Count=Number(Data.GetData());
 UProceduralMeshComponent* Sections[20]={};
 UMaterialInstanceDynamic* Finishes[28]={};
 int32 Slots[20]={};
 int32 Triangles=0;
 for(int32 I=0;I<20;I++){
  auto* Mesh=NewObject<UProceduralMeshComponent>(this,FName(PartNames[I]));
  Sections[I]=Mesh;
  Mesh->SetupAttachment(RootComponent);
  Mesh->SetMobility(EComponentMobility::Movable);
  Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
  Mesh->SetGenerateOverlapEvents(false);
  Mesh->SetCanEverAffectNavigation(false);
  float XYZ[3];
  FMemory::Memcpy(XYZ,Data.GetData()+8+12*I,12);
  Mesh->SetRelativeLocation(FVector(XYZ[0],XYZ[1],XYZ[2]));
 }
 const uint8* Ptr=Data.GetData()+248;
 for(uint32 I=0;I<Count;I++){
  FHeader H;
  FMemory::Memcpy(&H,Ptr,sizeof(H));Ptr+=sizeof(H);
  auto* Mesh=Sections[H.Part];
  auto*& M=Finishes[H.Material];
  if(!M) {
   const FFinish& F=Palette[H.Material>=24?19:H.Material];
   M=Surface(FLinearColor(F.R,F.G,F.B),F.Glow);
   M->SetScalarParameterValue(TEXT("Roughness"),F.Rough);
   M->SetScalarParameterValue(TEXT("Metallic"),F.Metal);
   if(H.Material==15 || H.Material==22) EmergencyMaterials.Add(M);
  }
  FProcMeshSection S;
  S.ProcVertexBuffer.SetNum(H.Vertices);
  for(auto& V:S.ProcVertexBuffer){
   FVertex P; FMemory::Memcpy(&P,Ptr,sizeof(P));Ptr+=sizeof(P);
   V.Position=FVector(P.X,P.Y,P.Z);
   S.SectionLocalBox+=V.Position;
   V.Normal=FVector(P.Nx,P.Ny,P.Nz).GetSafeNormal(UE_SMALL_NUMBER,FVector::UpVector);
   const FVector BaseAxis=FMath::Abs(V.Normal.X)>.94?FVector::RightVector:FVector::ForwardVector;
   V.Tangent=FProcMeshTangent((BaseAxis-V.Normal*FVector::DotProduct(BaseAxis,V.Normal)).GetSafeNormal(),false);
   V.UV0=FVector2D(P.U/4096.,P.V/4096.);
   V.Color=FColor(P.Shade,P.Shade,P.Shade,255);
  }
  S.ProcIndexBuffer.SetNumUninitialized(H.Indices);
  FMemory::Memcpy(S.ProcIndexBuffer.GetData(),Ptr,4*H.Indices);Ptr+=4*H.Indices;
  Triangles+=int32(H.Indices/3);
  const int32 Slot=Slots[H.Part]++;
  Mesh->SetMaterial(Slot,M);
  Mesh->SetProcMeshSection(Slot,S);
 }
 for(auto* Mesh:Sections) Mesh->RegisterComponent();
 // These simple shapes match the deck, handrails, blast doors and panel housings.
 // No complex collision is cooked for bolts, blades, text or the grating.
 Solid(FVector(0,0,-12),{1600,1600,24});
 for(const int32 Side:{-1,1}){
  Solid(FVector(0,Side*560,165),{1600,46,330});
  Solid(FVector(Side*660,0,186),{50,480,372});
  for(const int32 Other:{-1,1})
   Solid(FVector(Side*575,Other*406,154),{103,325,308});
  Solid(FVector(0,Side*556,126),{38,46,252});
 }
 for(int32 I=0;I<4;I++){
  auto& P=Panels[I];
  P.Lever=Sections[12+I];P.Strip=Finishes[24+I];Fans[I]=Sections[16+I];
  const double Y=P.Lever->GetRelativeLocation().Y;
  P.Body=Solid(FVector(-1,Y,124),{124,128,248});
  P.Lamp=Light(FVector(-79,Y-34,125),FLinearColor::Green,0,151);
  P.NearLight=Light(FVector(-86,Y+35,66),FLinearColor::Green,0,163);
  P.Lamp->SetIntensityUnits(ELightUnits::Candelas);
  P.NearLight->SetIntensityUnits(ELightUnits::Candelas);
 }
 UE_LOG(LogTemp,Display,TEXT("GridShift Sector07 ready: %d Blender triangles, %u sections, 4 levers, 4 rotors."),Triangles,Count);
 return true;
}

void ARelayHall::PrepareLighting(){
 auto Install=[this](FVector Pos,FLinearColor Tint,float Cd,float Radius,bool AffectsAlarm,bool Shadows=false){
  auto* L=Light(Pos,Tint,0,Radius,Shadows);
  L->SetIntensityUnits(ELightUnits::Candelas);
  L->SetIntensity(Cd);
  L->SetSourceRadius(22);
  if(AffectsAlarm) Emergency.Add(L);
 };
 const FLinearColor Cold(.32f,.68f,1.f);
 for(int32 I=0;I<4;I++){
  const double Y=Panels[I].Lever->GetRelativeLocation().Y;
  Install(FVector(-165,Y,319),Cold,26,505,true,I==1||I==3);
  Install(FVector(159,Y,290),Cold,20,450,true);
  Install(FVector(313,Y,136),FLinearColor(1,.47f,.17f),4,270,false);
 }
 for(int32 Side:{-1,1}){
  for(int32 Other:{-1,1}){
   Install(FVector(Side*463,Other*419,257),Cold,18,390,true);
   Install(FVector(Side*570,Other*459,195),FLinearColor(.19f,.6f,1),10,235,false);
  }
  Install(FVector(Side*519,0,322),Cold,26,508,true);
  Install(FVector(0,Side*493,205),FLinearColor(.19f,.52f,.97f),14,360,false);
 }
 Install(FVector(-402,-230,186),FLinearColor(1,.86f,.69f),11,575,false);
 Install(FVector(-385,224,184),FLinearColor(.46f,.8f,1.f),12,575,false);
}

