2.4.11 (2026-12-15)
===================

Voor een volledig overzicht van alle commits, zie :release:`v2.4.11`.

Upgrade informatie
------------------

Post-upgrade aandachtspunten
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Voor technisch beheerders
^^^^^^^^^^^^^^^^^^^^^^^^^

* [:gh:`3298`]: Er is een nieuwe, optionele omgevingsvariabele
  ``ZGW_ADMIN_SHOW_ESUITE_COMPAT_NAAM``. U hoeft hier niets mee te doen: als u
  de variabele niet instelt, verandert er niets.

  Als u merkt dat de pagina van een zaaktypeconfiguratie in de beheeromgeving
  te traag laadt, kunt u de variabele op ``False`` zetten. De pagina haalt dan
  niet langer elk resultaattype uit de Catalogi API op, en het veld "Externe
  naam (eSuite)" toont "Niet van toepassing".

Beveiligingsverbeteringen
-------------------------

* [:gh:`3295`]: Python package ``django`` is bijgewerkt van ``5.2.18`` naar
  ``5.2.20`` vanwege meerdere beveiligingsproblemen (hoog tot laag). Voor Open
  Inwoner is de impact laag: van toepassing zijn twee informatielekken in de
  admin, die alleen door ingelogde beheerders misbruikt konden worden, en een
  mogelijk overmatig geheugengebruik bij het uploaden van bestanden.

Bugfixes
--------

* [:gh:`2915`]: Correcte detectie van het bestandstype bij uploads in
  Samenwerkingen.
* [:gh:`2992`]: Broodkruimelpad toegevoegd aan de inbox.
* [:gh:`3147`]: De 'Mijn afspraken'-plugin op de homepage en de pagina 'Mijn
  afspraken' tonen geen foutpagina meer als Qmatic niet bereikbaar is of een
  fout teruggeeft.
* [:gh:`3202`]: Persoonsgegevens uit de BRP (naam en adres) werden alleen bij
  de eerste keer inloggen met DigiD opgehaald. Wijzigingen in de BRP, zoals een
  verhuizing of naamswijziging, werden daarna niet meer overgenomen in het
  profiel. Dit is nu aangepast, zodat deze gegevens bij elke keer inloggen
  opnieuw uit de BRP worden opgehaald.
* [:gh:`3298`]: De zaaktypeconfiguratie in de beheeromgeving kon erg traag
  laden, omdat voor het veld "Externe naam (eSuite)" elk resultaattype uit de
  Catalogi API wordt opgehaald. Dat veld is alleen nuttig bij gebruik van de
  eSuite, maar de verzoeken werden voor elke ZGW-backend gedaan, wat vooral
  merkbaar is als de Catalogi API traag is of een zaaktype veel resultaattypen
  heeft. Met de nieuwe omgevingsvariabele
  ``ZGW_ADMIN_SHOW_ESUITE_COMPAT_NAAM=False`` worden deze verzoeken
  overgeslagen en toont het veld "Niet van toepassing". Standaard verandert er
  niets: de variabele staat aan, het uitzetten is opt-in.

Onderhoud
---------

* [:gh:`3022`]: ``virtualenv`` (ontwikkelomgeving) bijgewerkt van ``21.4.1``
  naar ``21.14.5``.
* [:gh:`3061`]: ``werkzeug`` (ontwikkelomgeving) bijgewerkt van ``3.1.3`` naar
  ``3.1.9`` en ``shell-quote`` (frontend build) van ``1.10.0`` naar ``1.12.0``.

2.4.10 (2026-11-24)
===================

Voor een volledig overzicht van alle commits, zie :release:`v2.4.10`.

.. note::

   Deze release bevat beveiligingsupdates. We adviseren u zo snel mogelijk te
   upgraden. Na de upgrade worden alle gebruikers eenmalig uitgelogd, zie
   **Deployment aandachtspunten**.

Beveiliging
-----------

* [:gh:`3230`]: Gegevens in de Redis-caches (waaronder sessies) worden nu
  ondertekend met de ``SECRET_KEY`` (`GHSA-5px8-8m93-gmgr
  <https://github.com/maykinmedia/open-inwoner/security/advisories/GHSA-5px8-8m93-gmgr>`_).
  Voorheen werden deze gegevens met ``pickle`` opgeslagen en zonder controle
  weer ingelezen. Een partij die naar Redis kon schrijven, kon daardoor in
  theorie code laten uitvoeren door de applicatie. De handtekening wordt nu
  gecontroleerd voordat de gegevens worden ingelezen. Gegevens zonder geldige
  handtekening worden genegeerd en gelogd met een waarschuwing
  (``cache_signature_invalid``), en geteld in de OpenTelemetry-metric
  ``oip.cache.signature_invalid``.

  Het risico is laag: alleen partijen met netwerktoegang tot Redis konden dit
  misbruiken, en in een gebruikelijke installatie zijn dat alleen vertrouwde
  partijen. Zie de nieuwe documentatiepagina `Securing Redis
  <https://docs.openinwoner.nl/en/v2.4.10/configuration/04_redis.html>`_ voor
  aanbevelingen om Redis af te schermen.
* [:gh:`3169`]: Strengere controle van geüploade bestanden. Het bestandstype
  dat de browser opgeeft kan door een gebruiker worden vervalst, waardoor
  bijvoorbeeld een SVG- of HTML-bestand als afbeelding kon worden geüpload:

  * Bij uploads (o.a. bij berichten, acties en samenwerkingen) moet ook het
    bestandstype dat bij de extensie hoort zijn toegestaan; gecomprimeerde
    bestanden (bv. ``.txt.gz``) worden geweigerd.
  * Bij het uploaden van een document bij een zaak wordt het ``formaat`` in de
    Documenten API afgeleid van de extensie, in plaats van van het opgegeven
    bestandstype.
  * Documenten, bijlagen bij acties en berichten in de inbox worden altijd als
    download aangeboden en niet meer in de browser geopend.

Deployment aandachtspunten
--------------------------

* [:gh:`3230`]: Na de upgrade worden alle gebruikers eenmalig uitgelogd, omdat
  de gegevens in de cache (waaronder sessies) een nieuw formaat hebben. Om
  dezelfde reden worden geblokkeerde inlogpogingen gereset. Oude cache-items
  blijven in Redis staan tot ze verlopen (maximaal ongeveer een dag).
* [:gh:`3230`]: Stel bij het wijzigen van de ``SECRET_KEY`` voortaan altijd de
  vorige waarde in als ``SECRET_KEY_FALLBACK``. Anders negeert de applicatie
  alle gecachte gegevens die met de oude sleutel zijn ondertekend: alle
  gebruikers worden uitgelogd en de caches worden opnieuw opgebouwd.
* [:gh:`3230`]: We raden aan een alert in te stellen op een stijging van de
  metric ``oip.cache.signature_invalid`` buiten een geplande wijziging van de
  ``SECRET_KEY``. Dit kan erop wijzen dat iemand naar Redis schrijft, of dat
  processen die dezelfde Redis-database gebruiken een verschillende
  ``SECRET_KEY`` hebben.

Nieuwe features
---------------

* [:gh:`3193`]: Er wordt nu gelogd waarom het downloaden van een document van
  een zaak is geweigerd. De nieuwe OpenTelemetry metric
  ``oip.cases.document_download_refusals`` telt deze weigeringen per reden.

Bugfixes
--------

* [:gh:`3193`]: Verbeteringen bij het downloaden van documenten van een zaak:

  * Downloaden geeft niet langer een foutmelding (of een HTML-bestand in plaats
    van het document) wanneer de Documenten API of een tussenliggende gateway
    het bestand gecomprimeerd (bijv. gzip) verstuurt. De bestandsgrootte wordt
    nu gecontroleerd op de gedecomprimeerde inhoud in plaats van op de
    ``Content-Length`` header. Als een document echt niet gedownload kan
    worden, ziet de gebruiker nu de foutmelding op de zaakpagina in plaats van
    een gedownload HTML-bestand.
  * Als de Documenten API niet bereikbaar is of een serverfout geeft, ziet de
    gebruiker nu op de zaakpagina dat het document tijdelijk niet gedownload
    kan worden, in plaats van een "pagina niet gevonden"-melding.
  * Documenten waarvan het formaat geen geldig MIME-type is, worden nu
    aangeboden als ``application/octet-stream``, in plaats van met een
    ongeldige ``Content-Type`` header of een serverfout.
  * Documenten met een bestandsnaam met bijzondere tekens (bijv. ``€`` of
    aanhalingstekens) worden nu gedownload met de juiste bestandsnaam, in
    plaats van in de browser geopend.
* [:gh:`3197`]: Handelingen van gebruikers op de website werden na een eerdere
  update niet meer doorgegeven aan Siteimprove. De koppeling is hersteld, zodat
  Siteimprove de handelingen weer correct meet.
* [:gh:`3218`]: De metric ``oip.accounts.user_count`` herstelt zich nu vanzelf
  nadat de databaseverbinding is weggevallen. Voorheen bleef de applicatie na
  bijvoorbeeld een herstart van de database elke minuut de foutmelding
  ``connection already closed`` loggen, totdat de applicatie zelf werd
  herstart.
* [:gh:`3092`]: Notificaties die direct door de webhook worden afgerond
  (bijv. bij een ongeldig schema of een niet-geabonneerd kanaal) worden nu
  ook opgeschoond.
* [:gh:`2973`]: De keuzelijst bij het uploaden van documenten toont alleen nog
  de omschrijving van het informatieobjecttype (zonder catalogus-URL).

2.4.9 (2026-10-29)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.4.9`.

Beveiliging
-----------

* [:gh:`3054`]: De pop-ups van locaties op de kaart binnen de CMS plugin
  "Product Location" worden nu opgebouwd uit DOM-elementen in plaats van uit
  HTML-tekst. Voorheen werden de gegevens van een locatie (zoals de naam) als
  HTML in de pop-up geplaatst, wat ondanks het escapen ruimte liet voor XSS.
  De locatiegegevens konden alleen door beheerders worden toegevoegd, en
  vereiste verder dat de plugin was geactiveerd.

Bugfixes
--------

* [:gh:`3143`]: De PDF-exports van de jaaropgave en de maandspecificatie
  (uitkeringen) waren hun opmaak verloren. De opmaak is hersteld.
* [:gh:`3131`, :gh:`3148`]: De weergave van balie-afspraken in de tegels van
  de 'Mijn afspraken'-plugin op de homepage is verbeterd: de titel toont nu de
  naam van de dienst (zoals 'Paspoort') in plaats van de algemene titel van de
  afspraak, en tussen de tijd en de locatie staat nu een spatie.
* [:gh:`3164`]: Op de CMS pagina 'Mijn afspraken' liep de tekst van de link om een
  afspraak te wijzigen of te annuleren buiten de kaart. De linktekst is
  ingekort tot "Wijzig of annuleer".

Onderhoud
---------

* [:gh:`3017`]: ``PyJWT`` bijgewerkt van ``2.13.0`` naar ``2.15.1``.
* [:gh:`3020`]: ``urllib3`` bijgewerkt van ``2.7.0`` naar ``2.8.0``.
* [:gh:`3063`]: ``geopy`` bijgewerkt van ``2.2.0`` naar ``2.5.0``.

2.4.8 (2026-10-26)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.4.8`.

.. note::

   Dit is een hotfix-release met beveiligingsupdates voor een aantal
   afhankelijkheden. We adviseren u zo snel mogelijk te upgraden.

Beveiliging
-----------

* [:gh:`3119`]: ``certifi`` is bijgewerkt naar versie ``2026.10.19``. Hiermee
  zijn de gecompromitteerde emSign-rootcertificaten verwijderd uit de lijst met
  vertrouwde certificaten (`GHSA-6q48-6c7w-9gw2
  <https://github.com/advisories/GHSA-6q48-6c7w-9gw2>`_). Het algemene
  aanvalsscenario is een adversary-in-the-middle-aanval, waarbij een aanvaller
  zich voordoet als een externe dienst waarmee Open Inwoner verbinding maakt.
  Een via deze roots uitgegeven certificaat alleen is daarvoor niet voldoende:
  de aanvaller moet ook het netwerkverkeer tussen Open Inwoner en die dienst
  kunnen onderscheppen of omleiden. In een gebruikelijke configuratie schatten
  wij de kans daarop laag in.
* [:gh:`3122`]: ``pillow`` bijgewerkt naar ``13.0.0``.
* ``djangorestframework`` bijgewerkt naar ``3.18.3``.
* [:gh:`3134`]: ``brotli`` bijgewerkt naar ``1.2.1``.
* [:gh:`3025`]: ``Django`` bijgewerkt naar ``5.2.18``.

Deployment aandachtspunten
--------------------------

* [:gh:`3119`]: Na de upgrade worden certificaten die zijn uitgegeven onder een
  emSign-root niet langer vertrouwd. Controleer na de upgrade of de verbindingen
  met externe diensten (zoals ZGW-API's, Haal Centraal, Open Klant en
  e-mail/SMS-providers) nog werken. Mocht een dienst een certificaat gebruiken
  dat onder een emSign-root valt, dan moet de beheerder van die dienst het
  certificaat laten vervangen.

Onderhoud
---------

* [:gh:`3119`]: ``certifi`` bijgewerkt van ``2025.11.12`` naar ``2026.10.19``.

2.4.7 (2026-10-14)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.4.7`.

.. note::

   Deze release bevat een beveiligingsupdate voor de editor die beheerders en
   redacteuren gebruiken. We adviseren u zo snel mogelijk te upgraden.

Beveiliging
-----------

* ``maykin-django-prosemirror`` is bijgewerkt naar versie ``0.12.0``. Deze
  versie bevat een fix voor de kwetsbaarheid `GHSA-c8x8-7fp4-3x9w
  <https://github.com/advisories/GHSA-c8x8-7fp4-3x9w>`_ (CVE-2026-104847) in
  ``prosemirror-view``: wanneer een gebruiker door een kwaadwillende
  aangeleverde HTML in een ProseMirror-editor plakt, kan JavaScript van die
  kwaadwillende worden uitgevoerd in het browservenster met de editor.

  Alleen beheerders en redacteuren lopen risico: de editor wordt alleen in de
  beheeromgeving en het CMS gebruikt.

Bugfixes
--------

* [:gh:`3059`]: In de structuurweergave van het CMS toonde de keuzelijst voor
  het toevoegen van een plugin alleen de tekstplugin. Bij placeholders die de
  tekstplugin niet toestaan bleef de keuzelijst leeg, bij de overige werd
  direct een tekstplugin toegevoegd. Alle plugins die een placeholder toestaat
  zijn nu weer beschikbaar.
* [:gh:`3075`]: Apphook-pagina's (zoals 'Samenwerken' en 'Mijn profiel')
  konden in de bewerkmodus niet naar de structuurmodus worden geschakeld of
  worden gepubliceerd: de toolbar toonde alleen 'Maken'. Dit is hersteld.
* [:gh:`3088`]: Het aanmaken van een pagina via de wizard van het CMS mislukte
  na het kiezen van het soort pagina met een foutmelding (``TypeError``). Dit
  is hersteld door ``django-formtools`` bij te werken.

Onderhoud
---------

* ``maykin-django-prosemirror`` bijgewerkt naar versie ``0.12.0``.
* [:gh:`3088`]: ``django-formtools`` bijgewerkt van ``2.3`` naar ``2.7``.

