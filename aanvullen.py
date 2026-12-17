from pathlib import Path
base = Path(__file__).resolve().parent
if not (base / "server.py").is_file():
    raise SystemExit("Bewaar dit script in GridShift naast server.py.")
files = {
    "game/GridShift.uproject": r'''{"FileVersion":3,"EngineAssociation":"5.4","Modules":[{"Name":"GridShift","Type":"Runtime","LoadingPhase":"Default"}]}''',
    "game/Config/DefaultEngine.ini": r'''[/Script/EngineSettings.GameMapsSettings]
GameDefaultMap=/Engine/Maps/Entry
EditorStartupMap=/Engine/Maps/Entry
GlobalDefaultGameMode=/Script/GridShift.GridMode''',
    "game/Source/GridShift/GridShift.Build.cs": r'''using UnrealBuildTool;
public class GridShift : ModuleRules {
 public GridShift(ReadOnlyTargetRules Target):base(Target){
 PCHUsage=PCHUsageMode.UseExplicitOrSharedPCHs;
 PublicDependencyModuleNames.AddRange(new string[]{"Core","CoreUObject","Engine","InputCore","HTTP","Json"});
 }
}''',
    "game/Source/GridShift/GridMode.h": r'''#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/HUD.h"
#include "GridMode.generated.h"

UCLASS()
class GRIDSHIFT_API AGridMode : public AGameModeBase {
 GENERATED_BODY()
 public:
 AGridMode();
};

UCLASS()
class GRIDSHIFT_API AGridHUD : public AHUD {
 GENERATED_BODY()
 public:
 virtual void DrawHUD() override;
 private:
 void Send(FString Node);
 bool Busy=false, Online=false;
 int32 Room=0, Rev=0, Faults=0;
 double NextRead=0;
 FString Active, State, Notice;
};''',
    "game/Source/GridShift/GridMode.cpp": r'''#include "GridMode.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "GameFramework/PlayerController.h"
#include "HttpModule.h"
#include "Interfaces/IHttpRequest.h"
#include "Interfaces/IHttpResponse.h"
#include "Serialization/JsonSerializer.h"
#include "Modules/ModuleManager.h"
IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, GridShift, "GridShift");

AGridMode::AGridMode(){
 HUDClass=AGridHUD::StaticClass();
 DefaultPawnClass=nullptr;
}

void AGridHUD::Send(FString Node){
 if(Busy) return;
 Busy=true;
 auto Req=FHttpModule::Get().CreateRequest();
 const bool Write=!Node.IsEmpty();
 Req->SetURL(Write?TEXT("http://127.0.0.1:8741/api/switch"):TEXT("http://127.0.0.1:8741/api/field"));
 Req->SetVerb(Write?TEXT("POST"):TEXT("GET"));
 Req->SetTimeout(3.f);
 if(Write){
  Req->SetHeader(TEXT("Content-Type"),TEXT("application/json"));
  Req->SetContentAsString(FString::Printf(TEXT("{\"room\":%d,\"rev\":%d,\"node\":\"%s\"}"),Room,Rev,*Node));
 }
 Req->OnProcessRequestComplete().BindWeakLambda(this,[this,Write](FHttpRequestPtr, FHttpResponsePtr R, bool Ok){
  Busy=false;
  Online=false;
  NextRead=FPlatformTime::Seconds()+0.45;
  if(!Ok || !R.IsValid() || R->GetResponseCode()!=200){
   Notice=TEXT("Stand ophalen...");
   return;
  }
  TSharedPtr<FJsonObject> J;
  auto Reader=TJsonReaderFactory<>::Create(R->GetContentAsString());
  if(!FJsonSerializer::Deserialize(Reader,J)||!J.IsValid()) return;
  int32 Old=Faults;
  int32 Previous=Room;
  Room=J->GetIntegerField(TEXT("room"));
  Rev=J->GetIntegerField(TEXT("rev"));
  Faults=J->GetIntegerField(TEXT("faults"));
  Active=J->GetStringField(TEXT("active"));
  State=J->GetStringField(TEXT("status"));
  if(!Online && Notice==TEXT("Stand ophalen...")) Notice.Empty();
  if(Previous!=Room) Notice.Empty();
  if(Write) Notice=Faults>Old?TEXT("Fout! Vraag de letter opnieuw."):TEXT("Station aan!");
  Online=true;
 });
 if(!Req->ProcessRequest()){Busy=false; Online=false; NextRead=FPlatformTime::Seconds()+1;}
}

void AGridHUD::DrawHUD(){
 Super::DrawHUD();
 if(!Canvas || !PlayerOwner) return;
 const float W=Canvas->SizeX,H=Canvas->SizeY,K=FMath::Min(W/1100.f,H/640.f);
 const FLinearColor Mint(.16f,.92f,.65f), Ink(.006f,.014f,.032f), White=FLinearColor::White;
 DrawRect(Ink,0,0,W,H);
 auto Label=[&](FString T,float X,float Y,float S,FLinearColor C){
  DrawText(T,C,W*X,H*Y,GEngine->GetLargeFont(),K*S);
 };
 Label(FString::Printf(TEXT("GRIDSHIFT    /    MONTEUR     #%d"),Room),.08f,.08f,1.3f,Mint);
 FString Prompt=TEXT("Wacht op de meldkamer");
 if(!Online) Prompt=TEXT("Verbinden met FastAPI...");
 else if(State==TEXT("won")) Prompt=TEXT("Het net werkt weer!");
 else if(State==TEXT("lost")) Prompt=TEXT("Net uitgevallen");
 else if(State==TEXT("live")) Prompt=TEXT("Kies het gevraagde station");
 Label(Prompt,.08f,.22f,1.8f,White);
 const FKey Keys[]={EKeys::A,EKeys::B,EKeys::C,EKeys::D};
 for(int32 I=0;I<4;++I){
  FString N=FString(TEXT("ABCD")).Mid(I,1);
  bool On=Active.Contains(N);
  float X=.08f+.215f*I;
  DrawRect(On?Mint:FLinearColor(.025f,.06f,.12f),X*W,H*.4f,W*.19f,H*.27f);
  Label(N,X+.065f,.43f,3,On?Ink:White);
  Label(On?TEXT("AAN"):TEXT("UIT"),X+.065f,.59f,1,On?Ink:White);
  if(Online && !Busy && !On && State==TEXT("live") && PlayerOwner->WasInputKeyJustPressed(Keys[I])) Send(N);
 }
 Label(FString::Printf(TEXT("Actief %d/4     Fouten %d/3     %s"),Active.Len(),Faults,*Notice),.08f,.75f,1.1f,White);
 Label(TEXT("Gebruik de toetsen A, B, C en D"),.08f,.88f,1,Mint);
 if(!Busy && FPlatformTime::Seconds()>=NextRead) Send(FString());
}''',
    "test_grid.py": r'''import os, tempfile, importlib
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient

with tempfile.TemporaryDirectory() as d:
    os.environ["GRID_DB"]=os.path.join(d,"test.db")
    import server
    c=TestClient(server.app)
    def read():
        return c.get("/api/control").json()
    def hit(n):
        s=read()
        return c.post("/api/switch",json=dict(room=s["room"],rev=s["rev"],node=n))
    assert read()["status"]=="idle"
    assert c.post("/api/start").status_code==201
    assert c.post("/api/start").status_code==409
    s=read()
    assert sorted(s["route"])==list("ABCD")
    assert "route" not in c.get("/api/field").json()
    assert hit("Z").status_code==422
    assert c.post("/api/switch",json=dict(room="1",rev=0,node="A")).status_code==422
    assert read()==s
    def race(_):
        return c.post("/api/switch",json=dict(room=s["room"],rev=0,node=s["route"][0])).status_code
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(race,range(2)))==[200,409]
    assert len(read()["events"])==1
    assert hit(s["route"][0]).status_code==409
    assert hit(s["route"][2]).json()["faults"]==1
    before=read()
    c.close()
    importlib.reload(server)
    c=TestClient(server.app)
    assert read()==before
    for letter in s["route"][1:]:
        assert hit(letter).status_code==200
    assert read()["status"]=="won" and hit("A").status_code==409
    s=c.post("/api/start").json()
    for _ in range(3):
        assert hit(s["route"][1]).status_code==200
    assert read()["status"]=="lost"
    assert c.post("/api/start").json()["rev"]==0
    c.close()
    print("API-tests geslaagd. Test de twee schermen nog apart.")''',
    "game/Source/GridShift.Target.cs": r'''using UnrealBuildTool;
public class GridShiftTarget : TargetRules {
 public GridShiftTarget(TargetInfo Target):base(Target){
 Type=TargetType.Game;
 DefaultBuildSettings=BuildSettingsVersion.V5;
 ExtraModuleNames.Add("GridShift");
 }
}''',
    "game/Source/GridShiftEditor.Target.cs": r'''using UnrealBuildTool;
public class GridShiftEditorTarget : TargetRules {
 public GridShiftEditorTarget(TargetInfo Target):base(Target){
 Type=TargetType.Editor;
 DefaultBuildSettings=BuildSettingsVersion.V5;
 ExtraModuleNames.Add("GridShift");
 }
}''',
    "Pitch.html": r'''<!doctype html><html lang="nl"><meta charset="utf-8"><title>GridShift • SPPR</title><style>body{margin:0;background:#091320;color:#ecf5ff;font:2.5vw system-ui}section{display:none;padding:7vw;height:100vh;box-sizing:border-box}section.live{display:block}small{color:#70f7cb;font:bold 1.4vw monospace;letter-spacing:.15em}h1{font-size:4.7vw;line-height:1.04;letter-spacing:-.05em;margin:8vh 0 4vh}p{width:85%;line-height:1.35}strong{display:block;color:#ffcf78;font: bold 2.1vw monospace;margin:7vh 0}footer{position:fixed;bottom:5vh;font:1.4vw monospace;color:#abc8dc}aside{background:#10263b;position:fixed;inset:10%;padding:5%;font-size:1.8vw;overflow:auto}@media print{section{display:block;break-after:page}footer{position:static}body{print-color-adjust:exact}}</style><section><small>GRIDSHIFT &nbsp; / &nbsp; SPPR &nbsp; + &nbsp; SD24 &nbsp; / &nbsp; 01 VAN 07</small><h1>GridShift</h1><p>Twee spelers moeten samen de stroom herstellen.</p><strong>4 stations     /     3 fouten     /     1 gedeeld net</strong><footer>0:00–0:40 &nbsp; · &nbsp; Game Development</footer><aside hidden>Stel je voor dat de stroom in een stad uitvalt. Je staat voor vier schakelaars, A tot en met D. Naast je zit iemand die precies weet in welke volgorde ze aan moeten. Alleen jij kunt ze bedienen. Wat is het eerste dat je tegen elkaar zegt? Geef het publiek even tijd. Dat gesprek is het begin van GridShift. We ontwerpen dit spel voor studenten die tijdens een introductieles in een paar minuten willen ontdekken hoe goed ze samenwerken.</aside></section><section><small>GRIDSHIFT &nbsp; / &nbsp; SPPR &nbsp; + &nbsp; SD24 &nbsp; / &nbsp; 02 VAN 07</small><h1>Wie weet wat?</h1><p>De monteur bedient vier stations in Unreal. De meldkamer ziet in Vue de geheime volgorde.</p><strong>Meldkamer zegt C     →     Monteur kiest C</strong><footer>0:40–1:25 &nbsp; · &nbsp; Game Development</footer><aside hidden>We laten twee mensen naast elkaar spelen, ieder met een eigen scherm. De meldkamer start een ronde en krijgt een willekeurige route. Stel dat die begint met C. De monteur ziet de vier letters, maar kent de route niet. De meldkamer zegt dus ‘schakel C in’. De monteur herhaalt de letter en kiest C. Bij een goede keuze blijft het station aan. Bij een verkeerde keuze verlies je een poging. Drie fouten beëindigen de ronde. Na afloop kun je van rol wisselen en krijg je een andere opdracht door opnieuw te loten.</aside></section><section><small>GRIDSHIFT &nbsp; / &nbsp; SPPR &nbsp; + &nbsp; SD24 &nbsp; / &nbsp; 03 VAN 07</small><h1>FastAPI beslist of C klopt</h1><p>De game stuurt de ronde, de versie en het station. De server controleert de keuze en bewaart de uitkomst in SQLite.</p><strong>POST /api/switch      { room: 7, rev: 0, node: “C” }</strong><footer>1:25–2:10 &nbsp; · &nbsp; Software Engineering</footer><aside hidden>Waarom laten we de game niet gewoon zelf een punt optellen? Omdat de meldkamer dan op een andere stand kan uitkomen. We geven één onderdeel het laatste woord. FastAPI controleert of ronde zeven nog loopt, of de versie klopt en of C de volgende letter is. De server bewaart de actie en de nieuwe stand in dezelfde transactie. Als het opslaan halverwege mislukt, worden beide wijzigingen teruggedraaid. Krijgen we door een dubbelklik nog een keer versie nul binnen, dan weigert de server die tweede aanvraag. Zo kost één vergissing nooit per ongeluk twee pogingen.</aside></section><section><small>GRIDSHIFT &nbsp; / &nbsp; SPPR &nbsp; + &nbsp; SD24 &nbsp; / &nbsp; 04 VAN 07</small><h1>De meldkamer ziet elke poging</h1><p>Vue vraagt de stand elke 0,8 seconde op. Het logboek laat zien wat de monteur koos en wat er daarna gebeurde.</p><strong>C   goed       B   fout       A   goed</strong><footer>2:10–2:55 &nbsp; · &nbsp; Full Stack</footer><aside hidden>Kijk naar dit voorbeeld. De route is C, A, D, B. C gaat goed. Nu hoort de monteur B in plaats van A. In het logboek verschijnt B als fout en op het dashboard blijft A de volgende opdracht. De meldkamer kan meteen ingrijpen. Na A zijn twee stations actief en is er één fout gemaakt. We tonen ook tekst bij de kleuren, zodat je de status zonder kleur kunt lezen. Valt de verbinding weg, dan zie je een melding en de laatst bekende stand. Zodra de server terug is, vraagt het scherm de gegevens weer op.</aside></section><section><small>GRIDSHIFT &nbsp; / &nbsp; SPPR &nbsp; + &nbsp; SD24 &nbsp; / &nbsp; 05 VAN 07</small><h1>Probeer zelf de meldkamer</h1><p>Lees de route voor. Laat de monteur bij de tweede stap expres een ander, ongebruikt station kiezen.</p><strong>Voorbeeldroute      C     →     A     →     D     →     B</strong><footer>2:55–3:50 &nbsp; · &nbsp; Samen</footer><aside hidden>Wie wil de meldkamer zijn? Geef iemand even de tijd. Gebruik de route op het dashboard, of de voorbeeldroute op deze dia als we zonder demo presenteren. Noem de eerste letter. De monteur kiest die. Vraag nu om de tweede letter en kies expres een ander station dat nog uit staat. Pauzeer even. Welk station moeten we nu hebben? Precies, nog steeds hetzelfde. Corrigeer de keuze en maak de ronde af. We eindigen met vier actieve stations en één fout. Laat beide schermen zien of wijs de route op de dia aan. Het interessante moment was die verkeerde keuze. De meldkamer wist meteen wat er misging en kon de monteur helpen.</aside></section><section><small>GRIDSHIFT &nbsp; / &nbsp; SPPR &nbsp; + &nbsp; SD24 &nbsp; / &nbsp; 06 VAN 07</small><h1>Wanneer is het MVP klaar?</h1><p>Eén ronde moet van start tot eind werken. Na een herstart moeten de route, de voortgang en de fouten behouden blijven.</p><strong>Dubbel verzoek  409      •      Ongeldig station  422</strong><footer>3:50–4:30 &nbsp; · &nbsp; Software Engineering</footer><aside hidden>Voor sprint vier willen we meer bewijzen dan één geslaagde ronde. We testen ook een onbekende letter, twee gelijktijdige verzoeken en een herstart halverwege. Een onbekende letter mag de stand niet veranderen. Twee verzoeken met dezelfde versie mogen samen maar één actie opleveren. Na een herstart moet het team verder kunnen waar het gebleven was. De laatste controle doen we met de echte Unreal-client naast Vue. Een browserdemo helpt om de spelregels uit te leggen, maar die controle blijft apart nodig.</aside></section><section><small>GRIDSHIFT &nbsp; / &nbsp; SPPR &nbsp; + &nbsp; SD24 &nbsp; / &nbsp; 07 VAN 07</small><h1>Kunnen twee spelers dit zonder uitleg?</h1><p>We willen twee nieuwe spelers één ronde laten spelen en observeren waar ze vastlopen.</p><strong>Sprint 5     /     Rondetijd en terugblik</strong><footer>4:30–5:00 &nbsp; · &nbsp; Full Stack</footer><aside hidden>Ons voorstel voor de volgende sprint is om rondetijd en een terugblik toe te voegen. Dan kunnen teams na een rolwissel vergelijken waar ze tijd verloren. Eerst willen we weten of de basis duidelijk is. We vragen de coach om twee studenten een ronde te laten spelen zonder uitleg van ons. Begrijpen ze wie de eerste opdracht geeft en hoe ze na een fout verdergaan? Dat is de test waarmee we willen afsluiten.</aside></section><script>let i=0,s=[...document.querySelectorAll("section")];function show(k){i=Math.max(0,Math.min(6,k));s.forEach((v,j)=>{v.classList.toggle("live",i===j);v.querySelector("aside").hidden=true})}onkeydown=e=>{if(e.key==="ArrowRight"||e.key===" ")show(i+1);if(e.key==="ArrowLeft")show(i-1);if(e.key==="n"){let a=s[i].querySelector("aside");a.hidden=!a.hidden}};onclick=()=>show(i+1);show(0)</script></html>''',
    "README.md": r'''## 1 · Team Up

**Doelgroep en spelidee**  Twee studenten aan één laptop met twee schermen spelen tijdens een introductieles. De meldkamer ziet de route en praat. De monteur schakelt. Ze winnen als vier stations aan staan voordat ze drie fouten maken. De route is een willekeurige permutatie van A, B, C en D. Er zijn 24 mogelijkheden. Een volgende ronde kan dezelfde route loten.

**Gebruikersverhalen**  Als operator wil ik alleen het volgende station hoeven voorlezen, zodat ik snel kan bijsturen. Als monteur wil ik de opdracht kunnen uitvoeren zonder de resterende route te zien. Als coach wil ik per actie zien wat goed en fout ging, zodat ik na afloop een concreet misverstand kan bespreken.

### MoSCoW en status bij sprint 4

| Prioriteit | Eis | Acceptatie en status |
|---|---|---|
| Must M1 | Vue start één ronde | Vier unieke letters. Tweede start geeft 409. Code aanwezig, uitvoering open. |
| Must M2 | Unreal bedient A–D | Eén knop verstuurt één actie. Alleen bevestigde stations lichten op. Bouw en test open. |
| Must M3 | FastAPI valideert | Verkeerde volgorde telt als fout. Ongeldig verzoek telt niet. Tests voorbereid. |
| Must M4 | SQLite bewaart stand en acties | Na herstart dezelfde ronde, revisie en log. Test open. |
| Must M5 | Vue toont de uitkomst automatisch | Binnen twee seconden op lokaal netwerk bij normale respons. Test open. |
| Must M6 | Winnen, verliezen en opnieuw spelen | Vier goede keuzes of drie fouten beëindigen de ronde. Test open. |
| Should | Rondetijd en terugblik | Sprint 5. Meet eerste tot laatste actie en toon de foute stappen per ronde. |
| Could | Geluid en extra moeilijkheid | Pas na de gebruikerstest. |
| Won’t | Accounts, externe multiplayer en echte stroominstallaties | Buiten de acht sprints. |

### Teamafspraken ter bevestiging

Voorstel voor drie studenten. Jeroen neemt Software Engineering op zich. De andere rollen blijven op functie totdat jullie de namen en vaardigheden hebben bevestigd. Bespreek bij de start wie ervaring heeft met C++, Python, Git en Vue. Laat elk teamlid één technische onzekerheid benoemen en plan daarvoor een gezamenlijke test.

Elke les begint met vijf minuten voortgang in Teams. Eén eigenaar per kaart, één andere reviewer. Gebruik branches zoals feature/G3-switch. Vermeld het kaartnummer in de commit. Een kaart gaat pas naar Done na codecontrole, aantoonbare test en link naar de wijziging. Bij een blokkade van twintig minuten vraagt de eigenaar hulp. Wijzigingen in JSON eerst samen afspreken.

## 2 · Connect It

FastAPI draait op http://127.0.0.1:8741 met de webapp op dezelfde oorsprong. Gebruik /docs voor het interactieve schema. Vue en Unreal lezen afzonderlijk de serverstand. De clients schrijven nooit direct in SQLite. De demo is lokaal. De afzonderlijke routes scheiden de informatie op het scherm maar bieden geen toegangsbeveiliging.

| Aanroep | Afzender | Resultaat |
|---|---|---|
| POST /api/start | Vue | 201 met nieuw rondenummer, route en lege lijst. 409 bij lopend spel. |
| GET /api/field | Unreal of monteurdemo | 200 met room, rev, step, faults, active en status. Geen toekomstige route. |
| GET /api/control | Vue | Zelfde stand plus route en events bij gestarte ronde. Elke 800 ms. |
| POST /api/switch | Monteur | JSON met room, rev en node. 200 met veldstand, 409 bij conflict, 422 bij schemafout. |

## 3 · First Data Flow

Voorbeeld bij route CADB. De monteur drukt op C. De client verstuurt het onderstaande bericht. FastAPI controleert of ronde 7 nog actief is en de versie nog 0 is. De server vergelijkt C met route[0], voegt event 1 toe en verhoogt step. Vue leest daarna het logboek en markeert A als volgende station.

~~~json
{"room":7,"rev":0,"node":"C"}
~~~

~~~json
{"room":7,"rev":1,"step":1,"faults":0,"active":"C","status":"live"}
~~~

**Datamodel**  Eén rounds-record heeft nul tot zes events. De combinatie van room en rev identificeert één actie. Rev is step plus faults. BEGIN IMMEDIATE voorkomt dat twee schrijvers dezelfde uitgangsstand gebruiken. Beide wijzigingen worden samen opgeslagen of teruggedraaid. De database blijft lokaal in grid.db.

## 4 · MVP Complete

**Starten**  Open de map GridShift. Gebruik Start.cmd of voer python server.py uit. Open http://127.0.0.1:8741/ en daarnaast http://127.0.0.1:8741/?field voor de monteurdemo. Controleer dat de footer Vue 3 vermeldt. Bij ‘Lokale noodweergave’ is Vue niet geladen en telt de proef niet als Vue-bewijs. Gebruik voor de definitieve review het Unreal-venster in plaats van de monteurdemo.

**Teststatus**  Python kon server.py importeren en node --check web/app.js meldde geen syntaxfout. De laptopverbinding viel weg vóór de integratietest. Onderstaande resultaten zijn verwachte uitkomsten. Er is nog geen coachbeoordeling.

| Test | Handeling | Verwachting |
|---|---|---|
| T1 | Start en lees beide routes | Alleen de meldkamer krijgt de geheime volgorde. |
| T2 | Kies de juiste eerste letter in Unreal | Binnen twee seconden één logregel in Vue, één station aan. |
| T3 | Kies verkeerde ongebruikte letter | Eén fout, volgende doel blijft gelijk. |
| T4 | Stuur Z of room als tekst | 422 en geen wijziging. |
| T5 | Verstuur dezelfde revisie gelijktijdig | Eén 200, één 409 en precies één event. |
| T6 | Stop en start server na twee acties | Stand en log identiek. Controleer herstel van beide schermen. |
| T7 | Maak drie fouten en start opnieuw | lost, daarna nieuw rondenummer met nul fouten. |
| T8 | Volg alle letters, probeer extra actie | won, extra actie geeft 409. |

### Trello-kaarten voor het eigen teambord

Gebruik Backlog, To do, Doing, Review en Done. De klasopdracht in Teams is ongewijzigd. Plak de echte repositorylink, eigenaar, testdatum en bewijslink op iedere bijbehorende kaart.

| Sprint | Game Development | Software Engineering | Full Stack |
|---|---|---|---|
| 1 | G1 Bedieningsregels en verliesconditie | S1 Datamodel, MoSCoW en Git | F1 Twee schermen en speluitleg |
| 2 | G2 GET field in HUD tonen | S2 API-schema en startconflict | F2 Vue verbinden en offline melden |
| 3 | G3 POST switch en invoer blokkeren tijdens verzoek | S3 Transactie en revisiecontrole | F3 Logboek en volgend station automatisch bijwerken |
| 4 | G4 UE-build en T2 opnemen | S4 T4–T6 draaien en resultaten bijvoegen | F4 T1, T3, T7, T8 en gebruikerstest |

**B01 · Blokkade voor Game Development**  Unreal Editor ontbreekt op het geregistreerde pad. Bouw op een UE 5.4-werkplek met C++-toolchain. Sluit pas na geslaagde T2. **B02 · Full Stack**  Lokale Vue-distributie ontbreekt. Controleer de CDN-versie en bewaar de officiële Vue-build met licentie in web voor een offline demo. **B03 · Team**  Herstel de werkplekverbinding en voer de volledige suite uit.

### Technische uitleg voor de coach

**Game Development**  Laat zien hoe het HUD de toetsen aan stations koppelt en een lopend verzoek blokkeert. Toon dat de stations pas aan gaan na serverbevestiging. Onderbreek de verbinding en controleer herstel.

**Software Engineering**  Leg in switch uit waarom een verkeerde letter uit A–D een geldige spelactie kan zijn en Z een schemafout is. Laat met T5 zien waarom de revisiecontrole binnen de transactie hoort.

**Full Stack**  Wijs in sync de periodieke GET en de foutafhandeling aan. Leg uit hoe de route en step het volgende station bepalen. Laat met T3 zien dat een fout het doel niet verschuift.

**Reviewverslag**  Noteer per demonstratie datum, aanwezigen, gebruikte commit, werkelijk resultaat, feedback, besluit en eigenaar van de vervolgactie. Coachakkoord en bijdragen van medestudenten moeten uit de echte review en hun eigen commits blijken.

**Vervolg**  Sprint 5 rondetijd en terugblik. Sprint 6 gebruikerstest met twee nieuwe duo’s. Sprint 7 fouten herstellen en installatie op een tweede computer testen. Sprint 8 opleveren met README, demonstratie en individuele reflecties.

## Unreal
Open game/GridShift.uproject in UE 5.4 met Visual Studio 2022 en Game development with C++. Bouw GridShiftEditor Development Win64, open de Entry-map en kies Play in Standalone Game. Klik het spel aan en gebruik A t/m D. Start eerst de backend en een ronde vanuit Vue.

## Tests
Gebruik python test_grid.py met de pakketten uit requirements.txt. De tests maken een tijdelijke database. Gebruik voor de echte herstart ook T6. Open Pitch.html met F11. Pijltjes wisselen van dia. N toont de spreektekst.''',
}
for name, text in files.items():
    path = base / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        print("Overgeslagen", name)
        continue
    path.write_text(text, encoding="utf-8")
    print("Gemaakt", name)
(base / "game/Content").mkdir(exist_ok=True)