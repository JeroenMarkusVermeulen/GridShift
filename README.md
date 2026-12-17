# [Start de 3D-versie met deze handleiding](SPELEN.md)

## 1 · Team Up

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

**B01 · Blokkade voor Game Development**  Controleer de UE 5.9-build met de x64-toolchain en sluit deze kaart na een geslaagde T2. **B02 · Full Stack**  Lokale Vue-distributie ontbreekt. Controleer de CDN-versie en bewaar de officiële Vue-build met licentie in web voor een offline demo. **B03 · Team**  Herstel de werkplekverbinding en voer de volledige suite uit.

### Technische uitleg voor de coach

**Game Development**  Laat zien hoe de zichtlijn van de camera een station selecteert en een lopend verzoek blokkeert. Toon dat de stations pas aan gaan na serverbevestiging. Onderbreek de verbinding en controleer herstel.

**Software Engineering**  Leg in switch uit waarom een verkeerde letter uit A–D een geldige spelactie kan zijn en Z een schemafout is. Laat met T5 zien waarom de revisiecontrole binnen de transactie hoort.

**Full Stack**  Wijs in sync de periodieke GET en de foutafhandeling aan. Leg uit hoe de route en step het volgende station bepalen. Laat met T3 zien dat een fout het doel niet verschuift.

**Reviewverslag**  Noteer per demonstratie datum, aanwezigen, gebruikte commit, werkelijk resultaat, feedback, besluit en eigenaar van de vervolgactie. Coachakkoord en bijdragen van medestudenten moeten uit de echte review en hun eigen commits blijken.

**Vervolg**  Sprint 5 rondetijd en terugblik. Sprint 6 gebruikerstest met twee nieuwe duo’s. Sprint 7 fouten herstellen en installatie op een tweede computer testen. Sprint 8 opleveren met README, demonstratie en individuele reflecties.

## Unreal
Dubbelklik op Start-Unreal.cmd voor Unreal Engine 5.9. De starter bouwt GridShiftEditor Development Win64. Kies in de Entry-map Play in Standalone Game. Gebruik WASD en de muis om de stations te bereiken. Bedien de hendel met E of links klikken. Start eerst de backend en een ronde vanuit Vue.

## Tests
Gebruik python test_grid.py met de pakketten uit requirements.txt. De tests maken een tijdelijke database. Gebruik voor de echte herstart ook T6. Open Pitch.html met F11. Pijltjes wisselen van dia. N toont de spreektekst.