2.4.6 (2026-10-06)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.4.6`.

.. warning::

   Deze release bevat een beveiligingsupdate. Werk zo snel mogelijk bij, en volg
   daarna de stappen onder **Deployment aandachtspunten** om bestaande uploads op
   misbruik te controleren.

Beveiliging
-----------

* ``maykin-django-prosemirror`` is bijgewerkt naar versie ``0.11.0``. Hiermee
  is een kwetsbaarheid in de afbeeldingsendpoints van de editor
  (``/prosemirror/filer-image-upload/``) opgelost. Voorheen kon iedere
  ingelogde gebruiker, dus ook een inwoner of bedrijf ingelogd via DigiD of
  eHerkenning:

  * bestanden van elk type uploaden, waaronder HTML- en SVG-bestanden met
    JavaScript. Deze werden als publieke afbeelding opgeslagen en vanuit
    ``/media/`` geserveerd, wat kon leiden tot stored XSS op het domein van
    Open Inwoner;
  * de metadata van iedere filer-afbeelding opvragen, ook van privé
    afbeeldingen;
  * de naam, beschrijving en het bijschrift van iedere filer-afbeelding
    wijzigen.

  De endpoints zijn nu alleen beschikbaar voor medewerkers (staff) met de
  juiste filer-permissies, en uploads worden gecontroleerd op het bestandstype.
  Alle installaties vanaf versie ``2.0.0`` zijn kwetsbaar, ongeacht de
  configuratie.

Deployment aandachtspunten
--------------------------

* **Controleer na het bijwerken de bestaande afbeeldingen op misbruik.** Voer
  hiervoor het volgende commando uit:

  .. code-block:: bash

      python src/manage.py check_filer_images

  Het commando controleert alle filer-afbeeldingen en geeft elke afbeelding een
  oordeel:

  * ``SUSPICIOUS``: moet bekeken worden. Het bestand is geen afbeelding
    (bijvoorbeeld HTML), het is een SVG met scripts, event handlers of
    ingebedde data, het zou met een ander content type dan een afbeelding
    worden geserveerd, of het wordt om een andere reden door de
    uploadvalidatie geweigerd.
  * ``UNCHECKED``: het bestand bestaat, maar kon niet worden gelezen
    (bijvoorbeeld door een fout in de opslag). Voer het commando later opnieuw
    uit.
  * ``NOTE``: zou nu niet als upload worden geaccepteerd, maar kan geen code
    uitvoeren, zoals een SVG zonder scripts, een beschadigde afbeelding of een
    bestand dat ontbreekt in de opslag. Ook afbeeldingen die verder in orde
    zijn, maar zijn geüpload door iemand die nu geen actieve medewerker is.
  * ``OK``: voldoet aan de uploadvalidatie en is geüpload door een actieve
    medewerker.

  Standaard toont het commando een tabel met alleen de afbeeldingen die
  aandacht nodig hebben, de ernstigste eerst, met per afbeelding het ID, de
  uploaddatum, de uploader, de bestandsnaam, de reden en een link naar de
  admin. De samenvatting wordt naar stderr geschreven. Met ``--all`` worden ook
  de afbeeldingen getoond die in orde zijn. Gebruik ``--format csv --output
  <bestand>`` voor een volledig overzicht van alle afbeeldingen, inclusief de
  URL van het bestand. Kan het commando de admin- en bestands-URL's niet
  volledig maken, geef dan het domein mee met
  ``--base-url https://<domein>/``.

  Het commando eindigt met exitcode ``3`` als er verdachte afbeeldingen zijn,
  en anders met exitcode ``4`` als er afbeeldingen niet konden worden
  gecontroleerd. Exitcode ``1`` betekent dat het commando is mislukt.

  **Alleen als de virusscan (ClamAV) is ingeschakeld** in de algemene
  configuratie, kunt u de afbeeldingen daarnaast op virussen scannen. Geef
  hiervoor de validator van Open Inwoner mee aan hetzelfde commando:

  .. code-block:: bash

      python src/manage.py check_filer_images \
          --validator open_inwoner.utils.virus_scan.filer_image_virus_validator

  Geïnfecteerde afbeeldingen, en afbeeldingen die niet konden worden gescand,
  worden dan als ``SUSPICIOUS`` gemarkeerd, met de naam van het virus of de
  foutmelding als reden. Gebruik ``--validator`` alleen als de virusscan is
  ingeschakeld en ClamAV bereikbaar is: anders stopt het commando met een
  foutmelding (bijvoorbeeld ``CommandError: Virus scanning is not enabled in
  the site configuration.``) en exitcode ``1``, zonder rapport. Valt ClamAV
  tijdens het controleren weg, dan worden alle afbeeldingen die daarna nog
  worden gecontroleerd als ``SUSPICIOUS`` gemarkeerd, met de reden
  ``Could not be scanned: ...``. Herstel in dat geval de verbinding met ClamAV
  en voer het commando opnieuw uit.

  ``check_filer_images`` controleert alleen afbeeldingen. Scan met de virusscan
  ingeschakeld ook alle overige filer-bestanden:

  .. code-block:: bash

      python src/manage.py scan_filer_files

  Als er geen virussen worden gevonden, toont dit
  ``Scanned N items and no viruses found``. Anders toont het per bestand het
  ID, de bestandsnaam, de URL en het resultaat van de scan, en eindigt het
  commando met exitcode ``1``. Is de virusscan niet ingeschakeld of is ClamAV
  niet bereikbaar, dan eindigt het met exitcode ``2``.

  Bekijk vervolgens alle afbeeldingen met ``SUSPICIOUS`` en ``UNCHECKED``:

  * Open deze bestanden **niet** in een browser waarin u bent ingelogd op
    Open Inwoner, ook niet via de link naar het bestand in de admin. Download
    ze bijvoorbeeld met ``curl -o <bestand> <URL>`` (zonder sessiecookie) en
    bekijk ze in een teksteditor.
  * Bij SVG-bestanden: let op ``<script>``-elementen, event handlers (zoals
    ``onload=`` of ``onclick=``), ``javascript:``-links, ``<foreignObject>``,
    ``<iframe>``, ingebedde HTML en verwijzingen naar externe bronnen.
  * Bij niet-afbeeldingen: controleer wat voor bestand het werkelijk is
    (bijvoorbeeld met ``file <bestand>``). HTML-, JavaScript- en andere
    bestanden die geen echte afbeelding zijn, horen hier niet thuis.
  * Bestanden die via de editor zijn geüpload, staan in de filer-admin onder
    "Unsorted Uploads" en hebben de uploadende gebruiker als eigenaar. Een
    eigenaar die geen medewerker (staff) is, wijst op misbruik.

  Verwijder bestanden die geen echte afbeelding zijn via de filer-admin en
  controleer of ze ook uit de opslag (``MEDIA_ROOT/filer_public/``) en uit een
  eventuele CDN of cache zijn verwijderd. Controleer ook de access logs op
  ``POST``- en ``PATCH``-verzoeken naar ``/prosemirror/filer-image-upload/``
  en op onverwacht gewijzigde namen, beschrijvingen en bijschriften van
  afbeeldingen. Zijn er aanwijzingen dat een beheerder een geüpload bestand
  heeft geopend, beschouw dat account dan als gecompromitteerd: beëindig de
  sessies, reset het wachtwoord en de 2FA, en roteer de geheimen die in de
  admin zichtbaar zijn.
* Uploaden en bewerken van afbeeldingen in de editor is nu beperkt tot
  medewerkers (staff) met de permissies ``filer.add_image`` (uploaden) en
  ``filer.change_image`` (bewerken). Zorg dat de groepen van redacteuren die
  producten en categorieën beheren deze permissies hebben.
* In de editor kunnen alleen nog JPEG-, PNG-, GIF- en WebP-afbeeldingen van
  maximaal 10 MiB worden geüpload. De inhoud van het bestand moet passen bij
  de extensie. SVG-bestanden kunnen niet meer via de editor worden geüpload.

Nieuwe features
---------------

* Nieuw management commando ``scan_filer_files``, dat alle filer-bestanden
  (inclusief afbeeldingen) met de bestaande ClamAV-integratie op virussen
  scant.
* Nieuwe validator ``open_inwoner.utils.virus_scan.filer_image_virus_validator``
  voor het commando ``check_filer_images``, die afbeeldingen met de bestaande
  ClamAV-integratie op virussen scant.

Onderhoud
---------

* ``maykin-django-prosemirror`` bijgewerkt naar versie ``0.11.0``.

2.4.5 (2026-09-29)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.4.5`.

Bugfixes
--------

* [:gh:`2878`]: Een via het contactformulier gestelde vraag (OpenKlant2) werd
  niet getoond op de 'Mijn vragen'-pagina als het aanmaken van de interne taak
  mislukte, omdat de vragencache dan niet werd ververst. De vraag wordt nu
  geregistreerd en de cache ververst, ongeacht of het aanmaken van de interne
  taak slaagt. Fouten bij het aanmaken van de interne taak en bij het
  registreren van een vraag worden nu gelogd.

2.4.4 (2026-09-28)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.4.4`.

Deployment aandachtspunten
--------------------------

* [:gh:`2847`]: ``django-cms`` is bijgewerkt van ``4.1.10`` naar ``5.0.11``
  (nieuwe major versie). Controleer na de upgrade of CMS-pagina's, de
  paginaboom en het bewerken/publiceren van pagina's in het beheerscherm
  correct werken. Herbouw daarnaast de zoekindex
  (``python src/manage.py search_index --rebuild``), zodat paginatitels in de
  zoekresultaten correct worden weergegeven.
* [:gh:`2831`] / [:gh:`2832`]: De webserver wordt niet langer met
  ``--lazy-apps`` gestart, zodat OpenTelemetry nu ook voor de webcontainer
  werkt. Daarnaast wordt de standaard ``OTEL_SERVICE_NAME`` per rol
  (``openinwoner-web``, ``openinwoner-celery-worker``,
  ``openinwoner-celery-beat``, ``openinwoner-celery-monitor``) nu daadwerkelijk
  gezet in plaats van één generieke ``openinwoner``. Dashboards of alerts die
  filteren op de service-naam ``openinwoner`` moeten mogelijk worden aangepast.

Nieuwe features
---------------

* [:gh:`2784`]: Parallelle ZGW-verzoeken (o.a. het ophalen en resolven van
  zaken, formulieren en het opwarmen van de ZGW-cache) respecteren nu
  daadwerkelijk de ingestelde timeout: taken die bij het verstrijken van de
  timeout nog niet zijn gestart worden geannuleerd in plaats van alsnog
  uitgevoerd, en resultaten van taken die net na de timeout klaar zijn worden
  niet langer weggegooid.

Bugfixes
--------

* [:gh:`2807`]: Bij een statusnotificatie voor een zaak met meerdere
  betrokkenen werd de verwerking voor alle gebruikers afgebroken zodra één
  gebruiker zich had afgemeld voor notificaties. Afgemelde gebruikers worden
  nu overgeslagen.
* [:gh:`2852`]: Het toevoegen, wijzigen of verwijderen van niet-standaard
  digitale adressen (e-mail/telefoon) in het profiel werd niet doorgezet naar
  OpenKlant. Dit is hersteld.
* [:gh:`2793`]: De synchronisatie vanuit OpenKlant kon een ``IntegrityError``
  geven wanneer het oude standaard e-mailadres of telefoonnummer was
  verwijderd en OpenKlant tegelijkertijd een ander adres als standaard had
  aangewezen.
* [:gh:`2776`]: ``RenderableTag`` is beveiligd tegen template-injectie:
  argumentwaarden worden niet langer in de template-broncode geïnterpoleerd
  maar via de template-context doorgegeven.
* [:gh:`2789`]: Fouten bij het resolven van gerelateerde ZGW-objecten (rol,
  zaaktype, status, statustype, resultaat, resultaattype) worden nu per object
  gelogd en gerapporteerd. Ook zoekresultaten melden deze fouten nu, zodat een
  onvolledig resultaat de waarschuwingsbanner toont.
* [:gh:`2786`]: De cache-sleutel voor zaken van bedrijven houdt nu rekening met
  de instelling ``use_openzaak_120_params``; voorheen werden na het wijzigen van
  deze instelling tot het verlopen van de cache nog zaken getoond die met de
  oude parameters waren opgehaald.
* [:gh:`2847`]: Paginatitels van CMS-pagina's werden na de ``django-cms``
  upgrade inclusief paginapad (bijv. ``Foo (/foo)``) geïndexeerd en zo in de
  zoekresultaten getoond. Dit is gecorrigeerd.
* [:gh:`2594`]: Verbeterde foutafhandeling in de setup-configuration stappen
  voor Open Zaak en OpenKlant2. In de Docker Compose-setup wacht de
  ``web``-service nu tot ``setup_configuration`` succesvol is afgerond.
* [:gh:`2747`]: De pijl in de "Ga naar"-plugin wordt nu via flexbox uitgelijnd
  in plaats van met absolute positionering.
* [:gh:`2957`]: De ruimte tussen de vraag- en antwoordsecties op de
  vraagdetailpagina is verkleind.

Onderhoud
---------

* [:gh:`2847`]: ``django-cms`` bijgewerkt naar versie ``5.0.11``.
* [:gh:`2625`]: ``django-treebeard`` bijgewerkt naar versie ``5.3.1``
  (voorheen ``4.4``). De beheerschermen voor categorieën en vragenlijsten en
  het in-/uitklappen van de boomstructuur in het beheer zijn hierop aangepast.
* [:gh:`2174`]: PDF-export maakt nu gebruik van de PDF-rendering uit
  ``maykin-common`` (bijgewerkt naar ``0.21.0``) in plaats van ``weasyprint``
  direct; ``weasyprint`` is daarmee bijgewerkt naar ``70.0``.
* [:gh:`2868`]: ``djangorestframework`` bijgewerkt naar versie ``3.18.0``.
* [:gh:`2819`]: ``sqlparse`` bijgewerkt naar versie ``0.6.0``.
* [:gh:`2810`]: ``tablib`` bijgewerkt naar versie ``3.10.0``.
* [:gh:`2747`]: ``@open-inwoner/design-tokens`` bijgewerkt naar versie ``0.0.33``.

2.4.3 (2026-08-11)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.4.3`.

Nieuwe features
---------------

* [:gh:`2736`]: De 'Mijn vragen'-pagina's zijn versneld door contactmomenten
  parallel op te halen (eSuite), klantcontacten server-side te filteren op
  partij (OpenKlant) en listings/resolved contactmomenten/partij-uuid te
  cachen; een onvolledig resultaat toont nu een waarschuwingsbanner met
  retry-link in plaats van alleen een foutmelding.

2.4.2 (2026-08-10)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.4.2`.

Bugfixes
--------

* [:gh:`2735`]: Onvolledige zakenlijsten (door een timeout of fetch-/ resolutiefout bij
  het ophalen) worden nu herkend en gemeld in plaats van stilzwijgend als 'geen zaken'
  getoond. De zakenlijst, de zaken-plugin en de zoekfunctie tonen bij een onvolledig
  resultaat een waarschuwing en proberen automatisch opnieuw zaken op te halen, met een
  handmatige retry-link als dat niet lukt.
* [:gh:`2728`]: Links in ProseMirror-tekstvelden (bijv. FAQ-antwoorden,
  categorie- en productbeschrijvingen) staan nu alleen nog http(s)-, mailto-,
  tel- of relatieve/fragment-URL's toe bij het renderen.
* [:gh:`2623`]: Het vraagveld in het admin-overzicht van
  ``QuestionnaireStepAdmin`` wordt nu correct geëscaped.
* [:gh:`2745`]: Een homepage-plugin met ``hx-trigger="load"`` (zoals 'Mijn
  Zaken') kon na terug/vooruit-navigatie via de back/forward cache (bfcache)
  blijven hangen op de laadanimatie, omdat het ``load``-event dan niet
  opnieuw afgaat. De pagina wordt nu automatisch herladen wanneer dit
  gebeurt.
* [:gh:`2745`]: Een formulierkaart op de homepage zonder vervolglink
  herlaadde de pagina bij een klik (leeg ``href``). Deze wordt nu als
  niet-interactief weergegeven.
* [:gh:`2765`]: Taakparameters voor de notificatie-collectors (in de context
  van plannen/acties) bevatten een niet-serialiseerbaar argument, wat in
  productie een fout gaf maar in tests onopgemerkt bleef. Hersteld.
* [:gh:`2764`]: De geconfigureerde service-timeout wordt nu ook toegepast op
  de OpenKlant2-client; voorheen werd geen timeout doorgegeven aan
  verzoeken.
* [:gh:`2740`]: Ruimte tussen de kop en het statuslabel in de filterpopup
  hersteld.
* [:gh:`2733`]: Enkele CMS-beheerteksten (bijv. bij het verwijderen van een
  pagina) werden door een upstream vertaalfout in ``django-cms`` in het Duits
  weergegeven i.p.v. het Nederlands. Deze teksten worden nu lokaal
  overschreven met de juiste Nederlandse vertaling.
* [:gh:`2736`]: Een niet-gevonden vraag- of contactmoment-uuid gaf een
  500-fout in plaats van een 404 bij het doorverwijzen vanuit een
  klantcontactmoment-notificatie en bij het opzoeken van een vraag in
  OpenKlant.

Onderhoud
---------

* [:gh:`2759`]: ``Django`` bijgewerkt naar versie ``5.2.17``.
* [:gh:`2731`]: ``leaflet`` bijgewerkt naar versie ``1.9.4`` (voorheen
  ``1.7.1``); de verouderde, ongebruikte vendored ``_leaflet.scss`` is
  verwijderd.
* ``cryptography`` bijgewerkt naar versie ``50.0.0``, ``pillow`` naar
  ``12.3.0`` en ``pyopenssl`` naar ``26.4.0``.
* Frontend dependencies bijgewerkt, o.a. ``vitest``, ``immutable`` en ``shell-quote``.
* ``maykin-django-prosemirror`` bijgewerkt naar versie ``0.9.0``.

2.4.1 (2026-07-22)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.4.1`.

Bugfixes
--------

* ``maykin-common`` bijgewerkt naar ``0.20.1``; dit verhelpt 500-fouten
  bij healthchecks op Kubernetes.

