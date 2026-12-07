# HSBuildInfo - Architectuur

## Doel en afbakening

HSBuildInfo maakt software-identificatie en buildinformatie beschikbaar in
PlatformIO-firmware. Build-time code verzamelt informatie en genereert een
header met constanten; de C++-module stelt deze informatie tijdens runtime
beschikbaar.

HSBuildInfo is uitsluitend verantwoordelijk voor:

- firmwareversie, projectnaam, PlatformIO-environment en builddatum/-tijd;
- Git-identificatie en dirty status van de hoofdrepository;
- metadata van modules die PlatformIO voor de build heeft geselecteerd;
- een herkenbare build-ID.

Hardware-identificatie en hardwarestatus vallen buiten de scope; daarvoor is
HSHardwareInfo bedoeld. Testontwikkeling en testuitvoering vallen eveneens
buiten de scope van deze module.

## Onderzochte moduleconventies

De onderzochte libraries gebruiken geen uniforme C++-versieconstante. De
semantische versie is bij meerdere modules vastgelegd in de `version`-waarde
van `library.json`, onder andere bij HSWifiManager, HSLogger, HSMqttManager,
HSNtpSync, HSSettingsManager en HSHardwareInfo. Sommige manifests bevatten
ook dependencies. De manifestversie is daarmee de bestaande, centraal
gedefinieerde versiebron waar HSBuildInfo op aansluit.

Niet iedere map of module heeft zo'n manifest. HSOtaManager heeft bijvoorbeeld
geen `library.json`; daaruit kan dus geen semantische moduleversie worden
afgeleid. HSBuildInfo verzint of kopieert in dat geval geen versie. Ontbrekende
metadata wordt als onbekend weergegeven. Ook een tag in een dependency-URL is
niet de primaire versiebron: die identificeert niet noodzakelijk de
semantische versie van de geïnstalleerde code.

## Verantwoordelijkheden en gegevensbronnen

### Build-time component

Het Python-script wordt onderdeel van HSBuildInfo en wordt via
`library.json` `build.extraScript` door PlatformIO geladen. PlatformIO kan
library-scripts laden terwijl het nog kandidaat-libraries inventariseert;
het laden op zichzelf betekent dus niet dat de library voor de firmware
geselecteerd is. Het script:

1. leest de projectconfiguratie en de geselecteerde PlatformIO-environment;
2. vindt de hoofdrepository vanaf de projectdirectory, zonder een
   repositorypad te hardcoderen;
3. verzamelt firmware- en Git-informatie;
4. registreert een SCons-target voor de gegenereerde header;
5. voegt de gegenereerde include-directory toe aan de globale,
   project- en module-SCons-omgeving.

De header wordt gegenereerd wanneer een translation unit de publieke
HSBuildInfo-header gebruikt. Die publieke header includeert de gegenereerde
header, waardoor SCons de gegenereerde header als compile-afhankelijkheid
behandelt. De target-action wordt uitgevoerd nadat PlatformIO de
dependencygrafiek heeft opgebouwd; pas dan inventariseert het script de
library builders met `is_dependent` en verzamelt per geselecteerde library
de manifestversie en Git-metadata. De target wordt bij iedere relevante build
geëvalueerd, maar het bestand wordt alleen bij gewijzigde inhoud overschreven.
Het script voegt bovendien expliciete SCons-dependencies toe voor de
HSBuildInfo-runtimebron en projectbronnen die de publieke API direct includen.

De scriptpaden worden relatief aan het manifest/script of met door
PlatformIO geleverde paden bepaald. De gegenereerde include-directory wordt
dus niet met een handmatig `.pio`-pad in runtimecode of
`platformio.ini` opgenomen. Het script gebruikt Python- en
PlatformIO/SCons-functionaliteit en Git via argumentlijsten voor `subprocess`;
het gebruikt geen platformgebonden shellcommando's.

### Firmwaregegevens

- **Firmwareversie:** expliciete projectconfiguratie, één keer ingesteld in
  `platformio.ini` als HSBuildInfo-projectoptie.
- **Projectnaam:** PlatformIO-projectconfiguratie, met een expliciete
  projectoptie als de naam ontbreekt.
- **Environment:** de geselecteerde PlatformIO-omgeving.
- **Datum en tijd:** `SOURCE_DATE_EPOCH` indien ingesteld en geldig; anders
  de actuele buildtijd. De epoch wordt in UTC omgezet. Zonder epoch zijn
  builds met verschillende kloktijden niet bit-reproduceerbaar.

Een ongeldige of ontbrekende firmwareversie wordt niet als een geldige
versie gepresenteerd; de API kan de waarde als onbekend rapporteren.

### Git-informatie hoofdrepository

Git wordt aangeroepen met de projectdirectory als werkpad, zodat de gevonden
repository niet afhangt van de actuele working directory. De volledige
commit-ID is de primaire traceabilitywaarde; de korte hash is alleen een
compacte weergave.

De Git-gegevens onderscheiden:

