# GridShift in Unreal Engine 5.9

## Eerste start op Windows

1. Pak de hele map uit. Houd de mappen game en web naast server.py. Gebruik bij voorkeur een korte locatie op een schijf met voldoende ruimte, bijvoorbeeld D:\GridShift. Op Jeroens laptop staat het project al in de map GridShift van de Codex-werkruimte.
2. Gebruik Unreal Engine 5.9 en Visual Studio 2022 met MSVC v143 voor x64/x86 (14.44) en de Windows SDK (10.0.26100). De benodigde onderdelen staan ook in `.vsconfig` voor de Visual Studio Installer. Installeer op een nieuwe pc ook Python 3.11 of hoger en voer in de projectmap `python -m pip install -r requirements.txt` uit.
3. Sluit een eerder geopende GridShift-editor. Dubbelklik op Start-Unreal.cmd. De starter zoekt de engine, bouwt GridShiftEditor in Development Win64, start de lokale FastAPI-server en opent de meldkamer en de editor. Bij een afwijkende installatielocatie geef je de map op waarin Engine staat. Laat het servervenster open.
4. Wacht tot de assets en shaders geladen zijn. De lege Entry-map is normaal. De kamer wordt in C++ aangemaakt zodra je speelt. Kies naast Play voor Standalone Game met één speler of New Editor Window (PIE). Gebruik Play, geen Simulate. Klik in het spel voor muisbesturing.
5. Ga met Alt+Tab naar http://127.0.0.1:8741/ en klik op Start ronde. Een lopende ronde blijft bewaard. Is de knop weg en zie je letters, dan kun je die ronde voortzetten. De link Open monteurdemo is alleen voor de alternatieve browserweergave.

## Spelen

De meldkamer leest het geel gemarkeerde station voor. De monteur loopt met WASD en kijkt met de muis. Linker Shift versnelt. Ga aan de kant van de grote letters staan, op ongeveer een meter afstand. Richt de stip op de gele hendel en druk op E of klik links wanneer de prompt verschijnt. Een groen station blijft actief. Rood betekent een verkeerde keuze. De melding verandert dan pas na een correcte keuze. Vier actieve stations winnen, drie fouten verliezen. R zet alleen de speler terug bij de ingang. Start na afloop een nieuwe ronde via het dashboard.

Je kunt ook alleen spelen door tussen de vensters te wisselen. De server en de twee vensters draaien op dezelfde pc. Zonder server kun je wel verkennen. Schakelen vereist een actieve ronde.

## Bij problemen

- Controleer de installatie met `Start-Unreal.cmd --check` vanuit een opdrachtprompt in de projectmap. Met `Start-Unreal.cmd --build-only` bouw je de editor zonder de server of de editor te starten.
- Bij fout C1083 over `utility` kies je in Visual Studio Installer bij Visual Studio Community 2022 voor Wijzigen > Afzonderlijke onderdelen. Selecteer **MSVC v143 - VS 2022 C++ x64/x86 build tools (v14.44-17.14)** en pas de wijziging toe. Dubbelklik daarna opnieuw op Start-Unreal.cmd.
- Handmatig starten. Dubbelklik Start.cmd. Open game/GridShift.uproject, bevestig het opnieuw bouwen van de modules en klik op Play. Als de bestandsassociatie ontbreekt, gebruik Start-Unreal.cmd.
- Grijze oppervlakken. Wacht op de shaders. Controleer in Output Log op GridShift en in Content/Grid op M_Steel. De meegeleverde editorplug-ins en Content/Python/init_unreal.py maken dit materiaal bij het openen. Bij een fout gebruikt de kamer een eenvoudiger basismateriaal.
- Verbinding ontbreekt. Controleer http://127.0.0.1:8741/api/field en start zo nodig Start.cmd. Voor de Vue-bibliotheek is de eerste keer internet nodig. De webinterface heeft ook een lokale noodweergave.
- Handmatige test. Loop achter alle kasten langs en door alle drie de doorgangen. Controleer dat E aan de achterkant niets doet. Test daarna een fout, een juiste keuze, het logboek en een nieuwe ronde. Controleer ook een herstart tijdens het spel.

## Techniek

GridMode.cpp regelt first-personbesturing, servercommunicatie en HUD. RelayHall.cpp bouwt de kamer, controleert het zicht op de hendel en beweegt deze. check_local.py test de serverfuncties en de afmetingen zonder Unreal. test_grid.py test de API met een HTTP-testclient. Geen van beide vervangt een speelsessie in de editor.