2.4.0 (2026-07-20)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.4.0`.

Deployment aandachtspunten
--------------------------

* [:gh:`2476`]: De omgevingsvariabelen ``ZGW_CASE_LIST_NUM_WORKERS``,
  ``ZGW_CASE_LIST_FETCH_TIMEOUT``, ``CACHE_ZGW_ZAKEN_TIMEOUT`` en
  ``CACHE_ZGW_CATALOGI_TIMEOUT`` worden bij de migratie eenmalig
  rechtstreeks uit de omgeving gelezen om de nieuwe configuratievelden op
  ``OpenZaakConfig``/``ZGWApiGroupConfig`` te initialiseren. Laat deze
  variabelen staan tot na de migratie; ze kunnen daarna worden verwijderd,
  waarna de waarden alleen nog via de beheeromgeving instelbaar zijn.
* [:gh:`1900`]: De omgevingsvariabele ``ZGW_LIMIT_NOTIFICATIONS_FREQUENCY``
  is vervallen. Anders dan bij de ZGW-verbindingsparameters hierboven wordt
  een eventueel aangepaste waarde niet automatisch overgenomen: het nieuwe
  veld ``OpenZaakConfig.notification_frequency_limit`` krijgt altijd de
  standaardwaarde van 900 seconden. Was deze omgevingsvariabele aangepast,
  stel de gewenste waarde na de upgrade opnieuw in via de beheeromgeving.
* [:gh:`1900`]: Webhooknotificaties worden niet langer synchroon in het
  request verwerkt, maar eerst opgeslagen als ``NotificationRecord`` en
  daarna via Celery afgehandeld. Een draaiende Celery-worker is dus
  vereist voor de verwerking van notificaties; zonder worker stapelen
  onverwerkte records zich op. Retentietermijnen en maximale
  payload-grootte zijn instelbaar via de beheeromgeving
  (``NotificationProcessingConfig``).
* [:gh:`1900`]: Een nieuwe periodieke Celery-taak ('Opschonen
  notificatieberichten', dagelijks om 03:00) ruimt oude
  ``NotificationRecord``-rijen op. Dit vereist een draaiende celery-beat
  service. Voor handmatig gebruik is ook een management command
  ``prune_notification_records`` beschikbaar.
* [:gh:`2611`, :gh:`2615`]: Deze release bevat datamigraties (rij-voor-rij,
  geen bulkoperaties) die voor elke bestaande gebruiker met een
  e-mailadres of telefoonnummer een ``DigitalAddress``-record aanmaken.
  Houd op installaties met veel gebruikers rekening met een langere
  migratieduur tijdens de deploy.
* [:gh:`2589`]: Nieuwe omgevingsvariabelen ``ELASTICSEARCH_DSL_AUTOSYNC``
  en ``ELASTICSEARCH_DSL_AUTO_REFRESH`` (standaard: ``True``; dit komt
  overeen met het bestaande gedrag). Zet ``ELASTICSEARCH_DSL_AUTOSYNC`` op
  ``False`` wanneer Elasticsearch niet gegarandeerd beschikbaar is, om
  500-fouten bij beheeracties te voorkomen; de zoekindex wordt dan alleen
  bijgewerkt via de periodieke Celery-taak.
* [:gh:`2502`]: Welke documentstatussen zichtbaar zijn voor gebruikers
  ('in bewerking', 'ter vaststelling', 'definitief', 'gearchiveerd') is nu
  instelbaar via ``OpenZaakConfig`` in de beheeromgeving. De
  standaardwaarde ('definitief' en 'gearchiveerd') komt overeen met het
  bestaande gedrag; er is geen actie nodig. Let op: een lege selectie
  schakelt het filteren op status volledig uit, waardoor documenten met
  elke status zichtbaar worden.
* [:gh:`2507`]: De labels op het zaakdetail-dashboard ('Zaaknummer',
  'Zaak ingediend op', 'Besluit genomen op', 'U ontvangt een besluit
  vóór') zijn nu aanpasbaar via ``OpenZaakConfig`` in de beheeromgeving
  (fieldset 'Zaakdetail dashboard labels'). De standaardwaarden komen
  overeen met de bestaande teksten; er is geen actie nodig.
* [:gh:`2662`]: Nieuwe (vervallen) omgevingsvariabele
  ``OIDC_USE_LEGACY_ENDPOINTS`` (standaard: ``True``; dit komt overeen met
  het bestaande gedrag). Hiermee wordt nog steeds de legacy
  per-provider OIDC-callback-URL (bv. ``/digid-oidc/callback/``) als
  ``redirect_uri`` doorgegeven aan de IdP, in plaats van het generieke
  ``/oidc/callback/`` endpoint. Zet deze variabele op ``False`` zodra de
  whitelist bij elke IdP is bijgewerkt naar het generieke endpoint; de
  instelling wordt in een latere release verwijderd.

Nieuwe features
---------------

* Meerdere digitale adressen: gebruikers kunnen meerdere e-mailadressen en
  telefoonnummers beheren en er per type één als primair markeren.

  - [:gh:`2611`]: Nieuw model ``DigitalAddress`` en
    ``User.preferred_address`` toegevoegd als basis voor het beheer van
    meerdere digitale adressen per gebruiker.
  - [:gh:`2615`]: Het telefoonnummer en e-mailadres van de gebruiker worden
    nu gesynchroniseerd met de bijbehorende ``DigitalAddress``; het aparte
    alternatieve telefoonnummerveld is vervangen door een niet-standaard
    ``DigitalAddress``.
  - [:gh:`2612`]: Digitale adressen worden nu in beide richtingen
    gesynchroniseerd met OpenKlant (OpenKlant is bepalend voor adressen die
    daar al bestaan). OTEL-metrics toegevoegd om deze synchronisatie te
    monitoren.
  - [:gh:`2613`]: Digitale adressen worden nu ook gesynchroniseerd met
    eSuite.
  - [:gh:`2593`]: Front-end voor het beheren van meerdere e-mailadressen en
    telefoonnummers op de profielpagina (gedeeltelijke implementatie). Bij
    het verwijderen van een lokaal digitaal adres wordt het bijbehorende
    adres nu ook bij OpenKlant verwijderd.
  - [:gh:`2628`]: Formset voor digitale adressen toegevoegd aan de
    profielbewerkpagina.
  - [:gh:`2656`]: Voorkeursadres (``preferred_address``) toegevoegd aan de
    profielbewerk- en weergavepagina's.
  - [:gh:`2652`]: Alle digitale adressen worden nu getoond op de
    profielweergavepagina, met het standaardadres bovenaan.
  - [:gh:`2691`]: De keuzelijst voor het algemene voorkeursadres ('Voorkeur
    digitaal adres') is weer verwijderd uit het profiel totdat het beoogde
    gebruik is verduidelijkt.
  - ``DigitalAddress`` toegevoegd als inline in de Django admin.
  - [:gh:`2698`]: Het e-mailadres uit registratie wordt nu ook opgeslagen
    als ``DigitalAddress``, zodat het niet leeg blijft op de profielpagina
    en wordt gesynchroniseerd met OpenKlant.
  - [:gh:`2618`]: Bij een API-syncfout tijdens het bewerken van het profiel
    gaat de gebruiker terug naar de bewerkpagina (met foutmelding) i.p.v.
    de detailpagina; eSuite-fouten worden hierbij niet langer stilzwijgend
    onderdrukt.
  - [:gh:`2636`]: E-mailadressen en telefoonnummers worden nu al bij de
    eerste invoer op formaat gevalideerd (voorheen pas nadat het adrestype
    was ingesteld).
  - [:gh:`2508`]: E-mailadressen en telefoonnummers worden genormaliseerd
    voor vergelijking, zodat ze niet onterecht als duplicaat worden
    aangemaakt.
  - [:gh:`2655`]: Formset-brede validatiefouten (bijv. een dubbel adres)
    worden nu getoond onder de 'toevoegen'-knop i.p.v. stilzwijgend
    genegeerd.

* Leestekens in namen toegestaan: namen als ``'t Hart`` worden nu
  geaccepteerd en leiden niet langer tot een validatiefout.

  - [:gh:`2510`]: De validatie van voornaam, tussenvoegsel en achternaam is
    verplaatst van het model naar de formulierlaag, zodat namen met
    leestekens en diakritische tekens vanuit de BRP weer verwerkt kunnen
    worden.

* Omgevingsvariabelen gedocumenteerd: de omgevingsvariabelen die
  beschikbaar zijn voor de configuratie worden nu toegelicht in de
  documentatie.

  - [:gh:`2548`]: ``maykin-common`` bijgewerkt naar ``0.19.0`` en
    ``django-health-check`` naar ``4.4.1``; de lokale ``config()``-wrapper
    is vervangen door ``maykin_common.config``, en omgevingsvariabelen zijn
    gedocumenteerd (zie ``02_env_vars.rst``).

* [:gh:`2676`]: De container-tabel in Mijn Afval toont nu het openbare
  container-ID in plaats van het interne API-ID.
* [:gh:`2669`]: Ophaaldata in Mijn Afval tonen de weekdag nu verkort (bijv.
  'ma' i.p.v. 'maandag').
* [:gh:`2631`]: Ledigingskosten worden nu getoond in Mijn Afval.
* [:gh:`2417`]: Vertalingen en weergavestructuur van de KVK-filiaalkiezer
  verbeterd.
* [:gh:`2476`]: Verbindingsparameters voor ZGW (aantal workers, timeouts,
  cache-timeouts) zijn verplaatst van omgevingsvariabelen naar
  configuratievelden in de admin (``OpenZaakConfig`` /
  ``ZGWApiGroupConfig``), zodat deze per API-groep en zonder herstart
  aangepast kunnen worden. De bijbehorende omgevingsvariabelen zijn
  verwijderd.
* [:gh:`2502`]: Zichtbare documentstatussen (bijv. 'definitief',
  'gearchiveerd') zijn nu configureerbaar via ``OpenZaakConfig``.
* [:gh:`2490`]: Zoekveld voor volledig zaaknummer toegevoegd aan de Mijn
  Zaken-filters.
* [:gh:`2487`]: NL Design System-klasse (``.nl-paragraph``) toegevoegd aan
  ProseMirror-paragrafen.
* [:gh:`2507`]: Labels op het zaakdetail-dashboard (identificatie, start-,
  eind- en verwachte einddatum) zijn nu configureerbaar via
  ``OpenZaakConfig``.
* [:gh:`1900`]: Verwerking van webhooknotificaties is losgekoppeld van de
  ontvangst: binnenkomende notificaties worden eerst duurzaam opgeslagen
  en vervolgens via Celery verwerkt, met locking, retries en opschoning
  van oude records. Bijbehorende admin-omgeving toegevoegd.

Bugfixes
--------
* Vraag bij een zaak correct gekoppeld: een vraag die vanuit een zaak
  gesteld werd, kon in OpenKlant ten onrechte als 'anoniem' geregistreerd
  staan.

  - [:gh:`2663`]: Vragen worden nu aan een zaak gekoppeld via het
    zaak-UUID i.p.v. de identificatie, zodat de koppeling niet verloren
    gaat bij wijzigende identificaties.
  - [:gh:`2663`]: VCR-cassettes voor OpenKlant-tests hersteld.

* Dubbele vestigingen bij eSuite werken weer: als een vestigingsnummer
  meerdere keren voorkwam, gaf eSuite een conflict (409) terug, waardoor
  e-mailadres en telefoonnummer niet opgehaald of aangepast konden worden.

  - [:gh:`2661`]: KvK-nummer en vestigingsnummer worden nu samen
    meegestuurd naar eSuite, zodat gelijke vestigingsnummers niet als
    conflict (409) worden afgewezen.

* Zoeken op zaaknummer respecteert nu de rolconfiguratie: bij het zoeken op
  een volledig zaaknummer werd uitsluitend op het rolfilter van de API
  vertrouwd. Omdat eSuite filterparameters kan negeren, konden de gegevens
  van een zaak in de zoekresultaten zichtbaar worden voor een betrokkene
  zonder de ingestelde rol (``limit_user_visible_cases_to_role``). De zaak
  zelf was niet toegankelijk; het ging om de gegevens in de zoekresultaten.

  - [:gh:`2659`]: De rolcontrole van de zaakdetailpagina wordt nu ook
    toegepast bij het zoeken, zowel in Mijn Zaken als in het algemene
    zoekveld. Kan de rol niet worden opgehaald, dan wordt de zaak niet
    getoond.
  - [:gh:`2665`]: Cachesleutels voor de zakenlijst houden nu rekening met de
    vertrouwelijkheids- en rolconfiguratie, zodat wijzigingen niet meer
    verouderde cache-resultaten tonen.

* [:gh:`2684`]: ``zgw_import_data`` breekt niet langer volledig af bij
  gedeeltelijke API- of database-fouten (de strengere foutafhandeling uit
  :gh:`2581` is teruggedraaid).
* [:gh:`2673`]: Document-eigendom wordt nu afgedwongen bij het downloaden
  van bestanden via de inbox.
* [:gh:`2619`]: Celery health checks zijn gemigreerd naar de
  implementatie uit maykin-common 0.19.0 (de oude implementatie bevatte
  een padfout waardoor de check nooit slaagde).
* [:gh:`2573`]: ProseMirror-tekst miste soms de juiste render-/cms-tags,
  waardoor de ``nl-paragraph``-klasse niet werd toegepast. Hersteld.
* [:gh:`2520`]: Bij een niet-200 response op de zaakdetailpagina (via
  HTMX) wordt nu een foutmelding getoond i.p.v. niets.
* [:gh:`2250`]: Verticale uitlijning van knoppen in inline-flex
  containers gecorrigeerd.

Onderhoud
---------

* Update OIDC library:

  - [:gh:`2662`]: ``mozilla-django-oidc-db`` en ``django-digid-eherkenning``
    bijgewerkt naar de nieuwe generieke ``OIDCClient``/``OIDCProvider`` +
    plugin-architectuur (in plaats van de losse per-provider
    configuratiemodellen).
  - [:gh:`2662`]: OIDC-integratie (backends, callback-/logout-views,
    registratie) aangepast aan de nieuwe plugin-architectuur.
  - [:gh:`2662`]: OIDC-tests aangepast aan de plugin-architectuur.
  - [:gh:`2662`]: Admin-OIDC-flowtests overgezet naar een
    ``OIDCClientFactory`` in plaats van het mocken van de verwijderde
    configuratiemodellen.
  - [:gh:`2662`]: DigiD-OIDC-flowtests overgezet naar de
    ``OIDCClientFactory``.
  - [:gh:`2662`]: eHerkenning-OIDC-flowtests overgezet naar de
    ``OIDCClientFactory``.
  - [:gh:`2662`]: eIDAS-OIDC-flowtests overgezet naar de ``OIDCClientFactory``.
  - [:gh:`2662`]: Aangepast aan de ``STORAGES``-configuratie van
    django-privates 4.x (in plaats van de vervallen ``PRIVATE_MEDIA_*``
    -instellingen).
  - [:gh:`2662`]: OIDC-flows van de lokale Keycloak dev-stack geseed en
    bekabeld via ``setup_configuration`` en docker compose.
  - [:gh:`2678`]: ``zgw-consumers`` bijgewerkt van ``0.38.1`` naar ``2.0.2``.
  - [:gh:`2662`]: Nieuwe (vervallen) instelling ``OIDC_USE_LEGACY_ENDPOINTS``
    toegevoegd om de legacy per-provider OIDC-callback-URL's uit te kunnen
    zetten zodra de whitelist bij de IdP is bijgewerkt.
  - E2e-tests (Playwright) toegevoegd voor de OIDC-inlogflows (DigiD,
    eHerkenning, eIDAS, admin) tegen een live Keycloak.
  - eHerkenning-rechtspersoon testgebruiker toegevoegd aan de
    Keycloak-testrealm.
  - Playwright-video-opnames worden nu correct afgerond en benoemd (voorheen
    bleven het 0-byte bestanden).

* Verschillende bibliotheken bijgewerkt:

  - [:gh:`2651`]: ``shell-quote`` vastgepind op ``1.8.4``.
  - [:gh:`2650`]: ``webob`` bijgewerkt naar ``1.8.10``.
  - [:gh:`2649`]: ``vcrpy`` bijgewerkt naar ``8.2.1``.
  - [:gh:`2648`]: ``PyJWT`` bijgewerkt naar ``2.13.0``.
  - [:gh:`2646`]: ``cryptography`` bijgewerkt naar ``48.0.1``.
  - [:gh:`2552`]: ``log-outgoing-requests`` bijgewerkt naar ``0.9.1``.
  - [:gh:`2563`]: ``vitest`` bijgewerkt naar ``4.1.8`` en ``storybook`` naar
    ``10.4.1``.

* CI-workflows aangepast:

  - ``setup-django-backend`` CI-action bijgewerkt naar ``1.4.1``.
  - CodeQL-actions vastgepind.
  - ``pre-commit/action`` (niet toegestaan in de organisatie-allowlist)
    vervangen door een directe pre-commit-aanroep.
  - Ubuntu-versie in ``readthedocs.yml`` bijgewerkt naar ``24.04``.
  - Python-versie in de CodeQL-workflow nu expliciet ingesteld vanuit
    ``pyproject.toml`` (voorkomt parse-fouten door een verouderde
    runner-Python).

* Conventional commits / commitizen aangepast:

  - Conventional-commit validatie aangescherpt: ``fixup!``/``squash!``/
    ``amend!``-prefixes worden niet langer toegestaan.
  - Commitizen bump-instellingen aangepast om alle versiestrings te
    herkennen.

* E2e-tests toegevoegd voor het bewerken van het profiel.
* [:gh:`2582`]: ``django-prosemirror`` bijgewerkt naar ``0.8.0`` (loste op
  dat dynamisch toegevoegde formsetrijen in de admin geen werkende
  ProseMirror-editor kregen).
* CI-controle van commitberichten gebruikt nu de PR head SHA i.p.v. de
  merge-commit SHA.
* [:gh:`2589`]: ``ELASTICSEARCH_DSL_AUTOSYNC``/``AUTO_REFRESH``-instellingen
  geconsolideerd in de basisconfiguratie.
* [:gh:`2561`]: Dependency-compilatiejobs samengevoegd in één CI-matrix;
  ``pip-tools`` vervangen door de via ``uv`` gebundelde versie.
* [:gh:`2190`]: Commitizen geconfigureerd voor conventional commits
  (pre-commit hook + CI-validatie); CONTRIBUTING bijgewerkt;
  ``charset-normalizer`` naar ``3.4.4`` en ``packaging`` naar ``26.0``.


2.3.1 (2026-06-10)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.3.1`.

Bugfixes
--------

* [:gh:`2567`]: Gebruikers die nog niet alle verplichte registratievelden hebben
  ingevuld, kunnen nu de uitlogbevestigingspagina bereiken. Hierdoor wordt een
  redirect-loop voorkomen waarbij de middleware deze gebruikers wegstuurde
  voordat zij konden uitloggen.
* [:gh:`2569`]: ZGW API-fouten bij het per-zaaktype importeren van gerelateerde
  types (informatieobjecttype, statustype, resultaattype) worden nu afgevangen.
  Een fout voor één zaaktype breekt de volledige importrun niet langer af.