- branchnaam of detached HEAD;
- huidige commit, onafhankelijk van de branchnaam;
- exacte tag op HEAD;
- laatst bereikbare voorgaande tag, indien aanwezig;
- dirty state: `Clean`, `Dirty` of `Unknown`;
- repositorystatus: beschikbaar, geen repository, geen commits of Git
  niet beschikbaar; niet-classificeerbare Git-fouten zijn unknown.

Dirty omvat staged, unstaged en niet-genegeerde untracked wijzigingen die
Git rapporteert. Een mislukte statuscontrole is `unknown`, nooit `clean`.
Ontbrekende repository of commitinformatie blokkeert de firmwarebuild niet,
maar blijft expliciet als ontbrekend/onbekend herkenbaar.

### Module-inventaris en versieherkomst

De inventaris wordt gebaseerd op de libraries die PlatformIO's Library
Dependency Finder (LDF) voor de geselecteerde environment heeft gevonden,
niet op alle libraries die toevallig in een repository of library-map staan.
Het buildscript leest de door PlatformIO geselecteerde library builders en
hun opgeloste bronlocaties. Daarmee kunnen ook indirect gevonden libraries
worden opgenomen, voor zover LDF ze in de buildgrafiek heeft opgenomen.

Per geselecteerde module:

- **Semantische versie:** `version` uit `library.json` in de daadwerkelijk
  opgeloste modulebron. Ontbreekt of is die ongeldig, dan is de versie
  onbekend; er wordt geen versie uit een URL-tag geraden.
- **Git-commit:** volledige HEAD-hash van de Git-repository die de
  opgeloste modulebron bevat, indien beschikbaar.
- **Dirty state:** status van de modulecode, afzonderlijk van de
  hoofdrepository. Bij een module in dezelfde repository wordt de status
  op het modulepad begrensd; bij een eigen Git-repository wordt die
  repository gecontroleerd.
- **Ontbrekende Git-metadata:** commit ontbreekt en dirty state is unknown;
  dit wordt niet als een schone module geïnterpreteerd.

Zo blijft `library.json` de enige handmatig onderhouden bron voor de
semantische moduleversie. Git-identificatie en lokale wijzigingen zijn
afzonderlijke feitelijke gegevens. Libraries die alleen beschikbaar zijn,
maar niet door LDF geselecteerd zijn, komen niet in de inventaris.

## Grenzen van PlatformIO-moduledetectie

LDF bepaalt dependencies op basis van onder meer project- en library-bronnen,
`#include`-relaties, manifests, `lib_deps` en de ingestelde
`lib_ldf_mode`. In de standaard `chain`-modus kunnen dependencies die alleen
in bepaalde library-`.cpp`-bestanden voorkomen buiten beeld blijven; de
gedetecteerde grafiek kan dus onvolledig zijn als code zijn dependencies
niet zichtbaar maakt voor LDF. Dependency declaraties of LDF-instellingen
kunnen nodig zijn om zulke libraries correct te laten selecteren.

De LDF-grafiek is een build-resolutie, geen bewijs dat alle code van elke
geselecteerde library in de uiteindelijke firmware is gelinkt of tijdens
runtime wordt gebruikt. HSBuildInfo rapporteert daarom de door PlatformIO
geselecteerde/resolved libraries en claimt niet meer dan dat. Een library
die alleen in een zoekpad aanwezig is, wordt niet automatisch als gebruikt
gerapporteerd.

## Gegenereerde gegevens

De gegenereerde header staat onder de PlatformIO-builddirectory van de
actieve environment, bijvoorbeeld in een eigen `include`-subdirectory.
Deze locatie is buildoutput en geen handmatig onderhouden bronbestand.
Gegenereerde bestanden horen genegeerd te blijven door Git.

De header bevat onder andere:

- firmwaregegevens en buildtijd;
- hoofdrepository-Git-gegevens en status;
- een compile-time array van modulemetadata;
- de build-ID.

Strings worden veilig ge-escaped voor C++, en ontbrekende velden krijgen
expliciete representaties. De generator vergelijkt de volledige nieuwe
inhoud met het bestaande bestand en schrijft alleen bij verschil. Een
gewijzigde buildtijd is zelf een inhoudelijke wijziging; met een vaste
`SOURCE_DATE_EPOCH` blijft de tijdwaarde reproduceerbaar.

De build-ID is herkenbaar opgebouwd uit firmwareversie, commit-ID (of een
expliciete aanduiding dat die ontbreekt) en dirty state. De ID meldt dat
lokale wijzigingen bestaan, maar is geen hash van de inhoud van die
wijzigingen en identificeert dus niet zelfstandig iedere mogelijke dirty
werkboom.

## Runtimecomponent en publieke API

De runtimecomponent is een gewone PlatformIO-library met publieke headers in
`include/` en implementatie in `src/`. Zij leest de gegenereerde constanten
en biedt alleen toegang tot gegevens. Logging, formattering en de keuze van
uitvoer (bijvoorbeeld HSLogger of Serial) blijven bij de applicatie.

Het openbare gegevensmodel gebruikt vaste velden en geen owning/dynamische
strings:

```cpp
enum class DirtyState : std::uint8_t
{
    Clean,
    Dirty,
    Unknown
};

struct ModuleInfo
{
    const char* name;
    const char* version;
    const char* commit;
    GitState gitState;
    DirtyState dirty;
};
```

De publieke API biedt:

```cpp
const FirmwareInfo& getFirmwareInfo() noexcept;
const GitInfo& getGitInfo() noexcept;
const ModuleInfo* getModules(std::size_t& count) noexcept;
const ModuleInfo* findModule(std::string_view name) noexcept;
const char* getBuildId() noexcept;
```

`FirmwareInfo` bevat versie, projectnaam, environment, datum en tijd.
`GitInfo` bevat branch/detached-status, korte en volledige commit, exacte en
voorgaande tag, repositorystatus en dirty state. `ModuleInfo::gitState`
onderscheidt een beschikbare repository, ontbrekende repository, repository
zonder commits, een niet-beschikbare Git executable en niet-classificeerbare
Git-fouten. Alle geretourneerde
strings wijzen naar statische compile-time gegevens. `std::string_view`
wordt alleen gebruikt voor naamvergelijking; de API maakt geen heapallocaties.

De gegenereerde array en metadata zijn `constexpr` waar het om compile-time
gegevens gaat. Runtime-zoek- en toegangfuncties worden niet ten onrechte als
`constexpr` gedeclareerd. HSBuildInfo definieert geen `print()`- of
HSLogger-functie.

## PlatformIO-integratie

HSBuildInfo volgt de PlatformIO-librarystructuur met `library.json`,
publieke headers in `include/`, C++-bron in `src/` en het buildscript in een
eigen scriptmap. Het manifest verwijst met `build.extraScript` naar het
Python-script. Volgens PlatformIO gebruikt zo'n library-script een
afzonderlijke SCons-omgeving; het script gebruikt daarom de globale
`DefaultEnvironment()` en de door PlatformIO geëxporteerde projectomgeving.

PlatformIO laadt library extra-scripts tijdens het opbouwen van de library
builders, voordat de firmware wordt gecompileerd. Dit kan gebeuren voordat
de uiteindelijke LDF-selectie bekend is. HSBuildInfo leest daarom de
geselecteerde builders niet direct bij het laden van het script. Het
registreert een SCons-command voor de gegenereerde header en koppelt de
include-directory aan de build-omgevingen. De command-action schrijft de
header wanneer die als compile-afhankelijkheid nodig is; op dat moment is de
LDF-grafiek beschikbaar. De publieke HSBuildInfo-header includeert deze
gegenereerde header, zodat compilatie van code die HSBuildInfo gebruikt op
de header-generatie wacht.

Een project activeert HSBuildInfo door de library als dependency te
installeren en de publieke header in toepassingscode te includen. Daarmee
wordt HSBuildInfo door LDF geselecteerd en wordt het manifestscript
geactiveerd; een handmatig include-pad voor de gegenereerde header is niet
nodig. De firmwareversie staat centraal in de projectoptie
`custom_hsbuildinfo_firmware_version`; de projectnaam kan met
`custom_hsbuildinfo_project_name` worden ingesteld en valt anders terug op
de directorynaam van het project.
Dependencies van modules blijven in hun bestaande PlatformIO-manifests of
projectconfiguratie staan; versies worden niet opnieuw gekopieerd naar
build flags of runtimecode.

Het buildscript registreert de header-target tijdens de PlatformIO
buildvoorbereiding. De target wordt uitgevoerd voordat een C++-bronbestand
dat de publieke HSBuildInfo-header gebruikt wordt gecompileerd. De
include-directory wordt vanuit de SCons-omgeving toegevoegd. Alle paden
worden afgeleid van de PlatformIO-omgeving en opgeloste library-locaties,
niet van een vaste Windows- of Unix-werkdirectory.

## Ontwerpkeuzes

| Onderwerp | Keuze | Reden |
|---|---|---|
| Semantische moduleversie | `library.json` van de opgeloste module | Bestaande, centrale modulemetadata; geen duplicatie of URL-gokwerk |
| Modulecommit en dirty state | Git van de opgeloste modulebron | Legt de werkelijk aanwezige code en lokale wijzigingen vast |
| Moduleset | PlatformIO LDF-grafiek voor de environment | Sluit beschikbare maar niet geselecteerde libraries uit |
| Onbekende dirty status | Expliciete `Unknown`-waarde | Voorkomt dat ontbrekende informatie als clean wordt gezien |
| Buildscriptactivatie | PlatformIO `build.extraScript` | Script wordt met de library meegeleverd en via het manifest geactiveerd |
| Headerlocatie | Environment-builddirectory | Houdt gegenereerde informatie buiten onderhouden bronbestanden |
| Runtimegegevens | `constexpr` records en vaste pointers | Geen onnodige heapallocatie of stringkopieën |
| Logging | Geen logging-API | Presentatie blijft de verantwoordelijkheid van de applicatie |
| Reproduceerbare tijd | `SOURCE_DATE_EPOCH` indien ingesteld | Maakt datum/tijd deterministisch zonder normale builds te beperken |