* [:gh:`2574`]: Bij het synchroniseren van gebruikersgegevens vanuit de Klanten
  API worden telefoonnummerbeperkingen nu correct toegepast.
* [:gh:`2583`]: SSD-client foutafhandeling hersteld: ``SSDServiceFaultException``
  wordt nu apart afgevangen zodat het ``meldingen``-attribuut beschikbaar is, en
  ``SSDClientException`` in de XML-parser ontvangt nu de juiste argumenten.
* [:gh:`2586`]: In het SSD-basissjabloon werd ``mijn_uitkeringen_text`` per
  abuis benaderd als HTML-object via ``.html``, terwijl het een ``TextField``
  is. Dit resulteerde in een lege weergave.
* [:gh:`2588`]: Het Docker-opstartscript is aangepast zodat systeemchecks
  (waaronder URL-validatie) pas worden uitgevoerd nadat de databasemigraties
  voltooid zijn. Dit voorkomt een crash op verse deployments waarbij de
  ``Site``-tabel nog niet bestaat.
* [:gh:`2598`]: Een ontbrekende ``PartijIdentificator`` bij een klant in de
  OpenKlant2-service veroorzaakte een onverwachte fout. Dit wordt nu correct
  afgehandeld.
* [:gh:`2544`]: De uitlogbevestigingspagina gebruikt nu een ``<script>``-tag
  met een CSP-nonce voor de auto-submit in plaats van HTMX-attributen, waardoor
  de Content Security Policy niet langer wordt geschonden.
* [:gh:`2581`]: Ontbrekende statusindicatoren bij zaakstatussen worden nu
  robuuster afgehandeld: ontbrekende ``ZaakTypeConfig`` of
  ``ZaakTypeStatusTypeConfig`` worden gelogd als waarschuwing, en de opzoeking
  van statustypes wordt gescopet op de actieve API-groep zodat URL-mismatches
  niet langer stilletjes ``None`` teruggeven.
* [:gh:`2600`]: De pagina 'Mijn vragen' gaf een 404-fout wanneer het
  contactformulier niet was ingeschakeld. Dit is hersteld door de
  contactformulier-check over te slaan bij de weergave van de vragenlijst.

2.3.0 (2026-05-29)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.3.0`.

Deployment aandachtspunten
--------------------------

* [:gh:`2414`]: De virusscanner maakt gebruik van een ClamAV-daemon. Om
  bestandsuploads te scannen dient een ClamAV-daemon bereikbaar te zijn en
  moet het veld ``Virusscanner inschakelen`` in de siteconfiguratie worden
  aangezet. Host, poort en time-out zijn instelbaar via de beheeromgeving
  (standaardwaarden: host ``clamav``, poort ``3310``, time-out ``30``
  seconden).
* [:gh:`2363`]: ``manage.py add_missing_templates`` is toegevoegd aan het
  opstartsscript (``bin/docker_start.sh``) en wordt voortaan automatisch
  uitgevoerd bij elke deploy.
* [:gh:`2514`]: Nieuwe omgevingsvariabele ``ZGW_CACHE_WARMUP_TIMEOUT``
  (standaard: ``120`` seconden) stelt de maximale uitvoeringstijd in voor de
  Celery-taak die de ZGW-cache voorlaadt bij het inloggen. Pas deze waarde aan
  als de Celery-taak bij grote aantallen zaken regelmatig times out.
* [:gh:`2513`, :gh:`2514`]: De standaardwaarde van
  ``CACHE_ZGW_ZAKEN_TIMEOUT`` is gewijzigd van ``60`` naar ``300`` seconden
  (5 minuten). Installaties die deze variabele niet expliciet hebben ingesteld
  krijgen hierdoor een langere cache-TTL voor zakengegevens.
* [:gh:`2539`]: Bij het inloggen van een gebruiker worden ZGW gegevens op de achtergrond
  ingeladen, zodat de pagina's als "Mijn Zaken" sneller laden. Standaard worden deze
  taken op de bestaande Celery-worker uitgevoerd via de standaard queue: er is geen
  extra infrastructuur nodig. Operators die deze "cache warming" willen isoleren op een
  dedicated worker (zodat de cache tijdig gevuld is voor een gebruiker) kunnen de
  omgevingsvariabele ``CACHE_SEEDING_QUEUE`` instellen op een aparte queuenaam en een
  dedicated worker draaien. Zie voor een voorbeeld de ``celery-low-latency`` service in
  ``docker-compose.yml``, configureerbaar via ``CELERY_WORKER_QUEUE`` en
  ``CELERY_WORKER_CONCURRENCY``.

Nieuwe features
---------------

* [:gh:`2414`]: Bestandsuploads worden nu optioneel gescand op virussen met
  behulp van ClamAV. De virusscanner is in te schakelen via de
  siteconfiguratie en is van toepassing op alle bestandsuploads binnen de
  applicatie (zaken en plannen). Wanneer een geïnfecteerd bestand wordt
  gedetecteerd, wordt de upload geweigerd.
* [:gh:`2363`]: Gebruikers ontvangen nu automatisch een e-mailnotificatie wanneer
  een uitnodiging voor contact is geaccepteerd en de koppeling tot stand is gekomen.
  Zowel de uitnodiger als de uitgenodigde ontvangen een bericht zodra ze aan elkaar
  zijn gekoppeld als contactpersoon.
* [:gh:`2470`]: Support van lijsten toegevoegd aan veelgestelde vragen en vragenlijststappen.
* [:gh:`2468`]: Support van lijsten toegevoegd aan geen resultaten tekst op zoekpagina.
* [:gh:`2454`]: De synchronisatie van ZGW-configuratieobjecten is aangepast,
  zodat duplicaten die door OpenZaak worden aangemaakt (vermeldingen met dezelfde
  'omschrijving' als bestaande vermeldingen) automatisch worden ingevuld met de
  configuratiewaarden van bestaande vermeldingen in OIP.
* [:taiga-is:`3639`]: Overbodige API-aanroepen bij het bijwerken van digitale adressen
  verminderd.
* [:gh:`2517`]: ``min-release-age=2`` toegevoegd aan ``.npmrc``, minimale npm-versie
  vastgelegd via ``engines`` in ``package.json`` en node bijgewerkt naar ``24.15`` (LTS).
* [:gh:`2142`]: Verbeterde foutafhandeling voor Klanten API-services en clients.
* [:gh:`2203`, :oip-nlds:`41`, :oip-nlds:`42` :oip-nlds:`43`]: Alle 'utrecht' paragrafen
  vervangen door 'nl' paragrafen, als herbruikbaar web component, waardoor hun huisstijl
  overschrijfbaar wordt met de nieuwe candidate NL design-tokens.
* [:gh:`2513`]: De zakenlijst laadt sneller doordat status, statustype, resultaat en
  resultaattype nu alleen worden opgehaald voor de zaken op de huidige pagina in plaats
  van voor alle zichtbare zaken bij elk verzoek.
* [:gh:`2514`]: De ZGW-cache wordt bij het inloggen op de achtergrond voorgeladen via een
  Celery-taak, zodat de zakenlijst en zaakdetailpagina's bij het eerste bezoek al vanuit
  de cache worden bediend.

Bugfixes
--------

* [:gh:`2544`]: De uitlogknop gebruikt nu een tussenliggende bevestigingspagina
  in plaats van een formulier met een CSRF-token. Hierdoor werkt uitloggen ook
  na langdurig openstaan van een browser venster.
* [:gh:`2537`]: De mijn zaken-plugin gebruikt nu de ``vervolg_link`` van een
  formulier als doorlink-URL voor de kaart, in plaats van een zaakdetail-URL
  die niet van toepassing is op formulieren. Formulieren zonder ``vervolg_link``
  tonen geen klikbare URL.
* [:gh:`2535`]: ``klantcontacten_for_partij`` in de OpenKlant2-service verwerkt
  nu robuust klantcontacten waarbij ``_expand.hadBetrokkenen`` ontbreekt of een
  onverwachte structuur heeft. Dergelijke items worden overgeslagen (met een
  waarschuwing in de log) in plaats van dat er helemaal niets getoond wordt.
* [:gh:`2447`]: De status van een zaak wordt nu correct bijgewerkt in de zakenlijst
  wanneer een ZGW-backend (bijv. eSuite) een bestaand statusobject aanpast zonder
  het URL te wijzigen. De cache-timeout van ``fetch_single_status`` is gelijkgesteld
  aan ``CACHE_ZGW_ZAKEN_TIMEOUT`` (standaard 300 seconden), zodat de zakenlijst
  dezelfde versheid garandeert als de zaakdetailpagina.
* [:gh:`2289`] Validate content-length in ZGW document downloads to prevent broken downloads
  when the backend returns error messages instead of file content.
* [:gh:`2445`]: Ongeldige inhoud in TextPlugin-velden (lege of platte tekst opgeslagen
  als JSON-string) wordt nu automatisch hersteld via een datamigatie. De CMS-wizard
  vult het tekstveld niet langer voor, zodat nieuwe corruptie wordt voorkomen.
* [:gh:`2465`]: CKEDITOR_CONFIGS aan de configuratie is toegevoegd om te voorkomen dat de
  opmaak van e-mailsjablonen verloren gaat bij het opslaan. Het beheeropdracht
  'find_modified_mail_templates' is toegevoegd om e-mailsjablonen op te sporen en te melden
  die mogelijk beschadigd zijn.
* [:gh:`2450`]: De ProseMirror-migraties zijn aangepast om directe toewijzing van niet-JSON-inhoud
  te voorkomen.
* [:gh:`2449`]: Het ‘formaat’ van een bestand wordt ingesteld op het inhoudstype van de
  upload wanneer het naar een zaak wordt geüpload, zodat er een voorbeeld beschikbaar komt.
* [:gh:`2438`]: Lange bestandsnamen in notificaties worden nu correct afgebroken zodat ze niet
  buiten de notificatie vallen.
* [:gh:`2443`]: De zaaknotificatie-handler hield geen rekening met de instelling
  ``Rollen ophalen per betrokkene type``. Wanneer deze instelling actief is, worden
  rollen nu ook bij het verwerken van zaaknotificaties apart opgevraagd per betrokkene
  type (natuurlijk persoon, niet-natuurlijk persoon, vestiging), zodat backends die
  verzoeken voor interne typen (medewerker, organisatorische eenheid) afwijzen geen
  problemen meer veroorzaken.

Onderhoud
---------

* Verschillende libraries bijgewerkt: ``pyopenssl`` (25.1.0 → 26.2.0),
  ``cbor2`` (5.8.0 → 6.1.1), ``cryptography`` (45.0.7 → 48.0.0),
  ``urllib3`` (2.6.3 → 2.7.0), ``python-dotenv`` (1.0.1 → 1.2.2),
  ``pytest`` (8.1.1 → 9.0.3), ``wheel`` (0.42.0 → 0.45.1),
  ``filelock`` (3.18.0 → 3.29.0), ``pygments`` (2.19.2 → 2.20.0),
  ``requests`` (2.32.5 → 2.34.2), ``virtualenv`` (20.34.0 → 21.4.1) en
  ``Django`` (5.2.13 → 5.2.14).
* [:gh:`2414`]: ClamAV Python-client (``clamd``) toegevoegd.
* [:gh:`2455`]: ``django-admin-index`` bijgewerkt naar versie ``4.0.0``.
* [:gh:`2366`, :gh:`2371`]: ``Django`` bijgewerkt naar versie ``5.2``, samen met
  ``easy-thumbnails`` (2.10.1), ``django-debug-toolbar`` (6.3.0),
  ``django-silk`` (5.5.0) en ``django-cms`` (4.1.10).
* [:gh:`2481`]: zizmor toegevoegd aan de CI-pipeline voor automatische beveiligingsanalyse van GitHub Actions-workflows.
* [:gh:`2499`]: Python bijgewerkt naar versie ``3.13``.
* [:gh:`2501`]: Alle logica met betrekking tot ZGW is gecentraliseerd in de nieuwe ZGWService
  in openzaak/services.py. Een linting-regel zorgt ervoor dat MultiZgwClientProxy alleen wordt
  geïmporteerd in openzaak-modules die deze klasse nodig hebben. Andere sites moeten in plaats
  daarvan de nieuwe ZGWService gebruiken. Verbeterde testdekking door het toevoegen van tests
  voor ZGWService.
* [:gh:`2494`]: Uitloglink vervangen door een formulierknop (POST) conform Django 5-vereisten.
* [:gh:`2142`]: Foutafhandeling in API-clients verbeterd: fouten worden nu doorgegeven als
  getypeerde uitzonderingen in plaats van stilzwijgend onderdrukt. Bij het ophalen van
  zaakgegevens geeft een tijdelijke servicefout nu een duidelijke melding met de optie om het
  later opnieuw te proberen.
* Verschillende afhankelijkheden bijgewerkt: ``pyopenssl`` (25.1.0 → 26.2.0),
  ``cbor2`` (5.8.0 → 6.1.1), ``cryptography`` (45.0.7 → 48.0.0),
  ``urllib3`` (2.6.3 → 2.7.0), ``python-dotenv`` (1.0.1 → 1.2.2),
  ``pytest`` (8.1.1 → 9.0.3), ``Django`` (5.2.13 → 5.2.14),
  ``filelock`` (3.18.0 → 3.29.0), ``markdown`` (3.3.6 → 3.10.2),
  ``pygments`` (2.19.2 → 2.20.0), ``requests`` (2.32.5 → 2.34.2) en
  ``virtualenv`` (20.34.0 → 21.4.1).
* [:gh:`2491`]: ``maykin-django-prosemirror`` bijgewerkt naar versie ``0.7.0``.
* [:cve:`CVE-2026-41305`] ``postcss`` bijgewerkt naar versie (8.5.6 → 8.5.10)
* [:gh:`2543`]: Nederlandse vertalingen bijgewerkt: ontbrekende vertalingen toegevoegd,
  verouderde (obsolete) vermeldingen verwijderd en fuzzy vertalingen gecorrigeerd.

2.2.0 (2026-04-20)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.2.0`.

Deployment aandachtspunten
--------------------------

* [:gh:`2362`]: De omgevingsvariabele ``BRP_VERSION`` is vervangen door een
  instelbaar veld in de beheeromgeving. De upgrade verloopt automatisch: de
  waarde van ``BRP_VERSION`` wordt bij de migratie overgenomen en er is geen
  handmatige actie vereist. De omgevingsvariabele kan na de upgrade worden
  verwijderd.
* [:gh:`2365`]: Django CMS is bijgewerkt van versie 3 naar versie 4. Na het
  uitrollen dient het commando ``manage.py cms4_migration`` eenmalig te worden
  uitgevoerd om de CMS 3-gegevens te migreren naar het CMS 4-datamodel. Zonder
  dit commando is de site niet bruikbaar.

  Voor redacteuren en beheerders zijn de volgende werkwijzen gewijzigd:

  - **Statische aliassen** (voorheen *statische placeholders*): deze kunnen
    niet langer worden bewerkt via het pluginmenu van een pagina. Gebruik
    hiervoor de optie [Aliassen] in de CMS-werkbalk.
  - **Publiceren**: wijzigingen aan een pagina worden niet langer automatisch
    zichtbaar voor bezoekers na het opslaan. Er wordt nu altijd een
    conceptversie aangemaakt die expliciet gepubliceerd moet worden via
    [Publiceer veranderingen in de pagina].

Nieuwe features
---------------

* [:gh:`2211`]: Elasticsearch ondersteunt nu HTTP basic authenticatie via de
  omgevingsvariabelen ``ES_USERNAME`` en ``ES_PASSWORD``. Wanneer beide zijn ingesteld,
  wordt de verbinding met Elasticsearch beveiligd met een gebruikersnaam en wachtwoord.
  De Docker Compose- en CI-configuratie zijn bijgewerkt om ``xpack.security.enabled``
  in te schakelen.
* [:gh:`2353`]: Bij het uploaden van een document naar een zaak wordt de bestandsextensie
  nu verwijderd uit de documenttitel (bijv. ``rapport.pdf`` krijgt als titel ``rapport``).
  De bestandsextensie in de documentenlijst wordt nu afgeleid van het ``formaat``-veld
  (en als fallback ``bestandsnaam``) in plaats van de titel, zodat de extensie correct wordt
  weergegeven ook wanneer eSuite het document heeft omgezet naar PDF/A.
  Daarnaast is de interne weergave van bestanden in templates gerefactored om de
  conversielogica te centraliseren en de templatetags eenvoudiger te maken.
* [:gh:`2268`]: WCAG toegankelijkheidsverbeteringen uit rapport gemeente Enschede toegepast.
* [:gh:`2362`]: De integratie met de Haal Centraal BRP API is uitgebreid en
  flexibeler gemaakt. De API-versie is nu instelbaar via de beheeromgeving in
  plaats van een omgevingsvariabele; ondersteunde versies zijn 1.3 en 2.0 t/m
  2.7. De vaste, leverancierspecifieke request-headers (I Connect en Centric)
  zijn vervangen door een vrij configureerbaar sleutel/waarde-overzicht;
  bestaande headerwaarden worden automatisch gemigreerd.
* [:gh:`2365`]: ``django-cms`` bijgewerkt naar versie ``4.1.3``.

Bugfixes
--------

* CI: ``--concurrency=multiprocessing`` toegevoegd aan de coverage-run voor
  migratietests, zodat coverage ook de testmethoden in parallelle subprocessen
  correct registreert.
* [:gh:`2411`]: SSL-certificaatvalidatie werd ten onrechte uitgeschakeld bij
  verzoeken aan de Haal Centraal BRP API. Dit is gecorrigeerd; verzoeken
  valideren nu standaard het servercertificaat.
* [:gh:`2384`]: Foutieve verwijzingen naar ``case`` (in plaats van ``zaak``) in de
  zaakstatus template zijn gecorrigeerd. Dit veroorzaakte onjuiste weergave van de
  afsluitende status, resultaatomschrijving en upload-knop in de zaakdetailpagina.
* [:gh:`2331`]: Een fout bij het synchroniseren van gebruikersgegevens met eSuite of
  OpenKlant2 tijdens registratie blokkeert de registratie niet langer. De fout wordt
  gelogd en de registratie wordt succesvol afgerond.
* [:gh:`2355`]: De importeer-views voor catalogus- en zaaktype-configuraties
  controleren nu of de gebruiker wijzigingsrechten heeft op het betreffende model,
  in plaats van enkel te vereisen dat de gebruiker een beheerdersaccount heeft.
* [:gh:`2332`]: KVK-nummer en vestigingsnummer worden nu beide meegestuurd naar het
  ZGW-backend bij het ophalen van zaken voor een eHerkenning-gebruiker met een vestiging,
  in plaats van alleen het vestigingsnummer.
* [:gh:`2329`]: ``attr_consuming_service_index`` wordt nu correct doorgegeven als
  queryparameter aan de eHerkenning SAML loginpagina, op basis van de waarde in de
  eHerkenning configuratie. Het ontbreken hiervan kon leiden tot authenticatiefouten.
* [:gh:`2326`]: Correctie van Nederlandse vertalingen voor 'verwerking' header in
  Haalcentraal BRP configuratie (was onjuist vertaald als 'doelbinding').
* [:gh:`2323`]: Correctie van Centric BRP HTTP header namen voor iConnect integratie
  (gebruik van 'x-request-*' in plaats van 'x-requests-*').
* [:gh:`2290`]: Correctie van cache key voor ``fetch_zaak_roles`` om
  ``betrokkene_type`` parameter op te nemen, waardoor verkeerde cache hits worden
  voorkomen.
* [:gh:`2294`]: Aangepaste Sentry processor voor structlog geïmplementeerd om uitzonderingen
  efficiënter te loggen. De processor voorkomt database-toegang en serialisatie-fouten tijdens
  foutafhandeling door niet-primitieve types om te zetten naar veilige placeholders. Bevat
  recursie-bescherming en uitgebreide tests.
* [:gh:`2278`]: Correctie in de sortering zaken. Alle zaken worden nu gesorteerd op startdatum.
* [:gh:`2309`]: Uitlijning melding "Registratie voltooid" zonder banner afbeelding opgelost.
* [:gh:`2307`] Correctie van ProseMirror velden in zaakstatus templates om HTML correct
  weer te geven. ``status.description`` en ``document_upload_description`` gebruiken nu
  het ``prosemirror_content`` filter in plaats van direct de ``.html`` property of
  zonder filter, zodat opmaak (vet, cursief, links) correct wordt gerenderd.
* [:gh:`2298`]: Verbeterde foutafhandeling voor vragen en antwoorden in OpenKlant2,
  zodat één foutief geformuleerde vraag of antwoord niet verhindert dat de overige vragen
  en antwoorden worden weergegeven.
* [:gh:`2305`]: Mijn Zaken overzicht blijft niet meer hangen op een spinner wanneer er een fout optreedt.
* [:gh:`2320`]: Verbeterde controles op de rol van betrokkenen: gebruikers hebben alleen toegang
  tot een zaak en worden alleen op de hoogte gebracht van wijzigingen in een zaak als ze de juiste
  rol hebben.
* [:gh:`2257`]: Probleem opgelost waarbij de eerste rij van een productteksttabel altijd een header-rij is,
  ook wanneer dit was uitgeschakeld.
* [:gh:`2358`]: Probleem opgelost waarbij identieke telefoonnummers gesynchroniseerd
  vanuit eSuite een databasefout veroorzaakten, hetgeen tot een situatie kon leiden
  waarbij gebruikers bij het inloggen onterecht een melding kregen dat ze niet goed
  waren ingelogd (terwijl dit wel het geval is, en de fout met de synchronisatie te
  maken had, niet het inloggen). Het alternatieve nummer wordt nu geleegd als het gelijk
  is aan het primaire nummer.
* [:gh:`2378`]: Probleem opgelost waar markdown in ssd uitkering pdf niet correct wordt gerenderd.
* [:gh:`2416`]: Beheerpagina's voor gebruikers, plannen en uitnodigingen konden vastlopen of
  crashen op productie wanneer er veel gebruikers in het systeem staan. De keuzelijsten voor
  contacten, categorieën, plandeelnemers en uitnodigingen laden nu alleen zoekresultaten op
  aanvraag in plaats van alle records tegelijk in te laden.
* [:gh:`2390`]: Probleem opgelost waarbij de hoogte van de waarschuwingsbanner onjuist werd weergegeven.
* [:gh:`2398`]: Probleem opgelost waarbij DigiD-gebruikers na uitloggen werden
  doorgestuurd naar een niet-bestaande URL wanneer OIDC niet was ingeschakeld. Omdat de
  single logout-functie van DigiD SAML is komen te vervallen, wordt de DigiD-sessie niet
  langer actief beëindigd en worden gebruikers nu correct doorgestuurd naar de standaard
  uitlogpagina.
* [:gh:`2426`]: De zaakstatus feedmelding toont de statusomschrijving nu tussen dubbele aanhalingstekens
  (bijv. ``"Aanvraag is in behandeling"``) in plaats van een HTML ``<span>``-element.
* Correctie aangebracht in de controle van 'request.path' bij het ophalen van menu-items voor de 'SideMenu'.
* [:gh:`2421`]: verbeterde foutafhandeling voor de SSD-app: geldige XML-respons met 'fwi' (fout, waarschuwing,
  informatie) wordt nu correct verwerkt.

Onderhoud
---------

* [:gh:`2364`]: Nederlandse vertalingen bijgewerkt: ontbrekende vertalingen toegevoegd,
  verouderde (obsolete) vermeldingen verwijderd en fuzzy vertalingen gecorrigeerd.
  ``format_lazy`` toegepast in het BRP-versieveld om te voorkomen dat de actieve taal
  wordt ingebakken in migraties.
* [:gh:`2283`]: De grafiek en filters op de Mijn Afval pagina zijn niet meer zichtbaar wanneer er geen data beschikbaar is.
* [:gh:`2303`, :cve:`CVE-2026-29074`, :cve:`CVE-2026-29063`]: ``cssnano`` bijgewerkt om :cve:`CVE-2026-29074` te mitigeren en
  ``immutable`` override bijgewerkt om :cve:`CVE-2026-29063` te mitigeren.
* [:gh:`2314`, :cve:`CVE-2026-32597`]: ``PyJWT`` bijgewerkt naar versie ``2.10.1`` om
  kwetsbaarheid in ``crit`` header te mitigeren.
* [:gh:`2295`]: Zaken-kaartjes op de homepage gebruiken nu het ``arrow_forward`` icoon en hebben een gelijke hoogte.
* [:gh:`2318`]: ``vitest`` en ``@vitest/ui`` bijgewerkt naar versie ``4.1.0``.
* [:gh:`2372`]: ``typing-extensions`` bijgewerkt naar versie ``4.15.0``.
* [:gh:`2395`]: ``Django`` bijgewerkt naar versie ``4.2.30``.
* [:gh:`2409`]: De web component-architectuur is gerefactored om shadow DOM te ondersteunen. Componenten (``Accordion``,
  ``Action``, ``ActionList``, ``Chart``) beschikken nu over factory-functies die een web component registreren. De
  testopzet is herschreven: gedeelde test-utilities zijn ondergebracht in ``react/lib/testing/``, Storybook-decorators
  en web component-decorators zijn gesplitst in afzonderlijke modules, en de Vitest-configuratie is bijgewerkt. Daarnaast
  zijn de CI-workflow en Storybook-configuratie samengevoegd en gemoderniseerd.
* [:gh:`2412`, :cve:`CVE-2026-39364`, :cve:`CVE-2026-4800`]: ``vite`` bijgewerkt naar versie ``7.3.2``.
* ``storybook`` bijgewerkt naar versie ``10.3.5``.
* ``lodash`` bijgewerkt naar versie ``4.18.1``.
* ``lodash-es`` override bijgewerkt om :cve:`CVE-2026-4800` te mitigeren.
* ``maykin-django-prosemirror`` bijgewerkt naar versie ``0.6.0``.
* [:gh:`2370`]: ``djangocms-link`` bijgewerkt naar versie ``5.1.1``.
* [:gh:`2370`]: ``djangocms-file`` verwijderd.

2.1.2 (2026-05-22)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.1.2`.

Deployment aandachtspunten
--------------------------

* [:gh:`2465`]: E-mailsjablonen die handmatig zijn bewerkt en opgeslagen via het
  beheerscherm kunnen opmaak zijn kwijtgeraakt. Dit is een gevolg van een
  migratieprobleem bij de Django Prosemirror-upgrade (geïntroduceerd in release
  2.0.0) dat nu pas aan het licht is gekomen. Installaties die zijn geüpgraded
  naar versie 2.1.0 of hoger en sindsdien e-mailsjablonen hebben bewerkt, kunnen
  door dit probleem zijn getroffen.

  Controleer na de upgrade of de opmaak van uw e-mailsjablonen intact is. Voer
  het management command ``find_modified_mail_templates`` uit voor een overzicht
  van mogelijk aangetaste sjablonen, of controleer alle sjablonen visueel via het
  beheerscherm (via "Configuratie → Mail templates"). Herstel aangetaste
  sjablonen op één van de volgende manieren:

  * Open het sjabloon in de **productieomgeving** (op een versie vóór 2.1.0) via
    de **Broncode**-knop en kopieer de broncode. Open vervolgens hetzelfde
    sjabloon in de **acceptatieomgeving** via de **Broncode**-weergave en plak de
    gekopieerde inhoud daar in. Dit werkt alleen als de productieomgeving nog op
    een versie vóór 2.1.0 draait; vanaf 2.1.0 is de opmaak mogelijk al
    verwijderd.
  * **Of**: Herstel naar de standaardopmaak via **Actie → Reset templates** en
    pas daarna de gewenste aanpassingen opnieuw toe.

Bugfixes
--------

* [:gh:`2447`]: De status van een zaak wordt nu correct bijgewerkt in de zakenlijst
  wanneer een ZGW-backend (bijv. eSuite) een bestaand statusobject aanpast zonder
  het URL te wijzigen. De cache-timeout van ``fetch_single_status`` is gelijkgesteld
  aan ``CACHE_ZGW_ZAKEN_TIMEOUT`` (standaard 60 seconden), zodat de zakenlijst
  dezelfde versheid garandeert als de zaakdetailpagina.
* [:gh:`2411`]: SSL-certificaatvalidatie werd ten onrechte uitgeschakeld bij
  verzoeken aan de Haal Centraal BRP API. Dit is gecorrigeerd; verzoeken
  valideren nu standaard het servercertificaat.
* [:gh:`2465`]: ``CKEDITOR_CONFIGS`` is toegevoegd aan de configuratie om te
  voorkomen dat de opmaak van e-mailsjablonen verloren gaat bij het opslaan. Het
  beheercommando ``find_modified_mail_templates`` is toegevoegd om e-mailsjablonen
  op te sporen die mogelijk beschadigd zijn.
* [:gh:`2450`]: De ProseMirror-migraties zijn aangepast om directe toewijzing van niet-JSON-inhoud
  te voorkomen.
* [:gh:`2384`]: Foutieve verwijzingen naar ``case`` (in plaats van ``zaak``) in de
  zaakstatus template zijn gecorrigeerd. Dit veroorzaakte onjuiste weergave van de
  afsluitende status, resultaatomschrijving en upload-knop in de zaakdetailpagina.
* [:gh:`2416`]: Beheerpagina's voor gebruikers, plannen en uitnodigingen konden vastlopen of
  crashen op productie wanneer er veel gebruikers in het systeem staan. De keuzelijsten voor
  contacten, categorieën, plandeelnemers en uitnodigingen laden nu alleen zoekresultaten op
  aanvraag in plaats van alle records tegelijk in te laden.
* [:gh:`2390`]: Probleem opgelost waarbij de hoogte van de waarschuwingsbanner onjuist werd weergegeven.
* [:gh:`2320`]: Verbeterde controles op de rol van betrokkenen: gebruikers hebben alleen toegang
  tot een zaak en worden alleen op de hoogte gebracht van wijzigingen in een zaak als ze de juiste
  rol hebben.
* [:gh:`2426`]: De zaakstatus feedmelding toont de statusomschrijving nu tussen dubbele aanhalingstekens
  (bijv. ``"Aanvraag is in behandeling"``) in plaats van een HTML ``<span>``-element.

Onderhoud
---------

* [:gh:`2395`]: ``Django`` bijgewerkt naar versie ``4.2.30``.
* ``maykin-django-prosemirror`` bijgewerkt naar versie ``0.6.0``.
* ``lodash`` bijgewerkt naar versie ``4.18.1``.

2.1.2-rc2 (2026-05-13)
======================

Voor een volledig overzicht van alle commits, zie :release:`v2.1.2-rc2`.

.. note::

   Dit is een release candidate, bedoeld voor beoordeling en kwaliteitsborging. Deze
   versie is niet bestemd voor productie. Feedback wordt verwerkt in een volgende RC, of
   - als er geen problemen worden gevonden - resulteert dit in een definitieve release.

Bugfixes
--------

* [:gh:`2426`]: De zaakstatus feedmelding toont de statusomschrijving nu tussen dubbele aanhalingstekens
  (bijv. ``"Aanvraag is in behandeling"``) in plaats van een HTML ``<span>``-element.


2.1.2-rc1 (2026-05-12)
=======================

Voor een volledig overzicht van alle commits, zie :release:`v2.1.2-rc1`.

.. note::

   Dit is een release candidate, bedoeld voor beoordeling en kwaliteitsborging. Deze
   versie is niet bestemd voor productie. Feedback wordt verwerkt in een volgende RC, of
   - als er geen problemen worden gevonden - resulteert dit in een definitieve release.

Deployment aandachtspunten
--------------------------

* [:gh:`2465`]: E-mailsjablonen die handmatig zijn bewerkt en opgeslagen via het
  beheerscherm kunnen opmaak zijn kwijtgeraakt. Dit is een gevolg van een
  migratieprobleem bij de Django Prosemirror-upgrade (geïntroduceerd in release
  2.0.0) dat nu pas aan het licht is gekomen. Installaties die zijn geüpgraded
  naar versie 2.1.0 of hoger en sindsdien e-mailsjablonen hebben bewerkt, kunnen
  door dit probleem zijn getroffen.

  Controleer na de upgrade of de opmaak van uw e-mailsjablonen intact is. Voer
  het management command ``find_modified_mail_templates`` uit voor een overzicht
  van mogelijk aangetaste sjablonen, of controleer alle sjablonen visueel via het
  beheerscherm (via "Configuratie → Mail templates"). Herstel aangetaste
  sjablonen op één van de volgende manieren:

  * Open het sjabloon in de **productieomgeving** (op een versie vóór 2.1.0) via
    de **Broncode**-knop en kopieer de broncode. Open vervolgens hetzelfde
    sjabloon in de **acceptatieomgeving** via de **Broncode**-weergave en plak de
    gekopieerde inhoud daar in. Dit werkt alleen als de productieomgeving nog op
    een versie vóór 2.1.0 draait; vanaf 2.1.0 is de opmaak mogelijk al
    verwijderd.
  * **Of**: Herstel naar de standaardopmaak via **Actie → Reset templates** en
    pas daarna de gewenste aanpassingen opnieuw toe.

Bugfixes
--------

* [:gh:`2447`]: De status van een zaak wordt nu correct bijgewerkt in de zakenlijst
  wanneer een ZGW-backend (bijv. eSuite) een bestaand statusobject aanpast zonder
  het URL te wijzigen. De cache-timeout van ``fetch_single_status`` is gelijkgesteld
  aan ``CACHE_ZGW_ZAKEN_TIMEOUT`` (standaard 60 seconden), zodat de zakenlijst
  dezelfde versheid garandeert als de zaakdetailpagina.
* [:gh:`2411`]: SSL-certificaatvalidatie werd ten onrechte uitgeschakeld bij
  verzoeken aan de Haal Centraal BRP API. Dit is gecorrigeerd; verzoeken
  valideren nu standaard het servercertificaat.
* [:gh:`2465`]: ``CKEDITOR_CONFIGS`` is toegevoegd aan de configuratie om te
  voorkomen dat de opmaak van e-mailsjablonen verloren gaat bij het opslaan. Het
  beheercommando ``find_modified_mail_templates`` is toegevoegd om e-mailsjablonen
  op te sporen die mogelijk beschadigd zijn.
* [:gh:`2450`]: De ProseMirror-migraties zijn aangepast om directe toewijzing van niet-JSON-inhoud
  te voorkomen.
* [:gh:`2384`]: Foutieve verwijzingen naar ``case`` (in plaats van ``zaak``) in de
  zaakstatus template zijn gecorrigeerd. Dit veroorzaakte onjuiste weergave van de
  afsluitende status, resultaatomschrijving en upload-knop in de zaakdetailpagina.
* [:gh:`2416`]: Beheerpagina's voor gebruikers, plannen en uitnodigingen konden vastlopen of
  crashen op productie wanneer er veel gebruikers in het systeem staan. De keuzelijsten voor
  contacten, categorieën, plandeelnemers en uitnodigingen laden nu alleen zoekresultaten op
  aanvraag in plaats van alle records tegelijk in te laden.
* [:gh:`2390`]: Probleem opgelost waarbij de hoogte van de waarschuwingsbanner onjuist werd weergegeven.
* [:gh:`2320`]: Verbeterde controles op de rol van betrokkenen: gebruikers hebben alleen toegang
  tot een zaak en worden alleen op de hoogte gebracht van wijzigingen in een zaak als ze de juiste
  rol hebben.

Onderhoud
---------

* [:gh:`2395`]: ``Django`` bijgewerkt naar versie ``4.2.30``.
* ``maykin-django-prosemirror`` bijgewerkt naar versie ``0.6.0``.
* ``lodash`` bijgewerkt naar versie ``4.18.1``.

2.1.1 (2026-03-19)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.1.1`.

Bugfixes
--------

* [:gh:`2332`]: KVK-nummer en vestigingsnummer worden nu beide meegestuurd naar het
  ZGW-backend bij het ophalen van zaken voor een eHerkenning-gebruiker met een vestiging,
  in plaats van alleen het vestigingsnummer.
* [:gh:`2329`]: ``attr_consuming_service_index`` wordt nu correct doorgegeven als
  queryparameter aan de eHerkenning SAML loginpagina, op basis van de waarde in de
  eHerkenning configuratie. Het ontbreken hiervan kon leiden tot authenticatiefouten.
* [:gh:`2326`]: Correctie van Nederlandse vertalingen voor 'verwerking' header in
  Haalcentraal BRP configuratie (was onjuist vertaald als 'doelbinding').
* [:gh:`2323`]: Correctie van Centric BRP HTTP header namen voor iConnect integratie
  (gebruik van 'x-request-*' in plaats van 'x-requests-*').
* [:gh:`2301`]: De ``fetch_rollen_with_betrokkene_type`` instelling wordt nu ook
  toegepast bij het ophalen van zaakrollen via ``fetch_case_roles``,
  ``fetch_case_roles_for_eherkenning_user`` en ``fetch_case_roles_for_vestiging``.
* [:gh:`2290`]: Correctie van cache key voor ``fetch_zaak_roles`` om
  ``betrokkene_type`` parameter op te nemen, waardoor verkeerde cache hits worden
  voorkomen.
* [:gh:`2307`] Correctie van ProseMirror velden in zaakstatus templates om HTML correct
  weer te geven. ``status.description`` en ``document_upload_description`` gebruiken nu
  het ``prosemirror_content`` filter in plaats van direct de ``.html`` property of
  zonder filter, zodat opmaak (vet, cursief, links) correct wordt gerenderd.

Onderhoud
---------

* [:gh:`2314`, :cve:`CVE-2026-32597`]: ``PyJWT`` bijgewerkt naar versie ``2.10.1`` om
  kwetsbaarheid in ``crit`` header te mitigeren.

2.1.0 (2026-03-04)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.1.0`.

Deployment aandachtspunten
--------------------------

* [:gh:`2156`]: De omgevingsvariabele ``OIDC_RENEW_ID_TOKEN_EXPIRY_SECONDS`` is nu
  beschikbaar om de sessie-vernieuwingsinterval voor OpenID Connect (DigiD/eHerkenning)
  te configureren. De standaardwaarde is ``900`` seconden (15 minuten). Zie hoofdstuk 10
  van de beheerhandleiding voor meer informatie.
* [:gh:`2130`]: Er zijn nu gestandardiseerde HTTP healthchecks beschikbaar voor gebruik
  in Docker/Kubernetes. Zie de `documentatie over health checks
  <https://docs.openinwoner.nl/en/v2.1.0/installation/health_checks.html>`_.

Nieuwe features
---------------

* [:taiga-us:`3607`, :pr:`2075`, :pr:`2079`, :pr:`2193`]: Basisapp ‘Mijn Afval’ geïmplementeerd en
  geïntegreerd met Django CMS.
* [:gh:`2101`, :oip-nlds:`30`, :oip-nlds:`34`]: Styling van tegels op de Home pagina en van externe-links plugin
  op de Home pagina overgezet naar design-tokens zodat deze volgens de NLDS principes gebruikt kunnen worden.
* [:gh:`2098`, :gh:`2177`]: Nieuw accordion web component toegevoegd dat gebruikt wordt in Mijn
  Afval.
* [:gh:`2096`, :oip-nlds:`32`]: Table component toegevoegd ten behoeve van de ‘Mijn
  Afval’ app inclusief NL Design-System design-tokens.
* [:gh:`2099`] De OIP Storybook is nu beschikbaar via GitHub pages.
* [:gh:`2130`]: Er zijn nu gestandardiseerde HTTP healthchecks beschikbaar voor gebruik
  in Docker/Kubernetes.
* [:gh:`2113`]: Diagram (chart.js) toegevoegd ten behoeve van de 'Mijn Afval' app.
* [:gh:`2119`, :gh:`2182`, :pr:`2151`]: API-client en configuratie voor 'Mijn Afval' aangemaakt.
* [:gh:`2157`, :gh:`2205`]: Toon het nieuwste antwoord op OpenKlant-vragen.
* [:gh:`2220`, :oip-nlds:`40`]: De community-versie van het NL Design System File-component, waarmee een bestand
  kan worden weergegeven, is toegevoegd aan de Samenwerkingen-detailpagina, de Samenwerkingen-preview pop-up, de
  Actie-bewerkpagina en de Acties-overzichtslijst.
* [:gh:`2192`, :pr:`2195`, :pr:`2200`]: Filters voor 'Mijn Afval' geïmplementeerd.
* [:gh:`2156`]: Omgevingsvariabele ``OIDC_RENEW_ID_TOKEN_EXPIRY_SECONDS`` toegevoegd om
  de sessie-vernieuwingsinterval voor OpenID Connect (DigiD/eHerkenning) te
  configureren. OIDC-foutmeldingen vereenvoudigd om alleen op foutcode te matchen.
  Nederlandse foutmeldingen voor DigiD en eHerkenning verbeterd.
* [:gh:`2247`]: Documentatie toegevoegd voor het configureren van de Takenlijst CMS
  plugin in de beheerhandleiding. Pydantic modellen voor externe taken herzien om
  field conflicts op te lossen: record data (``ExternFormulierTaakRecord``,
  ``UrlTaakRecord``) gescheiden van Objects API envelope models
  (``ExternFormulierTaakObject``, ``UrlTaakObject``).
* [:gh:`2255`]: Titels en tabellen toegevoegd aan de product-veelgestelde-vragen tekstopties.
* [:gh:`2280`]: Verbeteringen doorgevoerd aan de Mijn Taken-plugin op de homepagina. De titel heeft extra spacing
  gekregen, kaartjes openen nu in een nieuw tabblad en de aanduiding ‘Soort:’ is verwijderd.
* [:gh:`2254`] Shift+Enter voegt nu een hard break (br) toe in alle ProseMirror-velden.

Bugfixes
--------

* [:gh:`2091`]: Beheerders toestaan om uit te loggen via frontend.
* [:gh:`2131`]: Probleem met ``vite`` bundler opgelost waardoor de marker van de kaart
  weer correct wordt geladen.
* [:gh:`2125`]: ``django-digid-eherkenning`` bijgewerkt naar custom release zodat de
  juiste DigiD SAML Foutmeldingen worden gebruikt.
* [:gh:`2191`]: Foutmelding opgelost in Afval Profiel pagina waar `messages.error()` en `messages.info()`
  zonder verplicht `request` argument werden aangeroepn.
* [:gh:`2209`, :pr:`2213`]: Ckeditor opnieuw toegevoegd aan INSTALLED_APPS voor compatibiliteit met
  mail-editor.
* [:gh:`2214`]: Datamigratie toegevoegd die oude ``djangocms_text_ckeditor_text`` tabel
  opruimt door CKEditor TextPlugin instanties te migreren naar het nieuwe Prosemirror
  formaat. HTML content wordt geconverteerd naar Prosemirror's JSON structuur, met
  fallback strategieën voor ongeldige HTML. Na succesvolle migratie wordt de oude
  tabel verwijderd.
* [:gh:`2208`]: Link plugin rendert nu correct HTML uit ProsemirrorModelField in plaats van
  markup als tekst weer te geven.
* [:gh:`2210`]: Exports en imports van de ZGW catalogi via bestanden gaat nu correct om
  met prosemirror velden. Tevens zullen via een datamigratie de bestaande velden in de
  ZGW catalogus gechecked worden op valide waarden voor de prosemirror velden.
* [:gh:`2212`]: ``referrerpolicy="strict-origin-when-cross-origin"`` toegevoegd aan de video
  iframe om het site-brede referrerbeleid te overschrijven voor dit specifieke element.
* [:gh:`2256`]: Probleem opgelost waarbij externe link-iconen bij product-veelgestelde vragen ontbraken.
* [:gh:`2263`]: Het woord 'E-mailmeldingen' is onterecht met een hoofdletter is geschreven in de
  zaakmeldingen optie.

Onderhoud
---------

* [:taiga-us:`3615`]: zgw-klassen, methoden en variabelen hernoemd om Nederlandse termen
  te gebruiken
* [:gh:`2126`, :cve:`CVE-2026-27148`]: ``storybook`` en storybook plugins bijgewerkt naar versie ``10.2.14``.
* [:gh:`2112`] ``README.rst`` bijgewerkt met Storybook link en correctie in badges en
  copyright.
* [:gh:`2104`]: Verwijderen in ongebruik geraakte NPM dependencies, ``jest`` en ``karma``
  test suite en configuratie (``karma.conf.js``) en configuratie bestanden (``stylelint.rc``,
  ``.babelrc`` en ``.jshintrc``).
* [:gh:`2166`]:  ``weasyprint`` bijgewerkt naar versie ``0.68``.
* [:gh:`2179`, :cve:`CVE-2025-13465`]: ``@utrecht/component-library-react`` bijgewerkt naar versie ``13.0.0``.
* [:gh:`2198`, :pr:`2197`]: Django bijgewerkt naar versie ``4.2.28``.
* Django bijgewerkt naar versie ``4.2.29``.
* [:gh:`2206`, :pr:`2207`]: `setuptools` bijgewerkt naar versie ``<81``.
* [:gh:`2178`, :cve:`CVE-2023-44270`]: ``autoprefixer`` bijgewerkt naar versie ``10.4.23``.
* [:gh:`2181`]: Alle (huidige) postcss waarschuwingen opgelost.
* [:pr:`2226`]: Verwijderde dubbele vermeldingen uit changelog.
* [:gh:`2228`]: ``vite`` configuratie verbeterd.
* [:gh:`2232`]: Bijgewerkte admin index-fixture.
* [:gh:`2082`]: Elasticsearch-verbindingscache gewist in tests.
* [:gh:`2251`, :cve:`CVE-2026-27606`]: ``rollup`` bijgewerkt naar versie ``^4.59.0``.
* ``urllib3`` bijgewerkt naar versie ``2.6.3``.
* ``protobuf`` bijgewerkt naar versie ``6.33.5``.
* ``sqlparse`` bijgewerkt naar versie ``0.5.5``.

2.0.4 (2026-03-19)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.0.4`.

Bugfixes
--------

* [:gh:`2307`] Correctie van ProseMirror velden in zaakstatus templates om HTML correct
  weer te geven. ``status.description`` en ``document_upload_description`` gebruiken nu
  het ``prosemirror_content`` filter in plaats van direct de ``.html`` property of
  zonder filter, zodat opmaak (vet, cursief, links) correct wordt gerenderd.
* [:gh:`2323`]: Correctie van Centric BRP HTTP header namen voor iConnect integratie
  (gebruik van 'x-request-*' in plaats van 'x-requests-*').
* [:gh:`2326`]: Correctie van Nederlandse vertalingen voor 'verwerking' header in
  Haalcentraal BRP configuratie (was onjuist vertaald als 'doelbinding').
* [:gh:`2280`]: Verbeteringen doorgevoerd aan de Mijn Taken-plugin op de homepagina. De
  titel heeft extra spacing gekregen, kaartjes openen nu in een nieuw tabblad en de
  aanduiding ‘Soort:’ is verwijderd.
* [:gh:`2332`]: KVK-nummer en vestigingsnummer worden nu beide meegestuurd naar het
  ZGW-backend bij het ophalen van zaken voor een eHerkenning-gebruiker met een vestiging,
  in plaats van alleen het vestigingsnummer.

Onderhoud
---------

* [:gh:`2314`, :cve:`CVE-2026-32597`]: ``PyJWT`` bijgewerkt naar versie ``2.10.1`` om
  kwetsbaarheid in ``crit`` header te mitigeren.
* ``Django`` bijgewerkt naar ``4.2.29``.

2.0.3 (2026-02-20)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.0.3`.

Bugfixes
--------

* [:gh:`2206`]: ``setuptools`` versie vastgezet op <81 om ``pkg_resources`` beschikbaar te
  houden voor legacy dependencies (``django-axes``, ``django-formtools``).
* [:gh:`2214`]: Datamigratie toegevoegd die oude ``djangocms_text_ckeditor_text`` tabel
  opruimt door CKEditor TextPlugin instanties te migreren naar het nieuwe Prosemirror
  formaat. HTML content wordt geconverteerd naar Prosemirror's JSON structuur, met
  fallback strategieën voor ongeldige HTML. Na succesvolle migratie wordt de oude
  tabel verwijderd.
* [:gh:`2208`]: Link plugin rendert nu correct HTML uit ProsemirrorModelField in plaats van
  markup als tekst weer te geven.
* [:gh:`2210`]: Exports en imports van de ZGW catalogi via bestanden gaat nu correct om
  met prosemirror velden. Tevens zullen via een datamigratie de bestaande velden in de
  ZGW catalogus gechecked worden op valide waarden voor de prosemirror velden.
* [:gh:`2209`, :pr:`2213`]: Ckeditor opnieuw toegevoegd aan INSTALLED_APPS voor
  compatibiliteit met mail-editor.

2.0.2 (2026-01-27)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.0.2`.

Bugfixes
--------

* [:gh:`2166`]: ``weasyprint`` bijgewerkt naar versie ``0.68``.

2.0.1 (2026-01-26)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.0.1`.

Bugfixes
--------

* [:gh:`2116`]: Naamgeving conflict tussen Prosemirror en Leaflet opgelost,
  waardoor de Prosemirror editor op alle pagina's naar verwachting werkt.
* [:gh:`2107`]: Productie logs worden weggeschreven als JSON voor
  gebruik in log analyse tools.
* [:gh:`2158`]: PDC product content editor mag nu ook lijsten gebruiken.
* [:gh:`2164`, :cve:`CVE-2026-22028`] ``preact`` bijgewerkt naar versie
  ``10.27.3``.

2.0.0 (2026-01-05)
==================

Voor een volledig overzicht van alle commits, zie :release:`v2.0.0`.

Deployment aandachtspunten
--------------------------

* OpenTelemetry ondersteuning is toegevoegd voor metrics en logging. De applicatie kan nu
  telemetrie data exporteren naar een OpenTelemetry collector via gRPC. Configuratie gebeurt
  via omgevingsvariabelen zoals gedocumenteerd in de `OpenTelemetry specificatie
  <https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/#general-sdk-configuration>`_.
  Belangrijke variabelen zijn:

  - ``OTEL_SDK_DISABLED`` (standaard: ``true``) - Zet op ``false`` om OpenTelemetry te activeren
  - ``OTEL_EXPORTER_OTLP_ENDPOINT`` - gRPC endpoint van de OpenTelemetry collector (bijv. ``http://otel-collector:4317``)
  - ``OTEL_EXPORTER_OTLP_HEADERS`` - Optionele headers voor authenticatie (bijv. ``Authorization=Basic ...``)
  - ``OTEL_EXPORTER_OTLP_METRICS_INSECURE`` (standaard: ``true``) - Sta onveilige verbindingen toe voor development

  De OpenTelemetry SDK is standaard uitgeschakeld en moet expliciet worden geactiveerd per
  deployment. De applicatie verwacht een gRPC OpenTelemetry collector endpoint.
* De YAML structuur van ``django-setup-configuration`` voor het configureren van het
  klantensysteem is aangepast. De nieuwe structuur is omschreven in de `documentatie
  <https://docs.openinwoner.nl/en/latest/configuration/index.html>`_.
* Zaaktype Configuraties die in eerdere versies zijn geëxporteerd, kunnen niet worden
  geïmporteerd in versie ``2.0.0`` vanwege wijzigingen in het database formaat. Upgrade
  eerst uw bronomgeving naar ``2.0.0`` zodat bron en bestemming hetzelfde formaat hanteren.
* De vervanging van CKEditor door Prosemirror vereiste het converteren van gegevens in HTML en
  markdown naar een nieuwe structuur. In sommige gevallen (vooral wanneer de gegevens tabellen
  of andere geavanceerde elementen bevatten) is de opmaak mogelijk niet behouden gebleven. In
  deze gevallen blijft de ruwe inhoud van de oorspronkelijke CKEditor behouden zonder opmaak.
  Controleer de opmaak van de inhoud van de rich text editor, met name voor de onderwerpen en
  de producten.
* De database migraties, die tijdens het deployen eenmalig zullen worden uitgevoerd,
  kunnen langer duren dan normaal voor installaties met een groot aantal gebruikers. Dit
  is een gevolg van nieuwe database indices die zijn toegevoegd in het kader van de de
  nieuwe eIDAS ondersteuning.
* Het aantal requests aan zaken API's is nu configureerbaar via een omgevingsvariabele ``ZGW_MAX_REQUESTS``
  (standaardwaarde is 8).
* De nieuwe omgevingsvariabele ``OIDC_FRONTEND_LOGOUT_WITH_HINTS`` (standaard: ``true``)
  bepaalt of hints zoals ``id_token_hint`` en ``post_logout_redirect_uri`` worden
  meegegeven bij OIDC frontend logout redirects. Wanneer het ID token gevoelige claims
  bevat die niet in de querystring van de user agent mogen verschijnen (bijvoorbeeld
  voor security compliance), kan deze variabele op ``false`` worden gezet om alleen naar
  het logout endpoint te redirecten zonder aanvullende parameters.
* Wanneer via de color-picker of in CSS een secundaire kleur wordt ingesteld die anders is dan
  de primaire kleur (CSS-variabelen ``--color-primary`` en ``--color-secondary``) is hier nu een
  stijl verandering te zien. Call-to-action elementen gebruiken nu altijd de primaire kleur. Hierdoor
  worden de knoppen in tegels niet langer in een afwijkende secundaire kleur weergegeven.
* Hou er rekening mee dat de nieuwe frontend web-componenten mogelijk niet meteen
  correct worden weergegeven bij het initieel laden van de pagina. Zorg dat u in dat
  geval een zogenaamde "hard refresh" doet om er zeker van te zijn dat de frontend
  javascript en CSS bestanden opnieuw worden geladen (in meeste browsers is dit de
  toetsencombinatie Shift/CTRL + F5).

Nieuwe features
---------------

* [:taiga-us:`3478`, :pr:`1953`, :pr:`2089`]: Extra OpenTelemetry metrics toegevoegd voor
  account- en profiel gerelateerde acties, zoals aanmeldingen, registraties,
  uitnodigingen en profielwijzigingen.
* [:taiga-us:`3461`, :taiga-ta:`3473`, :pr:`1932`]: Basisinfrastructuur voor
  OpenTelemetry toegevoegd, inclusief logging en metrics ondersteuning voor
  observability.
* [:taiga-us:`3408`, :pr:`1881`]: Nieuw selectiescherm voor eHerkenning-inlog met zoek-
  en dropdownfunctie voor betere UX waarmee gewiseld kan worden tussen vestigingen.
* [:taiga-us:`3450`, :taiga-ta:`3454`, :pr:`2067`]: CKEditor wordt vervangen door Prosemirror
* [:taiga-us:`3408`, :pr:`1948`]: Het selectiescherm voor eHerkenning-inlog met zoek-
  en dropdownfunctie aan Storybook toegevoegd.
* [:taiga-us:`3499`, :pr:`1962`]: WCAG toegankelijkheidsverbeteringen op de Profiel pagina
  en de zakenoverzichtspagina.
* [:taiga-us:`3492`, :pr:`1960`, :pr:`2001`]: Header en logo zijn verkleind; onderwerpen en zoekveld
  zijn omgewisseld op desktop; mobiele navigatie omgezet naar een overlay; mobiele welkomsttekst hoger
  geplaatst; welkomsttekst wordt nu los onder de bannerafbeelding weergegeven op desktop.
* [:taiga-us:`3508`, :pr:`1979`]: Alle logging aangepast om gebruikt te maken van ``structlog``,
  waardoor de logging data beter kan worden verwerkt door andere observability tools zoals
  Grafana.
* [:taiga-us:`3519`, :pr:`1981`]: Nieuw design van openstaande acties plugin op de
  homepagina geïmplementeerd.
* [:taiga-is:`3556`, :pr:`1995`]: Uitgaande requests worden nu gelogd als gestructureerde
  events met ``structlog``, waardoor ze beter verwerkt kunnen worden door observability tools.
* [:taiga-us:`3512`, :pr:`2003`]: De taken die worden weergegeven onder 'Openstaande acties' en
  'Mijn taken' zijn nu samengevoegd en worden nu samen weergegeven onder 'Mijn taken'.
* [:taiga-is:`3321`, :pr:`2008`]: Dubbele links in sitemap verwijderd.
* [:taiga-us:`3510`, :pr:`1988`, :pr:`2002`]: CMS-plugin toegevoegd voor links naar andere
  portalen van de gemeente.
* [:taiga-us:`3511`, :taiga-is:`3583`, :taiga-is:`3531`, :pr:`1996`, :pr:`2022`]: Front-end voor CMS-plugin
  voor links naar andere portalen gebouwd, inclusief nieuwe design-tokens volgens NLDS conventies. Opmaak is
  verbeterd voor inhoud met langere linkteksten die naar een nieuwe regel worden afgebroken.
* [:taiga-us:`3509`, :pr:`1997`]: Ondersteuning voor eIDAS login via OIDC is toegevoegd.
* [:taiga-us:`3575`, :pr:`2020`, :pr:`2037`, :pr:`2042`, :pr:`2058`]: CMS plug-in 'Mijn Zaken' aangemaakt voor het
  ontsluiten van zaken in de startpagina.
* [:taiga-us:`3574`, :pr:`2026`]: Aantal requests aan zaken API's configureerbaar gemaakt via
  omgevingsvariabele.
* [:taiga-us:`3576`, :pr:`2034`]: Front-end voor CMS plug-in 'Mijn Zaken' gebouwd met design-tokens
  volgens het NLDS principe.
* [:taiga-us:`3596`, :pr:`2036`]: Hints (zoals ``id_token_hint`` en
  ``post_logout_redirect_uri``) bij OIDC frontend logout zijn nu optioneel
  configureerbaar via de omgevingsvariabele ``OIDC_FRONTEND_LOGOUT_WITH_HINTS``. Dit
  voorkomt dat gevoelige claims in de querystring van de user agent terechtkomen, wat
  belangrijk kan zijn voor security audits (zoals PENTests) van bijvoorbeeld DigiD.
  Standaard blijven de hints ingeschakeld om het huidige gedrag te behouden.
* [:taiga-us:`3580`, :pr:`2033`]: De zoekfunctie kan nu worden uitgeschakeld in de Algemene Configuratie.
* [:taiga-is:`3600`, :pr:`2046`]: 'Signing requests' toegevoegd aan admin. Beheerders kunnen nu een CSR
  (Certificate Signing Request) genereren in de admin via 'Datakoppelingen > Ondertekeningsverzoeken'.
* [:taiga-us:`3579`, :pr:`2049`, :pr:`2056`, :pr:`2064`]: Het commando om de ZGW Catalogus te importeren geeft
  nu uitgebreidere informatie (bijvoorbeeld welke zaaktypes wel zijn ontvangen maar niet
  gesynchroniseerd vanwege een geconfigureerd filter), en zorgt ervoor dat alle velden
  uit de API correct worden overgenomen in de lokale versie van de catalogus. ZGW objecten
  die niet meer in de API gevonden worden, worden nu gemarkeerd met een ``found_in_api``
  vlag zodat verweesde configuratie makkelijk kan worden geïdentificeerd.
* [:taiga-us:`3578`, :pr:`2043`]: Nieuw Front-end ontwerp voor CMS plug-in 'Balie Afspraken' gebouwd met
  design-tokens volgens het NLDS principe.
* [:taiga-us:`3615`, :pr:`2051`, :pr:`2065`]: Zaken en open formulieren hebben nu
  verschillende teksten voor de status en actieknop/link en op de Home pagina. Het
  zaaknummer wordt alleen getoond voor reguliere zaken, niet voor formulieren.
* [:taiga-us:`3606`]: Experimentele client geïmplementeerd met mock data ter ondersteuning van het ontwikkelen
  van de 'Mijn Afval' module.
* [:pr:`1983`]: Optie toegevoegd om zaken rollen te filteren op type betrokkene
  (‘natuurlijke persoon’, ‘niet-natuurlijke persoon’, ‘vestiging’).

Bugfixes
--------

* [:taiga-is:`3518`, :pr:`2000`]: ``maykin-django-prosemirror`` bijgewerkt naar versie
  ``0.3.0``, waardoor het te vroeg laden van de prosemirror JS op bepaalde admin
  pagina's is verholpen.
* [:taiga-is:`3561`, :pr:`1995`]: CMS Categories plugin probeert nu niet meer om zaken
  op te halen wanneer er geen ZGW backend is geconfigureerd.
* [:taiga-is:`3559`, :pr:`1994`]: OpenKlant2 service veld in admin is nu nullable, zodat
  configuraties kunnen worden opgeslagen zonder dat een service is ingesteld.
* [:taiga-is:`2522`:, :pr:`1969`]: Zaken die niet volledig opgehaald kunnen worden uit
  het zaaksysteem worden nu gefilterd uit de zakenlijst om te voorkomen dat de gehele
  lijst van Mijn Zaken toegankelijk blijft.
* [:taiga-is:`3494`: :pr:`1955`]: Verhelpen bug waardoor er sporadisch errors werden
  getoond tijdens het zoeken naar zaken via de algemene zoek-functie.
* [:taiga-is:`3495`: :pr:`1956`]: Bij het aanmaken van contactmomenten onder een zaak
  in OpenKlant2 werd de zaak omschrijving als onderwerp gebruikt. Dit veld is in
  OpenKlant2 echter verplicht, en de omschrijving kan leeg zijn, hetgeen sporadisch tot
  errors leidde. We gebruiken nu de zaak identificatie en een standaard tekst, die
  altijd aanwezig is.
* [:taiga-is:`3486`: :pr:`1946`]: Menu-items op pagina 'Mijn Zaken' worden niet langer
  dubbel getoond in de sidebar en het dropdownmenu.
* [:taiga-is:`3480`, :pr:`1934`]: De paginering van de contactmomenten lijstweergave
  ontbrak, maar is nu toegevoegd.
* [:taiga-is:`3483`,  :pr:`1937`]: Typo's in BRP API request headers verholpen
  (``x-requets-*`` naar ``x-requests-*``).
* [:taiga-is:`3477`: :pr:`1935`]: Wanneer er geen CMS-pagina's zijn en het menu leeg is,
  dan wordt de zijnavigatie nu onzichtbaar, zodat de rest van de inhoud niet meer te smal
  wordt weergegeven.
* [:taiga-is:`3484`]: De pagina voor contactmomenten crashte wanneer het contactformulier
  niet was geconfigureerd.
* [:taiga-is:`3479`: :pr:`1940`]: Ongepubliceerde CMS pagina's worden niet meer
  weergegeven in de zijnavigatie.
* [:taiga-is:`3493`: :pr:`1954`]: Paginering op contactmomenten lijst wordt nu correct
  weergegeven.
* [:taiga-is:`3497`: :pr:`1958`]: Het ophalen van vragen in Openklant geeft geen
  foutmeldingen meer als er ook anonieme vragen voorkomen in de backend.
* [:pr:`1972`]: Informatieobjecttpen die bij de ZGW synchronisatie niet kunnen worden
  opgehaald zullen worden overgeslagen, zodat de overgebleven objecten wel
  gesynchroniseerd kunnen worden.
* [:taiga-is:`3520`, :pr:`1967`]: Missende labels hersteld, die tijdens de migratie voor sommige
  Prosemirror-velden niet waren gekopieerd.
* [:taiga-is:`3519`: :pr:`1966`]: Probleem opgelost in de side menu waarbij de
  'mijn vragen' item niet geselecteerd wordt als huidige pagina.
* [:taiga-is:`3507`: :pr:`1963`]: Verander kleur van menu items bij actieve en hover status
  naar de correcte primaire kleur.
* [:taiga-is:`3525`: :pr:`1978`]: De positie van CMS-pagina's bepaalt niet langer welke
  items worden weergegeven in het verkorte dropdown menu. Menu-items worden nu alleen
  getoond in het dropdown menu als er geen sidenav beschikbaar is en als ze expliciet
  zijn geconfigureerd (op dit moment alleen de link naar "Mijn Profiel").
* [:taiga-is:`3521`, :pr:`1975`]: Probleem opgelost waar de notificatie en mobiele welkom tekst
  overlay op de home pagina in elkaar overlopen.
* [:taiga-is:`3530`: :pr:`1984`]: Uitkeringspagina's tonen nu correct het verkorte
  dropdown menu wanneer er geen sidenav beschikbaar is.
* [:taiga-ta:`3557`, :pr:`1987`]: Ontbrekende verplichte velden toegevoegd aan de
  Subscription detail admin, waardoor het weer mogelijk is om nieuwe Subscription
  objecten aan te maken.
* [:taiga-is:`3507`: :pr:`1993`]: De vaste NLDS-huisstijlkleuren (primaire-, secundaire en accent-
  kleuren) kunnen nu worden overschreven met de kleuren van de colorpicker.
* [:taiga-is:`3471`: :pr:`2007`]: De paginatitel van de sitemap verandert nu mee met de in de
  configuratie meegegeven site-naam.
* [:taiga-dimpact:`358`, :pr:`2009`]: Het alternatieve telefoonnummer wordt nu correct verwerkt
  vanuit de eSuite.
* [:taiga-is:`3590`: :pr:`2030`]: Bug opgelost waarbij tablet gebruikers geen volledig uitgevuld
  navigatie menu zagen.
* [:taiga-is:`3572`: :pr:`2019`]: De kleuren van call-to-action links en knoppen in tegels komen
  nu overeen met de primaire kleur zoals die in de Figma designs vastgelegd is.
* [:taiga-is:`3588`, :pr:`2029`]: Ontbrekende logout URL voor reguliere gebruikers is
  toegoevegd, en de logica voor alle login types is opgeschoond.
* [:taiga-is:`3599`, :pr:`2045`]: Bij het bekijken van de bron code van componenten in Storybook
  wordt nu de correcte styling getoond.
* [:taiga-ta:`3636`, :pr:`2068`]: Automatisch toegevoegen van een extra veelgestelde vraag in
  product admin is uitgezet.
* [:taiga-is:`3537`, :taiga-is:`3321`, :pr:`2061`]: Sitemap bijgewerkt: duplicaten verwijderd,
  structuur vereenvoudigd.

Onderhoud
---------

* [:pr:`2044`]: ``django-simple-certmanager`` bijgewerkt naar versie ``2.5.0``.
* [:pr:`2039`]: ``locust`` bijgewerkt naar versie ``2.39.1``.
* [:pr:`2039`]: ``jinja2`` bijgewerkt naar versie ``3.1.6``.
* [:pr:`2024`]: ``brotli`` bijgewerkt naar versie ``1.2.0``.
* [:pr:`1943`]: ``waitress`` bijgewerkt naar versie ``3.0.2``.
* [:pr:`1943`]: ``Flask-CORS`` bijgewerkt naar versie ``6.0.1``.
* [:pr:`1944`]: ``djangorestframework`` bijgewerkt naar versie ``3.16.1``.
* [:taiga-us:`3461`, :taiga-ta:`3472`, :pr:`1834`]: Python versie bijgewerkt naar
  ``v3.12``.
* [:taiga-us:`3450`, :pr:`1927`]: ``maykin-django-prosemirror`` dependency toegevoegd.
* [:taiga-ta:`3473`, :pr:`1931`]: ``maykin-common`` dependency toegevoegd.
* [:pr:`1942`] ``sqlparse`` bijgewerkt naar versie ``0.5.3``.
* [:pr:`1951`] ``django`` bijgewerkt naar versie ``4.2.25``.
* [:pr:`2014`] ``django`` bijgewerkt naar versie ``4.2.26``.
* [:pr:`2048`] ``django`` bijgewerkt naar versie ``4.2.27``.
* [:taiga-is:`3496`, :pr:`1957`]: De ``django-setup-configuration`` structuur voor
  configuratie van het klantensysteem is gereorganiseerd om de structuur van het
  beheerscherm te volgen, met een overkoepelend config en sub-configs voor eSuite en
  Openklant.
* [:taiga-ta:`3454`]: ``django-prosemirror`` bijgewerkt naar nieuwste versie
* [:taiga-us:`1514`, :pr:`1976`]: Vertalingen bijgewerkt.
* [:pr:`1974`] De primaire CI testsuite draait op enhanced runner met meer cores,
  en testen voor migrations zijn afgesplitst in een eigen pipeline.
* [:pr:`1977`] Logging is uitgeschakeld in de CI test runs.
* [:pr:`1982`] ``playwright`` (npm) bijgewerkt naar ``>=1.55.1``.
* [:pr:`1980`] Cache decorator ondersteunt kwargs met default argumenten, en maakt
  correct onderscheid tussen ``None`` en ``"None"`` waarden.
* [:pr:`1991`, :taiga-is:`3626`] Vervang het woord "notificaties" met "meldingen"
  omwille van de B1 taaleis.
* [:pr:`2031`] Verouderde ``mozilla-django-oidc-db`` cache-instellingen verwijderd.
* [:pr:`2041`]: ``certifi`` bijgewerkt naar versie ``2025.11.12``.
* [:taiga-us:`3581`, :pr:`2050`]: Vertalingen bijgewerkt.
* [:pr:`2018`, :pr:`2063`] ``objects-api-client-django`` bijgewerkt naar nieuwste
  versie ``0.5.0``.
* [:pr:`2057`]: ``node`` bijgewerkt naar versie ``24.12`` en ``node:20-bookworm-slim``
  bijgewerkt naar ``node:24-bookworm-slim`` in Docker container.
* [:pr:`2070`]: ``fonttools`` bijgewerkt naar versie ``4.46.1``, ``cryptography``
  bijgewerkt naar ``45.0.7``, ``webob`` bijgewerkt naar ``1.8.9``, en ``urllib3``
  bijgewerkt naar ``2.6.2``.
* [:pr:`2087`]: ``cbor2`` bijgewerkt naar versie ``5.8.0``.
* [:pr:`2054`]: ``webpack`` volledig vervangen met ``vite``.

1.35.3 (2025-11-24)
===================

Voor een volledig overzicht van alle commits, zie :release:`v1.35.3`.

Deployment aandachtspunten
--------------------------

* De nieuwe omgevingsvariabele ``OIDC_FRONTEND_LOGOUT_WITH_HINTS`` (standaard: ``true``)
  bepaalt of hints zoals ``id_token_hint`` en ``post_logout_redirect_uri`` worden
  meegegeven bij OIDC frontend logout redirects. Wanneer het ID token gevoelige claims
  bevat die niet in de querystring van de user agent mogen verschijnen (bijvoorbeeld
  voor security compliance), kan deze variabele op ``false`` worden gezet om alleen naar
  het logout endpoint te redirecten zonder aanvullende parameters.


Nieuwe features
---------------

* [:taiga-us:`3596`, :pr:`2036`]: Hints (zoals ``id_token_hint`` en
  ``post_logout_redirect_uri``) bij OIDC frontend logout zijn nu optioneel
  configureerbaar via de omgevingsvariabele ``OIDC_FRONTEND_LOGOUT_WITH_HINTS``. Dit
  voorkomt dat gevoelige claims in de querystring van de user agent terechtkomen, wat
  belangrijk kan zijn voor security audits (zoals PENTests) van bijvoorbeeld DigiD.
  Standaard blijven de hints ingeschakeld om het huidige gedrag te behouden.

1.35.2 (2025-11-13)
===================

Voor een volledig overzicht van alle commits, zie :release:`v1.35.2`.

Onderhoud
---------

* [:pr:`2014`]: ``django`` bijgewerkt naar versie ``4.2.26``.
* [:pr:`2024`]: ``brotli`` bijgewerkt naar versie ``1.2.0``.

Bugfixes
--------

* [:taiga-dimpact:`358`, :pr:`2009`]: Het alternatieve telefoonnummer wordt nu correct
  verwerkt vanuit de eSuite.
* [:taiga-is:`3321`, :pr:`2008`]: Dubbele links in sitemap verwijderd.

1.35.2 (2025-11-13)
===================

Voor een volledig overzicht van alle commits, zie :release:`v1.35.2`.

Onderhoud
---------

* [:pr:`2014`]: ``django`` bijgewerkt naar versie ``4.2.26``.
* [:pr:`2024`]: ``brotli`` bijgewerkt naar versie ``1.2.0``.

Bugfixes
--------

* [:taiga-dimpact:`358`, :pr:`2009`]: Het alternatieve telefoonnummer wordt nu correct
  verwerkt vanuit de eSuite.
* [:taiga-is:`3321`, :pr:`2008`]: Dubbele links in sitemap verwijderd.

1.35.1 (2025-10-29)
===================

Voor een volledig overzicht van alle commits, zie :release:`v1.35.1`.

Bugfixes
--------

* [:taiga-is:`3561`, :pr:`1995`]: CMS Categories plugin probeert nu niet meer om zaken
  op te halen wanneer er geen ZGW backend is geconfigureerd.
* [:taiga-is:`2522`:, :pr:`1969`]: Zaken die niet volledig opgehaald kunnen worden uit
  het zaaksysteem worden nu gefilterd uit de zakenlijst om te voorkomen dat de gehele
  lijst van Mijn Zaken toegankelijk blijft.
* [:taiga-is:`3494`: :pr:`1955`]: Verhelpen bug waardoor er sporadisch errors werden
  getoond tijdens het zoeken naar zaken via de algemene zoek-functie.
* [:taiga-is:`3495`: :pr:`1956`]: Bij het aanmaken van contactmomenten onder een zaak
  in OpenKlant2 werd de zaak omschrijving als onderwerp gebruikt. Dit veld is in
  OpenKlant2 echter verplicht, en de omschrijving kan leeg zijn, hetgeen sporadisch tot
  errors leidde. We gebruiken nu de zaak identificatie en een standaard tekst, die
  altijd aanwezig is.
* [:taiga-is:`3486`: :pr:`1946`]: Menu-items op pagina 'Mijn Zaken' worden niet langer
  dubbel getoond in de sidebar en het dropdownmenu.
* [:taiga-is:`3480`, :pr:`1934`]: De paginering van de contactmomenten lijstweergave
  ontbrak, maar is nu toegevoegd.
* [:taiga-is:`3477`: :pr:`1935`]: Wanneer er geen CMS-pagina's zijn en het menu leeg is,
  dan wordt de zijnavigatie nu onzichtbaar, zodat de rest van de inhoud niet meer te smal
  wordt weergegeven.
* [:taiga-is:`3483`,  :pr:`1937`]: Typo's in BRP API request headers verholpen
  (``x-requets-*`` naar ``x-requests-*``).
* [:taiga-is:`3484`]: De pagina voor contactmomenten crashte wanneer het contactformulier
  niet was geconfigureerd.
* [:taiga-is:`3479`: :pr:`1940`]: Ongepubliceerde CMS pagina's worden niet meer
  weergegeven in de zijnavigatie.
* [:taiga-is:`3493`: :pr:`1954`]: Paginering op contactmomenten lijst wordt nu correct
  weergegeven.
* [:taiga-is:`3497`: :pr:`1958`]: Het ophalen van vragen in Openklant geeft geen
  foutmeldingen meer als er ook anonieme vragen voorkomen in de backend.
* [:taiga-is:`3519`: :pr:`1966`]: Probleem opgelost in de side menu waarbij de
  'mijn vragen' item niet geselecteerd wordt als huidige pagina.
* [:pr:`1972`]: Informatieobjecttpen die bij de ZGW synchronisatie niet kunnen worden
  opgehaald zullen worden overgeslagen, zodat de overgebleven objecten wel
  gesynchroniseerd kunnen worden.
* [:taiga-is:`3525`: :pr:`1978`]: De positie van CMS-pagina's bepaalt niet langer welke
  items worden weergegeven in het verkorte dropdown menu. Menu-items worden nu alleen
  getoond in het dropdown menu als er geen sidenav beschikbaar is en als ze expliciet
  zijn geconfigureerd (op dit moment alleen de link naar "Mijn Profiel").
* [:taiga-is:`3589`, :pr:`2028`]: de omgekeerde migratie voor het toevoegen van
  gedeeltelijke rechten  voor de algemene configuratie geeft geen foutmelding meer
  wanneer er geen rechten bestaan

Onderhoud
---------

* [:pr:`1980`] Cache decorator ondersteunt kwargs met default argumenten, en maakt
  correct onderscheid tussen ``None`` en ``"None"`` waarden.
* [:pr:`1982`] ``playwright`` (npm) bijgewerkt naar ``>=1.55.1``.
* [:taiga-ta:`3557`, :pr:`1987`]: Ontbrekende verplichte velden toegevoegd aan de
  Subscription detail admin, waardoor het weer mogelijk is om nieuwe Subscription
  objecten aan te maken.


1.35.0 (2025-09-18)
===================

Voor een volledig overzicht van alle commits, zie :release:`v1.35.0`.

Deployment aandachtspunten
--------------------------

* Het ``zgw_dev_status`` management commando is verwijderd.
* Het contactformulier is omgezet naar een CMS pagina. Verifieer na deployment de
  beschrijvingen van het contactformulier.

Nieuwe features
---------------

* [:taiga-us:`3370`, :pr:`1888`]: Navigatiemenu-items correct weergegeven op
  verschillende schermbreedtes; ``@gemeente-denhaag/side-navigation`` bijgewerkt naar
  ``4.0.2``, waardoor notificatiebadges in navigatiemenu-items de rode indicator niet
  meer tonen.
* [:taiga-us:`3406`, :pr:`1872`]: Het contactformulier wordt omgezet in een CMS-pagina.
  In plaats van één beschrijving heeft het contactformulier nu twee beschrijvingen, één
  voor geauthenticeerde en één voor anonieme gebruikers. De oude beschrijving wordt naar
  beide nieuwe velden gekopieerd. Pas één of beide beschrijvingen naar behoefte aan.
* [:pr:`1901`, :taiga-ta:`3447`]: ID en abonnement status toegevoegd als alleen-lezen
  velden in de admin detailpagina van de Webhook abonnementen.
* [:taiga-us:`3407`, :pr:`1873`]: De mogelijkheid voor admin gebruikers om een custom
  Javascript bestand te uploaden dat automatisch op alle pagina's van de website wordt
  geladen. Deze functionaliteit wordt gecontroleerd door de ``ALLOW_CUSTOM_JS``
  environment variabele die op deployment niveau moet worden ingesteld.
* [:taiga-us:`3317`, :pr:`1890`]: Er is een nieuwe flag toegevoegd op de ZGW API sets
  (``ZGWApiGroupConfig``) om, bij het opvragen van zaken, gebruik te maken van de
  ``rol__betrokkeneIdentificatie__nietNatuurlijkPersoon__kvkNummer`` en
  ``rol__betrokkeneIdentificatie__nietNatuurlijkPersoon__vestigingsNummer`` query
  parameters, die sinds Open Zaak 1.20 beschikbaar zijn, in plaats van
  ``rol__betrokkeneIdentificatie__vestiging__vestigingsNummer`` en
  ``rol__betrokkeneIdentificatie__nietNatuurlijkPersoon__innNnpId``. Deze flag staat
  standaard uit en moet expliciet aangezet worden voor een specifieke API set in het
  beheerscherm. Zie de documentatie onder "Open Zaak" voor verdere informatie.
* [:taiga-is:`3816`, :pr:`1865`]: Het e-mailverificatiebericht voor nieuwe gebruikers is
  nu configureerbaar.
* [:taiga-us:`2942`, :pr:`1896`, :pr:`1924`]: Er zijn nieuwe rechten toegevoegd waarmee
  gebruikers uitsluitend op specifieke subsets van de Algemene configuratie
  beheer-toegang kunnen ontvangen (kleuren, afbeeldingen, waarschuwingsbanner,
  paginateksten, helpteksten).
* [:taiga-us:`3405`, :pr:`1889`, :pr:`1916`] De documentatie is op verschillende punten
  bijgewerkt en verbeterd.
* [:taiga-us:`3449`, :pr:`1904`]: Verbeterde logmelding voor mislukte API-services
  tijdens updates van gebruikersprofielen

Bugfixes
--------

* [:taiga-is:`3445`, :pr:`1898`]: De sjabloontag field_as_widget ging er onterecht
  vanuit dat het primaire argument een formulierveld was en veroorzaakte daardoor
  sporadisch fouten.
* [:taiga-is:`3459`: :pr:`1908`]: Haal de CMS-pagina voor het contactformulier op basis
  van de sjabloon in plaats van de plug-in (zodat de pagina in de voettekst wordt
  gekoppeld zodra deze is aangemaakt).
* [:taiga-is:`3377`,  :pr:`1917`]: De ``static/bundles/images`` map wordt nu correct
  opgebouwd in de Docker container, waardoor o.m. `marker-icon.png` bestanden correct
  ontsloten worden.
* [:taiga-is:`3466`, :pr:`1922`]: De bitnami images in CI en docker-compose zijn
  vervangen met de officiële Elasticsearch images.
* [:taiga-ta:`3460`, :taiga-us:`3449`, :pr:`1904`]: Het indienen van lege tekstwaarden tijdens
  het bijwerken van het profiel, wat leidde tot fouten in eSuite klant, is opgelost.
* [:pr:`1919`] De docker-compose variabelen voor de Elasticsearch verbinding gebruiken
  nu de verplichte, volledig gekwalificeerde versie van de URL.

Onderhoud
---------

* [:taiga-ta:`3465`, :pr:`1919`] Het Docker start script ondersteunt optioneel het
  kopieren van static files naar een daarvoor aangewezen volume.
* [:cve:`CVE-2024-53899`, :pr:`1892`] ``virtualenv`` bijgewerkt naar versie ``20.34.0``.
* [:pr:`1897`] Het legacy management commando ``zgw_dev_status`` is verwijderd, alsmede
  legacy code voor het beheren van een "default" ZGW API Group.
* [:cve:`CVE-2024-47081`, :cve:`CVE-2024-35195`, :pr:`1905`] ``requests`` bijgewerkt
  naar versie ``2.32.5``.
* [:cve:`CVE-2024-37891`, :cve:`CVE-2024-35195`, :pr:`1905`] ``urllib3`` bijgewerkt naar
  versie ``2.5.0``.
* [:pr:`1905`] ``vcrpy`` bijgewerkt naar versie ``7.0.0``.
* [:pr:`1918`]: ``maykin-2fa`` bijgewerkt naar versie ``1.0.2``.
* [:pr:`1907`, :pr:`1915`, :cve:`CVE-2025-7783`]: ``inline-css`` verwijderd en ``form-data`` override
  bijgewerkt om :cve:`CVE-2025-7783` te mitigeren.

1.34.2 (2025-10-07)
===================

Voor een volledig overzicht van alle commits, zie :release:`v1.34.2`.

Bugfixes
--------
* [:taiga-is:`3493`: :pr:`1954`]: Paginering op contactmomenten lijst wordt nu correct
  weergegeven.

1.34.1 (2025-10-02)
===================

Voor een volledig overzicht van alle commits, zie :release:`v1.34.1`.

Bugfixes
--------

* [:taiga-is:`3377`,  :pr:`1917`]: De ``static/bundles/images`` map wordt nu correct
  opgebouwd in de Docker container, waardoor o.m. `marker-icon.png` bestanden correct
  ontsloten worden.
* [:taiga-is:`3480`, :pr:`1934`]: De paginering van de contactmomenten lijstweergave
  ontbrak, maar is nu toegevoegd.
* [:taiga-is:`3483`,  :pr:`1937`]: Typo's in BRP API request headers verholpen
  (``x-requets-*`` naar ``x-requests-*``).
* [:taiga-is:`3477`: :pr:`1935`]: Wanneer er geen CMS-pagina's zijn en het menu leeg is,
  dan wordt de zijnavigatie nu onzichtbaar, zodat de rest van de inhoud niet meer te smal
  wordt weergegeven.
* [:taiga-is:`3479`: :pr:`1940`]: Ongepubliceerde CMS pagina's worden niet meer
  weergegeven in de zijnavigatie.
* [:taiga-is:`3486`: :pr:`1946`]: Menu-items op pagina 'Mijn Zaken' worden niet langer
  dubbel getoond in de sidebar en het dropdownmenu.
* [:taiga-is:`3445`, :pr:`1898`]: De sjabloontag field_as_widget ging er onterecht
  vanuit dat het primaire argument een formulierveld was en veroorzaakte daardoor
  sporadisch fouten.
* [:taiga-is:`3466`, :pr:`1922`]: De bitnami images in CI en docker-compose zijn
  vervangen met de officiële Elasticsearch images.
* [:taiga-ta:`3460`, :taiga-us:`3449`, :pr:`1904`]: Het indienen van lege tekstwaarden
  tijdens het bijwerken van het profiel, wat leidde tot fouten in eSuite klant, is
  opgelost.

Onderhoud
---------

* [:pr:`1907`, :pr:`1915`, :cve:`CVE-2025-7783`]: ``inline-css`` verwijderd en ``form-data`` override
  bijgewerkt om :cve:`CVE-2025-7783` te mitigeren.
* [:taiga-is:`3466`, :pr:`1922`]: De bitnami images in CI en docker-compose zijn
  vervangen met de officiële Elasticsearch images.
* [:pr:`1951`] ``django`` bijgewerkt naar versie ``4.2.25``.

1.34.0 (2025-09-03)
===================

Voor een volledig overzicht van alle commits, zie :release:`v1.34.0`.

Nieuwe features
---------------

* [:taiga-us:`3368`, :pr:`1839`]: Een anoniem ingevuld contactformulier wordt nu ook in
  de OpenKlant2 backend opgeslagen.
* [:taiga-us:`3370`, :pr:`1837`, :pr:`1869`]: Het navigatiemenu is nu conform het NL
  Design System op de meeste pagina's aan de linkerkant van het scherm geplaatst.
  Sommige detailpagina's behouden voorlopig het dropdownmenu in afwachting van nieuwe
  designs.

Bugfixes
--------

* [:taiga-is:`3396`, :taiga-is:`3395`, :pr:`1852`, :pr:`1853`]: Verschillende problemen
  bij het ophalen van contactmomenten uit OpenKlant2 zijn opgelost.
* [:taiga-is:`3389`, :pr:`1845`]: De synchronisatie van gebruikersprofielen met
  OpenKlant gebeurt nu ook direct na registratie, niet alleen na inloggen.
* [:taiga-is:`3375`, :pr:`1868`]: Correct afbreken van lange woorden en e-mailadressen
  in smalle tegels, zoals bij productlocaties.
* [:taiga-dimpact:`297`, :pr:`1866`]: Het verwijderen van websites en het toevoegen van
  sites naast de primaire website wordt voorkomen.

Onderhoud
---------

* [:taiga-us:`3393`, :pr:`1871`]: Kleine tekstuele verbeteringen zijn doorgevoerd om de
  teksten B1-conform te maken.
* [:pr:`1878`]: Aanpassen pipeline for het bijhouden en publiceren van de changelog op
  de documentatie pagina.
* [:pr:`1884`]: ``django-setup-configuration`` bijgewerkt naar versie ``0.9.0``. Hiermee
  ondersteunt Open Inwoner het verwijzen naar environment variables in de setup
  configuration YAML bestanden.
* [:pr:`1886`, :cve:`CVE-2025-57833`]: ``django`` bijgewerkt naar versie ``4.2.24``,
  waarmee een `beveiligingsissue met severity "high"
  <https://www.djangoproject.com/weblog/2025/sep/03/security-releases/>`_ wordt
  opgelost.
