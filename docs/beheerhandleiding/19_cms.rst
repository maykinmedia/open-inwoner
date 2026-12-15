.. _cms:

.. _hoofdstuk-19:

=======
19. CMS
=======

U vindt de onderdelen van dit hoofdstuk in het menu onder **Beheer > CMS**.

Met het CMS (Django CMS 5) beheert u de pagina's van Open Inwoner: de menustructuur, de inhoud van de pagina's en de koppeling van pagina's aan de onderdelen van Open Inwoner (zoals Mijn Zaken of Mijn Profiel). Middels het CMS kunt u eenvoudig pagina's aanmaken, publiceren, verplaatsen en uit het menu halen. Tevens kunt u als beheerder via het CMS wijzigingen direct op de website doorvoeren zonder dat u hiervoor in de beheeromgeving naar de configuratie hoeft te gaan.

Alle wijzigingen aan pagina's verlopen via versiebeheer: een wijziging is pas zichtbaar voor bezoekers nadat u deze heeft gepubliceerd. Zie :ref:`hoofdstuk 19.1.11 <hoofdstuk-19-1-11>`.


.. _hoofdstuk-19-1:

19.1. Pagina's
==============

**Locatie in het menu:** Beheer > CMS > Pagina inhoudelijk

U opent het paginaoverzicht via het menu Beheer > CMS > Pagina inhoudelijk, in het screenshot rood omkaderd. Hier ziet u de boomstructuur van het menu van Open Inwoner.

.. image:: images/cms-admin-menu-pages.png
   :alt: Het menu CMS met daarin Pagina's
   :width: 700px

U kunt hier eenvoudig allerlei wijzigingen aanbrengen aan dit menu. Zo kunt u de volgorde van de menu items veranderen, de items aan applicaties koppelen, de status van een pagina wijzigen, items toevoegen of verwijderen, items (tijdelijk) uit het menu halen, kopiëren en pagina's wijzigen.

.. image:: images/cms-pagetree.png
   :alt: Het paginaoverzicht met de boomstructuur van het menu
   :width: 700px

Rechtsonder in het overzicht vindt u de knop :guilabel:`Legenda`, met een uitleg van alle icoontjes en gekleurde bolletjes in de boomstructuur.


.. _hoofdstuk-19-1-1:

19.1.1. Menu items verslepen
----------------------------

Door de titel van een menu item aan te klikken en de muisknop ingedrukt te houden kunt u de plek in het menu (de boomstructuur) wijzigen. Dit kunt u doen middels drag-and-drop. Wanneer u een item versleept krijgt u een blauwe pop-up met het betreffende item en wordt er met een blauwe lijn weergegeven waar het item wordt geplaatst als u het loslaat.

.. image:: images/cms-pagetree-drag.png
   :alt: De titel van de pagina die u versleept in het paginaoverzicht
   :width: 700px


.. _hoofdstuk-19-1-2:

19.1.2. Een pagina als startpagina instellen
--------------------------------------------

De startpagina (de homepage) is aangegeven met het icoontje van het lichtgrijze huisje. De eerste pagina die u aanmaakt wordt automatisch de startpagina.

Wanneer u een andere pagina als startpagina wilt instellen, dan selecteert u in het actiemenu (de drie puntjes) achter de betreffende pagina :guilabel:`Instellen als startpagina`. Deze optie is alleen beschikbaar voor pagina's op het hoogste niveau. Wanneer u dit heeft gedaan komt het icoontje van het huisje achter de geselecteerde pagina te staan. Zie :ref:`hoofdstuk 19.7 <hoofdstuk-19-7>` voor het inrichten van de homepage.

.. image:: images/homepage-set-as-home.png
   :alt: Het actiemenu van een pagina met de optie Instellen als startpagina
   :width: 700px


.. _hoofdstuk-19-1-3:

19.1.3. Gekoppelde applicatie wijzigen
--------------------------------------

Pagina's die aan een applicatie gekoppeld zijn (zie :ref:`hoofdstuk 19.4 <hoofdstuk-19-4>`) hebben een grijs icoontje met puzzelstukjes achter de titel.

.. image:: images/cms-pagetree-apphook.png
   :alt: Het icoontje van de gekoppelde applicatie in het paginaoverzicht
   :width: 700px

Wanneer u met de muis over dit icoontje gaat, ziet u welke applicatie gekoppeld is. Door op het icoontje te klikken komt u in het scherm met geavanceerde instellingen, waar bij "Applicatie" de gekoppelde applicatie kan worden aangepast. Zie het rode kader in het onderstaande screenshot. Klik na het wijzigen op :guilabel:`Opslaan` om de wijzigingen door te voeren.

.. image:: images/cms-advanced-settings-apphook.png
   :alt: Geavanceerde instellingen met de gekoppelde applicatie
   :width: 700px


.. _hoofdstuk-19-1-4:

19.1.4. Status wijzigen
-----------------------

In de kolom 'NL' ziet u per pagina een gekleurd bolletje. De kleur van het bolletje geeft de status van de pagina aan (zie ook :ref:`hoofdstuk 19.1.11 <hoofdstuk-19-1-11>` over versiebeheer):

- **Groen** — Gepubliceerd: de pagina is gepubliceerd en zichtbaar voor bezoekers.
- **Blauw (knipperend)** — Aangepast: de pagina is gepubliceerd, en er is daarnaast een conceptversie met nog niet gepubliceerde wijzigingen.
- **Wit met blauwe rand** — Concept: de pagina is nog nooit gepubliceerd. Dit is de status van een nieuwe pagina.
- **Grijs** — Ongepubliceerd: de publicatie van de pagina is ongedaan gemaakt. De pagina is niet bereikbaar voor bezoekers.
- **Lichtgrijs** — Gearchiveerd: de pagina heeft alleen gearchiveerde versies.

.. image:: images/cms-pagetree-status.png
   :alt: Paginaoverzicht met de status van elke pagina
   :width: 700px

Wanneer u op een bolletje klikt verschijnt er een menu met de acties die bij de huidige status horen:

- :guilabel:`Publiceer` — publiceer de conceptversie.
- :guilabel:`Maakt een nieuw concept` — maak een nieuwe conceptversie van een gepubliceerde pagina, om deze te kunnen bewerken.
- :guilabel:`Gedepubliceerd` — maak de publicatie van de pagina ongedaan. De pagina is daarna niet meer bereikbaar voor bezoekers.
- :guilabel:`Gedepubliceerde terugdraaien` — zet een ongepubliceerde versie terug als nieuwe conceptversie.
- :guilabel:`Verwijder concept` of :guilabel:`Annuleer wijzigingen` — gooi de conceptversie weg.
- :guilabel:`Vergelijk Concept met Gepubliceerde...` — bekijk de verschillen tussen de conceptversie en de gepubliceerde versie.
- :guilabel:`Beheer versies...` — open de versiegeschiedenis van de pagina, zie :ref:`hoofdstuk 19.1.11 <hoofdstuk-19-1-11>`.

.. image:: images/cms-pagetree-status-menu.png
   :alt: Het menu achter het statusbolletje van een pagina met wijzigingen
   :width: 700px


.. _hoofdstuk-19-1-5:

19.1.5. Items toevoegen
-----------------------

Wanneer u nieuwe pagina's wilt toevoegen klikt u op de blauwe button met :guilabel:`Nieuwe pagina`. U maakt dan een nieuwe pagina op hoofdniveau aan. U komt in een nieuw scherm waarin u de gegevens van de nieuwe pagina moet invullen (Titel, Slug, Menu-titel, Pagina-titel en Meta tag omschrijving). Wanneer alle gegevens zijn ingevuld klikt u op :guilabel:`Opslaan`. U keert hierna terug naar het paginaoverzicht. Wilt u een nieuwe subpagina aanmaken? Dan klikt u op :guilabel:`+` achter de betreffende hoofdpagina. U komt vervolgens op een nieuw scherm waarin u de gegevens van de nieuwe subpagina moet invullen. Dit zijn dezelfde gegevens als bij een nieuwe hoofdpagina. Wanneer alle gegevens zijn ingevuld klikt u op :guilabel:`Opslaan`.

Let op! De zojuist aangemaakte pagina is nog niet gepubliceerd (wit bolletje met blauwe rand). U dient de pagina eerst te publiceren (zie :ref:`hoofdstuk 19.1.4 <hoofdstuk-19-1-4>`).

.. image:: images/cms-page-add.png
   :alt: Het scherm Nieuwe pagina met de gegevens van de pagina
   :width: 700px

Wanneer u na het aanmaken van de pagina de plek in de boomstructuur wilt veranderen, kunt u de pagina volgens de in :ref:`hoofdstuk 19.1.1 <hoofdstuk-19-1-1>` beschreven methode een gewenste plek geven.


.. _hoofdstuk-19-1-6:

19.1.6. Preview van een pagina bekijken
---------------------------------------

Om een voorbeeld van een pagina te bekijken en te zien hoe het er op de website uitziet, klikt u op het oogje achter de betreffende pagina. In hetzelfde venster opent de website op de aangeklikte pagina. U ziet daarbij de nieuwste versie van de pagina, ook als dat een nog niet gepubliceerde conceptversie is. Wilt u dit in een ander tabblad of ander venster, gebruik dan uw rechter muisknop en klik op :guilabel:`Open link in nieuw venster` of :guilabel:`Open link in nieuw tabblad`.

.. image:: images/cms-pagetree-preview.png
   :alt: Het oogje achter een pagina in het paginaoverzicht
   :width: 700px

In het nieuw geopende scherm ziet u tevens bovenin beeld een balk met navigatie voor het CMS (de CMS-werkbalk). Op deze manier kunt u op de website dingen aanpassen zonder dat u eerst weer terug hoeft te gaan naar de beheeromgeving. Zie meer hierover in :ref:`hoofdstuk 19.2 <hoofdstuk-19-2>`.


19.1.7. Items kopiëren en verplaatsen
-------------------------------------

Wanneer u een pagina wilt dupliceren klikt u in het actiemenu (de drie puntjes) achter de betreffende pagina op :guilabel:`Kopieer`. Met :guilabel:`Knippen` verplaatst u de pagina in plaats van deze te kopiëren. Wanneer niets gekopieerd of geknipt is, is de knop :guilabel:`Plakken` grijs. Wanneer u echter een pagina gekopieerd of geknipt heeft krijgt u wel de mogelijkheid te plakken. De pagina wordt geplakt op de geselecteerde locatie, maar kan vervolgens eenvoudig op de bij :ref:`hoofdstuk 19.1.1 <hoofdstuk-19-1-1>` beschreven methode worden versleept.

Let op! Een pagina die aan een applicatie gekoppeld is (zie :ref:`hoofdstuk 19.1.3 <hoofdstuk-19-1-3>`) kan niet worden gekopieerd. Een applicatie kan maar aan één pagina gekoppeld zijn.

.. image:: images/cms-pagetree-actions-menu.png
   :alt: Het actiemenu van een pagina met de opties Kopieer, Knippen en Plakken
   :width: 700px


.. _hoofdstuk-19-1-8:

19.1.8. Items (tijdelijk) uit het menu halen
--------------------------------------------

Wanneer u een (sub)pagina al dan niet tijdelijk uit het menu wilt halen, klikt u onder de kolom 'Menu' op het groene vinkje. Wanneer u het vinkje hier weghaalt haalt u de pagina uit het menu. Er komt dan een grijs vierkantje met een streep in de kolom te staan. Wilt u de pagina weer toevoegen aan het menu? Dan klikt u dit vierkantje weer aan en komt er weer een groen vinkje te staan.

.. image:: images/cms-pagetree-in-menu.png
   :alt: Het groene vinkje in de kolom Menu van een pagina
   :width: 700px

Dit vinkje is dezelfde instelling als **Hoofdmenu** in de pagina instellingen (zie :ref:`hoofdstuk 19.5 <hoofdstuk-19-5>`). Het hoofdmenu en het zijmenu tonen de pagina's onder de homepage waarbij het vinkje aanstaat; staat het vinkje bij de homepage zelf aan, dan staat ook de homepage in het menu.

Het vinkje hoort bij de conceptversie van de pagina. Bij een gepubliceerde pagina zonder conceptversie krijgt u de melding "Versie is niet een concept": maak dan eerst een nieuw concept aan (zie :ref:`hoofdstuk 19.1.4 <hoofdstuk-19-1-4>`). Bezoekers zien de wijziging pas nadat u het concept heeft gepubliceerd.

Let op! U verwijdert door het vinkje weg te klikken niet de volledige pagina en u maakt ook de publicatie niet ongedaan. De betreffende pagina is alleen niet meer via het menu te raadplegen. Dit betekent dat mensen door middel van een directe link nog altijd de pagina kunnen bereiken.


.. _hoofdstuk-19-1-9:

19.1.9. Pagina's wijzigen
-------------------------

U kunt de instellingen van een pagina wijzigen door in het overzicht op het potloodje te klikken achter de betreffende pagina, zoals middels het rode kader is weergegeven. Houdt u daarbij de SHIFT-toets ingedrukt, dan komt u direct bij de geavanceerde instellingen.

.. image:: images/cms-pagetree-page-settings.png
   :alt: Het potloodje achter een pagina in het paginaoverzicht
   :width: 700px


Pagina instellingen
~~~~~~~~~~~~~~~~~~~

Wanneer u op het potlood-icoontje klikt komt u op het scherm met de pagina instellingen:

| **Titel**, **Slug**, **Pagina-titel** en **Meta tag omschrijving**
| De titel van de pagina, het laatste deel van de URL, de titel in de tabbladen van de browser en de omschrijving voor zoekmachines.

| **Sjabloon**
| Het sjabloon voor de indeling en opmaak van de pagina, zie :ref:`hoofdstuk 19.2.1 <hoofdstuk-19-2-1>` (Sjablonen).

| **URL opties**
| Onder het uitklapblok 'URL opties' vindt u **Overschrijf URL** (vul hier een andere URL in als u voor de pagina een andere URL wilt gebruiken) en **Doorsturen** (vul hier een URL in waarnaar de pagina moet worden doorgestuurd, of kies een pagina).

| **Menu opties**
| Onder het uitklapblok 'Menu opties' vindt u:

- **Schijn-oorsprong**: maakt het mogelijk de navigatie-hiërarchie in te korten. Door dit vakje aan te klikken lijkt het in de navigatie alsof de pagina een hoofdpagina is in plaats van een subpagina.
- **Menu-titel**: de titel van de pagina in het menu, als deze moet afwijken van de titel van de pagina.
- **Menu zichtbaarheid**: of de pagina in het menu wordt getoond, zie ook :ref:`hoofdstuk 19.1.8 <hoofdstuk-19-1-8>`.

| **Tonen in** en **Toegang en menu**
| Onderaan de pagina instellingen staan de instellingen van Open Inwoner: in welke menu's de pagina staat, wie de pagina mag openen, en het icoon en de teller in het menu. Zie :ref:`hoofdstuk 19.5 <hoofdstuk-19-5>`.

| **Headers**
| Onder het uitklapblok 'Headers' vindt u **X Frame Opties**. Hier kunt u aangeven of de pagina kan worden ingevoegd in andere pagina's of websites:

- Van bovenliggende pagina erven: Instellingen overnemen van de bovenliggende pagina
- Ontzeggen: De pagina kan NIET worden ingevoegd in andere pagina's of websites
- Alleen deze website: De pagina kan enkel worden ingevoegd in deze website
- Toestaan: De pagina kan worden ingevoegd in andere pagina's of websites

Let op! De pagina instellingen kunt u alleen wijzigen als de pagina een conceptversie heeft. Bij een gepubliceerde pagina zonder concept worden alle instellingen alleen ter informatie getoond, ook die onder 'Tonen in' en 'Toegang en menu'. Maak dan eerst een nieuw concept aan (zie :ref:`hoofdstuk 19.1.4 <hoofdstuk-19-1-4>`), bijvoorbeeld met :guilabel:`Bewerken` in de CMS-werkbalk.

Let op! Zodra een pagina gepubliceerd is, kunnen de slug en Overschrijf URL niet meer worden gewijzigd. Deze velden worden dan alleen ter informatie getoond. Wilt u de URL van een gepubliceerde pagina toch wijzigen, maak dan eerst de publicatie ongedaan (zie :ref:`hoofdstuk 19.1.4 <hoofdstuk-19-1-4>`).


Geavanceerde instellingen
~~~~~~~~~~~~~~~~~~~~~~~~~
U komt bij de geavanceerde instellingen door in het actiemenu (de drie puntjes) achter de betreffende pagina op :guilabel:`Geavanceerde instellingen` te klikken, of door het potloodje met SHIFT ingedrukt aan te klikken. Na het wijzigen klikt u op :guilabel:`Opslaan`.

.. image:: images/cms-advanced-settings.png
   :alt: Het scherm Geavanceerde instellingen van een pagina
   :width: 700px

| **Inloggen vereist**
| Standaardinstelling van Django CMS om een pagina alleen voor ingelogde gebruikers toegankelijk te maken. Gebruik in Open Inwoner in plaats daarvan de instelling **Toegang** in de pagina instellingen (zie :ref:`hoofdstuk 19.5 <hoofdstuk-19-5>`).

| **Id**
| Vul hier de pagina-ID in. Dit is een unieke identificatie die gebruikt wordt door de page_url templatetag voor koppelingen naar deze pagina.

| **Gekoppeld menu**
| Hier kiest u aan welk menu de pagina moet worden gekoppeld.

| **Applicatie**
| Hiermee kunt u een applicatie aan de betreffende pagina koppelen, zie :ref:`hoofdstuk 19.4 <hoofdstuk-19-4>`. Afhankelijk van de applicatie verschijnen daaronder ook de velden **Applicatie instance naam** en **Applicatieconfiguraties**.


.. _hoofdstuk-19-1-10:

19.1.10. Pagina's verwijderen
-----------------------------
Om een pagina helemaal te verwijderen klikt u op het actiemenu (de drie puntjes) achter de betreffende pagina. Er verschijnt nu een pop-up met diverse opties, waaronder :guilabel:`Verwijderen...`.

.. image:: images/cms-pagetree-delete.png
   :alt: Het actiemenu van een pagina met de optie Verwijderen...
   :width: 700px

U komt dan op een scherm met een overzicht van wat er verwijderd wordt. Wanneer u hier op :guilabel:`Ja, ik weet het zeker` klikt verwijdert u de gehele pagina, inclusief alle versies en subpagina's. U haalt hiermee dus alles weg en verwijdert niet enkel de pagina uit het menu. Met :guilabel:`Nee, teruggaan` annuleert u het verwijderen.

.. image:: images/cms-page-delete-confirmation.png
   :alt: De bevestiging voor het verwijderen van een pagina
   :width: 700px


.. _hoofdstuk-19-1-11:

19.1.11. Versiebeheer
---------------------

Django CMS heeft een volledig versiebeheer voor pagina-inhoud (*versioning*): elke pagina heeft één of meer expliciet beheerde versies.

**Versiestatussen**

Elke versie van een pagina bevindt zich altijd in één van de volgende statussen:

- **Concept** — De versie is aangemaakt maar nog niet gepubliceerd. Alleen ingelogde redacteuren en beheerders kunnen deze versie bekijken via de preview. Er kan per pagina maar één conceptversie tegelijk zijn.
- **Gepubliceerd** — De versie is zichtbaar voor alle bezoekers van de website. Er kan op elk moment slechts één versie tegelijk gepubliceerd zijn.
- **Ongepubliceerd** — De versie was eerder gepubliceerd. Dit gebeurt automatisch wanneer een nieuwe versie wordt gepubliceerd: de vorige gepubliceerde versie wordt dan ongepubliceerd. Ook wanneer u de publicatie van een pagina ongedaan maakt, krijgt de gepubliceerde versie deze status; de pagina is dan niet meer zichtbaar voor bezoekers.
- **Gearchiveerd** — Een conceptversie die u in de versiegeschiedenis heeft gearchiveerd (:guilabel:`Archiveer`), zonder deze te publiceren.

**Werkwijze: bewerken en publiceren**

1. Ga naar de website terwijl u bent ingelogd als redacteur of beheerder.
2. Navigeer naar de pagina die u wilt bewerken.
3. Klik op :guilabel:`Bewerken` in de CMS-werkbalk bovenaan. Bestaat er nog geen conceptversie, dan heet deze knop :guilabel:`Nieuw concept` en wordt er een nieuwe conceptversie aangemaakt op basis van de huidige gepubliceerde versie.
4. Breng de gewenste wijzigingen aan.
5. Klik op :guilabel:`Publiceer` om de conceptversie te publiceren. De vorige gepubliceerde versie krijgt automatisch de status Ongepubliceerd.

.. note::

   Wijzigingen worden **niet** automatisch zichtbaar voor bezoekers zodra u ze opslaat. U dient altijd expliciet op :guilabel:`Publiceer` te klikken om een versie live te zetten.

**Versiegeschiedenis bekijken**

U opent de versiegeschiedenis van een pagina op twee manieren:

- In de beheeromgeving (Beheer > CMS > Pagina inhoudelijk): klik op het gekleurde bolletje van de pagina en kies :guilabel:`Beheer versies...`.
- Op de website: klik in de CMS-werkbalk op het versiemenu (bijvoorbeeld "Versie #3 (Concept)") en kies :guilabel:`Beheer versies`.

In de versiegeschiedenis ziet u alle versies van de pagina met hun status. Per versie kunt u, afhankelijk van de status, onder andere een voorbeeld bekijken (:guilabel:`Voorbeeld`), de versie publiceren (:guilabel:`Publiceer`) of archiveren (:guilabel:`Archiveer`), de publicatie ongedaan maken (:guilabel:`Gedepubliceerd`) of een oudere versie terugzetten als nieuwe conceptversie (:guilabel:`Terugdraaien`). Selecteer twee versies en kies de actie "Vergelijk versies" om de verschillen te bekijken.

.. image:: images/cms-version-history.png
   :alt: De versiegeschiedenis van een pagina
   :width: 700px

**Versies verwijderen**

Gearchiveerde en ongepubliceerde versies kunt u verwijderen. Selecteer in de versiegeschiedenis de betreffende versies en kies de actie "Geselecteerde ... verwijderen". Concept- en gepubliceerde versies kunnen niet worden verwijderd: maak de publicatie eerst ongedaan, of gooi een conceptversie weg met :guilabel:`Annuleer wijzigingen`.

Let op! Verwijdert u de laatste versie van een pagina, dan wordt de pagina zelf ook verwijderd.

Een gebruiker die versies van pagina's heeft aangemaakt kan niet worden verwijderd zolang die versies bestaan. Bij het verwijderen van zo'n gebruiker krijgt u een overzicht van de versies die dit tegenhouden.


.. _hoofdstuk-19-2:

19.2. Wijzigingen op de website doorvoeren
==========================================

Het CMS maakt het mogelijk direct op de website bepaalde wijzigingen door te voeren. Op deze manier hoeft u voor sommige wijzigingen niet meer eerst naar de configuratie in de beheeromgeving te gaan. Om wijzigingen op de website te maken gaat u eerst in de beheeromgeving naar Beheer > CMS > Pagina inhoudelijk en klikt u op het oogje achter de pagina die u wilt wijzigen, zie :ref:`hoofdstuk 19.1.6 <hoofdstuk-19-1-6>`.

.. image:: images/cms-frontend-pagetree-view.png
   :alt: Het oogje achter een pagina in de paginaboom
   :width: 700px

In het nieuw geopende scherm ziet u nu bovenin beeld een balk met navigatie voor het CMS (de CMS-werkbalk). Op deze manier kunt u op de website dingen aanpassen zonder dat u eerst weer terug hoeft te gaan naar de beheeromgeving.

.. image:: images/cms-frontend-toolbar.png
   :alt: Een pagina op de website met bovenin de CMS-werkbalk
   :width: 700px


.. _hoofdstuk-19-2-1:

19.2.1. Sitebrede mogelijkheden via CMS menu
--------------------------------------------

U kunt op de website diverse sitebrede dingen (geldend voor de gehele website) aanpassen. Dit doet u door in de CMS-werkbalk op de knop met de naam van de website (bijvoorbeeld :guilabel:`OpenInwoner`) te klikken. Er verschijnt een uitvouwmenu met verschillende opties die u kunt uitvoeren.

.. image:: images/cms-toolbar-site-menu.png
   :alt: Het sitemenu in de CMS-werkbalk
   :width: 700px

Wanneer u op een van de menu-items klikt, verschijnt er een pop-up pagina met het betreffende scherm uit de beheeromgeving. Als u klaar bent met de wijzigingen kunt u dit scherm weer wegklikken en bent u weer volledig op de website. In het screenshot kunt u zien dat het venster van de betreffende pagina in de beheeromgeving (hier :guilabel:`Pagina's...`) óver de pagina op de website wordt weergegeven. Wanneer u uw gewenste wijzigingen heeft opgeslagen klikt u op het kruisje dat in het screenshot rood omkaderd is.

.. image:: images/cms-frontend-sideframe.png
   :alt: De paginaboom geopend over de pagina, met het kruisje om deze te sluiten
   :width: 700px

| **Pagina's...**
| U komt terecht op Beheer > CMS > Pagina inhoudelijk. Hier heeft u alle mogelijkheden die in :ref:`hoofdstuk 19.1 <hoofdstuk-19-1>` beschreven staan.

| **Gebruikers...**
| U komt terecht op Gebruikers & Authenticatie > Gebruikers. Hier heeft u alle mogelijkheden die in :ref:`hoofdstuk 4.2 <hoofdstuk-4-2>` beschreven staan.

| **Beheer...**
| U komt terecht op het dashboard van de beheeromgeving. Hier heeft u alle mogelijkheden die in :ref:`hoofdstuk 3 <hoofdstuk-3>` beschreven staan.

| **Aliases...**
| Het overzicht van alle aliassen, waaronder de statische aliassen van de footer. Zie :ref:`hoofdstuk 19.2.11 <hoofdstuk-19-2-11>`.

| **Gebruikersinstellingen...**
| Hier kunt u de instellingen van de ingelogde gebruiker wijzigen.

| **Klembord...** en **Klembord leeg maken**
| Wanneer u plugins gekopieerd heeft komen deze op het klembord te staan. Zo kunt u deze eenvoudig op een andere pagina plakken. Met :guilabel:`Klembord leeg maken` verwijdert u alle gekopieerde items. Deze opties zijn alleen zichtbaar wanneer u een pagina aan het bewerken bent.

| **De werkbalk uitzetten**
| Verbergt de CMS-werkbalk, zodat u de pagina ziet zoals een bezoeker deze ziet. U kunt de werkbalk weer tonen door ``?toolbar_on`` achter het adres van de pagina te zetten.

| **Sneltoetsen**
| Een overzicht van de sneltoetsen van de CMS-werkbalk.

| **Afmelden**
| Hiermee logt u uit.


.. _hoofdstuk-19-2-2:

19.2.2. Paginamogelijkheden via CMS menu
----------------------------------------

U heeft op de website diverse mogelijkheden om pagina's te bewerken, aan te maken, verwijderen en instellingen van pagina's te wijzigen. Deze mogelijkheden ziet u in het submenu onder :guilabel:`Pagina`. Sommige opties zijn alleen zichtbaar wanneer u de pagina aan het bewerken bent.

.. image:: images/cms-toolbar-page-menu.png
   :alt: Het Pagina-menu in de CMS-werkbalk
   :width: 700px

| **Maak pagina**
| Via dit menu-item maakt u een nieuwe pagina of subpagina. Selecteer de juiste optie in het menu. U kunt hier tevens de huidige pagina dupliceren.

| **Pagina instellingen...**
| U gaat direct naar de pagina instellingen van de betreffende pagina, met ook de instellingen van Open Inwoner: in welke menu's de pagina staat, wie de pagina mag openen, en het icoon en de teller in het menu. Zie :ref:`hoofdstuk 19.1.9 <hoofdstuk-19-1-9>` en :ref:`hoofdstuk 19.5 <hoofdstuk-19-5>`.

| **Geavanceerde instellingen...**
| U gaat direct naar de geavanceerde instellingen van de betreffende pagina. Zie :ref:`hoofdstuk 19.1.9 <hoofdstuk-19-1-9>`.

| **Sjablonen**
| Hier kiest u het sjabloon voor de pagina, of u laat de pagina het sjabloon van de bovenliggende pagina overnemen. De beschikbare sjablonen zijn:

- **Home page template**: het standaard sjabloon, met plaats voor een bannerafbeelding, een bannertekst en de inhoud van de pagina.
- **CMS Flatpage Template**: een eenvoudige pagina met alleen inhoud, bijvoorbeeld voor de pagina's in de footer.
- **CMS Contactformulier Template**: de pagina met het contactformulier, zie :ref:`hoofdstuk 19.2.10 <hoofdstuk-19-2-10>`.

| **Verberg in navigatie / Laat zien in navigatie**
| Selecteer :guilabel:`Verberg in navigatie` om de pagina uit de navigatiebalk te verwijderen. Wanneer de pagina al is verborgen staat hier de knop :guilabel:`Laat zien in navigatie` om de pagina juist weer in de navigatiebalk weer te geven. Zie :ref:`hoofdstuk 19.1.8 <hoofdstuk-19-1-8>`.

| **Pagina verwijderen...**
| Selecteer dit om de huidige pagina te verwijderen. Zie :ref:`hoofdstuk 19.1.10 <hoofdstuk-19-1-10>`.

| **Configuratie Mijn Profiel...**
| Alleen beschikbaar op de pagina die aan de applicatie Profiel gekoppeld is. U kunt hier de onderdelen van Mijn Profiel in- of uitschakelen: Mijn gegevens, Gekozen onderwerpen, Begeleiders, Mijn netwerkcontacten, Zelfdiagnose, Acties, Mijn meldingen, Mijn vragen, Mijn uitkeringen, Nieuwsbrieven en Mijn afspraken.

| **Configuratie Mijn Afval...**
| Alleen beschikbaar op de pagina die aan de applicatie Mijn Afval gekoppeld is. U kunt hier de paginatitel en paginabeschrijving van Mijn Afval instellen.

De opties om de publicatie van een pagina ongedaan te maken of een conceptversie weg te gooien vindt u niet meer in dit menu, maar in het versiemenu (zie :ref:`hoofdstuk 19.2.3 <hoofdstuk-19-2-3>`) en in de versiegeschiedenis (zie :ref:`hoofdstuk 19.1.11 <hoofdstuk-19-1-11>`).


.. _hoofdstuk-19-2-3:

19.2.3. Knoppen en versiemenu in de CMS-werkbalk
------------------------------------------------

Rechts in de CMS-werkbalk staan de knoppen voor het bewerken en publiceren van de pagina. Welke knoppen u ziet hangt af van de status van de pagina en of u de pagina aan het bewerken bent:

| **Maken**
| Maak een nieuwe pagina of subpagina, zie :ref:`hoofdstuk 19.2.4 <hoofdstuk-19-2-4>`.

| **Bewerken** / **Nieuw concept**
| Open de pagina om te bewerken. Bestaat er nog geen conceptversie, dan heet deze knop :guilabel:`Nieuw concept` en wordt er eerst een conceptversie aangemaakt.

| **Voorbeeld**
| Bekijk de conceptversie zoals bezoekers deze na publicatie zien. Het voorbeeld is alleen zichtbaar voor ingelogde redacteuren en beheerders.

| **Structuur** / **Content**
| Wissel tijdens het bewerken tussen de structuurweergave met alle plugins (zie :ref:`hoofdstuk 19.2.7 <hoofdstuk-19-2-7>`) en de weergave van de pagina zelf.

| **Publiceer**
| Publiceer de conceptversie, zie :ref:`hoofdstuk 19.1.11 <hoofdstuk-19-1-11>`.

| **Bekijk live versie**
| Ga naar de gepubliceerde versie van de pagina.

| **Terugdraaien**
| Alleen zichtbaar wanneer u een gearchiveerde of ongepubliceerde versie bekijkt: maak van deze versie een nieuwe conceptversie.

Links van deze knoppen staat het versiemenu, met als titel de huidige versie, bijvoorbeeld "Versie #3 (Concept)". Hierin vindt u:

- :guilabel:`Beheer versies` — de versiegeschiedenis van de pagina, zie :ref:`hoofdstuk 19.1.11 <hoofdstuk-19-1-11>`.
- :guilabel:`Vergelijk met ...` — bekijk de verschillen met de versie waarop deze versie gebaseerd is.
- :guilabel:`Annuleer wijzigingen` — gooi de conceptversie weg.

.. image:: images/cms-toolbar-version-menu.png
   :alt: Het versiemenu in de CMS-werkbalk
   :width: 700px

Het CMS kent geen apart Help- of Taalmenu meer. Open Inwoner is alleen in het Nederlands beschikbaar.


.. _hoofdstuk-19-2-4:

19.2.4. Een nieuwe pagina maken op de website
---------------------------------------------

U kunt eenvoudig en snel een nieuwe pagina aanmaken wanneer u op de knop :guilabel:`Maken` klikt. U kiest dan uit :guilabel:`Nieuwe pagina` (een pagina naast de huidige pagina) of :guilabel:`Nieuwe subpagina` (een pagina onder de huidige pagina). Op een pagina die aan een applicatie gekoppeld is kunt u geen subpagina maken. De opties :guilabel:`Nieuwe alias` en :guilabel:`Nieuwe alias categorie` zijn voor aliassen, zie :ref:`hoofdstuk 19.2.11 <hoofdstuk-19-2-11>`. Maak een keuze en klik op :guilabel:`Volgende`.

.. image:: images/cms-frontend-wizard-choice.png
   :alt: De eerste stap van Maken, met de keuze Nieuwe subpagina geselecteerd
   :width: 700px

Er opent nu een nieuw scherm waarin u de titel en eventueel de slug van de pagina kunt invoeren. Laat u de slug leeg, dan wordt deze automatisch uit de titel gemaakt. Klik wanneer u klaar bent op :guilabel:`Maken`. De nieuwe pagina is een conceptversie: voeg daarna de inhoud toe en publiceer de pagina.

Let op! Tekst die u in dit scherm in het veld "Content" invult, wordt niet op de pagina geplaatst. Laat dit veld leeg en voeg de inhoud toe nadat de pagina is aangemaakt.

.. image:: images/cms-frontend-wizard-form.png
   :alt: De tweede stap van Maken, met de titel van de nieuwe subpagina
   :width: 700px


19.2.5. Een pagina wijzigen op de website
-----------------------------------------

U kunt eenvoudig een pagina bewerken wanneer u op de knop :guilabel:`Bewerken` (of :guilabel:`Nieuw concept`) klikt. Zie voor de werking van de knoppen :ref:`hoofdstuk 19.2.3 <hoofdstuk-19-2-3>`.

**Conceptversie bekijken (preview)**

Voordat u een conceptversie publiceert kunt u een voorbeeld bekijken zoals de pagina er voor bezoekers uit zal zien. Klik hiervoor in de CMS-werkbalk op :guilabel:`Voorbeeld`. De preview is alleen zichtbaar voor ingelogde redacteuren en beheerders; bezoekers zien de pagina pas nadat u deze heeft gepubliceerd (zie :ref:`hoofdstuk 19.1.11 <hoofdstuk-19-1-11>`).

.. image:: images/cms-toolbar-published.png
   :alt: De CMS-werkbalk op een gepubliceerde pagina, met de knop Nieuw concept
   :width: 700px

Wanneer u op de knop :guilabel:`Bewerken` heeft geklikt krijgt u de mogelijkheid dingen aan te passen. Wanneer u met de muis over de elementen op de pagina hovert kunt u zien wat u kunt aanpassen. Er verschijnt een pop-up met de tekst "Dubbelklik om te bewerken". Daarachter staat wát u kunt aanpassen: de naam van de plugin, bijvoorbeeld "Tekst".

.. image:: images/cms-frontend-plugin-tooltip.png
   :alt: De pop-up Dubbelklik om te bewerken boven een tekst op de pagina
   :width: 700px

Als u dubbelklikt krijgt u een nieuw venster met de aan te passen dingen. Indien er geen te bewerken plugin is krijgt u hier een melding van in het nieuwe venster.

.. image:: images/cms-frontend-plugin-form.png
   :alt: Het venster om de tekst van de plugin te bewerken
   :width: 700px

Nadat u de gewenste aanpassingen heeft gedaan publiceert u deze door op de knop :guilabel:`Publiceer` te klikken.

.. image:: images/cms-toolbar-draft.png
   :alt: De CMS-werkbalk tijdens het bewerken, met de knop Publiceer
   :width: 700px


19.2.6. Een onderwerp wijzigen op de website
--------------------------------------------
U kunt eenvoudig een onderwerp wijzigen door op de onderwerp-pagina op het potloodicoontje naast de titel te klikken. Dit icoontje ziet u alleen wanneer u bent ingelogd als beheerder. Als u hierover hovert ziet u staan 'Bekijk in beheeromgeving'. Wanneer u op het potloodicoontje klikt, opent in hetzelfde venster het betreffende onderwerp in de beheeromgeving. Hier kunt u alles wijzigen rond dit onderwerp. Zie meer hierover in :ref:`hoofdstuk 11.2 <hoofdstuk-11-2>`.

.. image:: images/cms-frontend-category.png
   :alt: Een onderwerp-pagina met het potloodicoontje Bekijk in beheeromgeving
   :width: 700px


.. _hoofdstuk-19-2-7:

19.2.7. Plugin menu
-------------------
Wanneer u een pagina bewerkt krijgt u de mogelijkheid het plugin menu (de structuurweergave) te openen. Dit is de knop met het plugin-icoon rechts in de CMS-werkbalk ("Wissel structuur"). Zie het rode kader in het screenshot. Met dezelfde knop gaat u terug naar de pagina zelf.

.. image:: images/cms-frontend-structure-button.png
   :alt: De CMS-werkbalk met de knop Wissel structuur
   :width: 700px

Wanneer dit wordt uitgevouwen ziet u per plek op de pagina (bijvoorbeeld "Content") alle actieve plugins. Deze plugins kunt u bewerken door op het potloodicoontje van de betreffende plugin te klikken. U kunt nieuwe plugins toevoegen door op :guilabel:`+` te klikken en u kunt de plugins eenvoudig een andere plek op de pagina geven door ze te verslepen naar de gewenste plek. Welke plugins beschikbaar zijn leest u in :ref:`hoofdstuk 19.3 <hoofdstuk-19-3>`.

.. image:: images/cms-frontend-structure.png
   :alt: De structuurweergave met de plugins van de pagina
   :width: 700px

Wanneer u op het hamburgermenu van een plugin klikt krijgt u de mogelijkheid de plugin te knippen (:guilabel:`Knippen`), te kopiëren (:guilabel:`Kopieer`), te plakken (:guilabel:`Plakken`), te verwijderen (:guilabel:`Verwijderen`), te markeren (:guilabel:`Markeer`) en er een alias van te maken (:guilabel:`Alias maken`). Knippen, kopiëren, plakken en verwijderen spreken voor zich.

.. image:: images/cms-frontend-plugin-menu.png
   :alt: Het menu van een plugin met Knippen, Kopieer, Plakken, Verwijderen, Markeer en Alias maken
   :width: 700px

**Markeer**
Wanneer u op :guilabel:`Markeer` klikt wordt de betreffende plugin op de pagina weergegeven met een blauw kader. Zo weet u precies welk element op de pagina met de betreffende plugin wordt bedoeld.


**Alias maken**
Door een alias te maken kunt u content hergebruiken op verschillende pagina's en deze op één plek beheren. Wanneer hergebruikte content op één plek wordt gewijzigd, wordt dit door de alias ook op de andere plekken gewijzigd.

.. note::

   Een eenmaal aangemaakte alias kunt u **niet** bewerken via het plugin menu van de pagina waarop hij is geplaatst. Gebruik hiervoor de optie :guilabel:`Aliases...` in het sitemenu van de CMS-werkbalk. Zie :ref:`hoofdstuk 19.2.11 <hoofdstuk-19-2-11>`.


.. _hoofdstuk-19-2-8:

19.2.8. 'Ga Naar' links op homepagina via CMS
---------------------------------------------
Wanneer u de homepagina bewerkt, kunt u via het plugin menu een nieuw blok toevoegen met 1 of meerdere externe links (de plugin "Externe Link plugin"). Dit blok wordt alleen getoond aan ingelogde gebruikers. Elke 'Ga naar' link dient een eigen icoontje te krijgen. De iconenset die in Open Inwoner wordt gebruikt is Material Icons. Deze bevat meer dan 2000 iconen waaruit u kunt kiezen.

1. Voeg eerst de plugin toe aan de pagina door middel van het plus symbool. Sleep deze plugin naar de gewenste volgorde binnen de plugin hiërarchie.

2. Voeg daarna één of meerdere links toe via het plus-symbool :guilabel:`+` van de Externe Link plugin in de structuurweergave. Kies in de keuzelijst onder 'Generiek' de plugin 'Link'. Herhaal dit voor elke link. Let op: de keuzelijst toont ook andere plugins, maar in dit blok horen alleen links.

3. Selecteer voor elke link een passend icoon. De linktekst kan worden ingevoerd via de rich text editor. De gehele tekst en het icoon worden onderdeel van de link en zijn aanklikbaar.

Een icoon kan worden ingesteld door de juiste icoonnaam in te vullen in het veld ‘Icoon’. De exacte namen van alle beschikbare iconen vindt u op: https://fonts.google.com/icons

Kies in de linkerbalk de subset 'Material Icons' (niet 'Material Symbols') en selecteer vervolgens de variant 'Outlined'. In het middendeel kunt u gericht zoeken op soorten iconen, bijvoorbeeld 'park' of 'help'.

De exacte code-naam van het icoon verschijnt in de rechter pop-up. Vul deze naam in het veld ‘Icoon’ in, inclusief eventuele underscores (bijvoorbeeld *help_outline* of *account_balance*).

Plugin toevoegen:

.. image:: images/cms-external-links-plugin-picker.png
   :alt: De Externe Link plugin in de lijst met plugins van de placeholder Content

De titel van het blok is standaard ingesteld als 'Ga naar', maar hier kan uiteraard ook een andere tekst worden ingevoerd. Deze titel wordt zichtbaar als H2-kopje boven de links.

.. image:: images/cms-external-links-title.png
   :alt: Het formulier van de Externe Link plugin met de titel 'Ga naar'
   :width: 700px

Link toevoegen:

.. image:: images/cms-external-links-add-link.png
   :alt: De keuzelijst van de Externe Link plugin, met de plugin Link
   :width: 700px

'Material Icons' set selecteren, tevens 'Outlined' set kiezen en icoon zoeken:

.. image:: images/externe-link-material-con-zoeken.png
   :alt: Material Icons zoeken op fonts.google.com, met de set Outlined
   :width: 700px

Icoon kiezen en exacte naam zoeken bij 'Web' >> 'Icon Font':

.. image:: images/external-link-kies-icoon.png
   :alt: Een icoon op fonts.google.com, met de exacte naam onder Icon Font
   :width: 700px

Icoonveld correct invullen en eventueel link laten openen in nieuw venster via geavanceerde instellingen:

.. image:: images/cms-external-links-link-form.png
   :alt: Het formulier van een link met de velden Naam, Link en Icoon, en onder Geavanceerde instellingen het veld Doel
   :width: 700px

Klik op :guilabel:`Publiceer` om de wijzigingen definitief te maken.

Hieronder een voorbeeld van hoe het blok er op de website uit kan zien met 4 toegevoegde links. De iconen die hier zijn gebruikt, zijn achtereenvolgens: 'people', 'message', 'list_alt' en 'insert_drive_file'.

.. image:: images/cms-external-links-homepage.png
   :alt: Het blok 'Ga naar' met vier links op de homepagina van een ingelogde inwoner
   :width: 700px


.. _hoofdstuk-19-2-9:

19.2.9. Footer aanpassen via CMS
--------------------------------

De footer van Open Inwoner bestaat uit 3 kolommen: Footer linkerzijde, Footer midden en Footer rechterzijde. Elke kolom is een statische alias (``footer_left``, ``footer_center`` en ``footer_right``, zie :ref:`hoofdstuk 19.2.11 <hoofdstuk-19-2-11>`): de inhoud is op alle pagina's hetzelfde. Een nieuwe installatie begint met lege kolommen. Rondom de kolommen toont de footer daarnaast het logo uit de siteconfiguratie (zie :ref:`hoofdstuk 20.1.3 <hoofdstuk-20-1-3>`).

U past de footer als volgt aan:

1. Klik in de CMS-werkbalk op het sitemenu (zie :ref:`hoofdstuk 19.2.1 <hoofdstuk-19-2-1>`) en kies :guilabel:`Aliases...`.
2. Zoek de alias van de kolom die u wilt wijzigen (``footer_left``, ``footer_center`` of ``footer_right``) en klik op het oogje (:guilabel:`Voorbeeld`). Klik daarna in de CMS-werkbalk op :guilabel:`Bewerken` (of :guilabel:`Nieuw concept`).
3. Klik op :guilabel:`+` om een plugin toe te voegen, of klik op het potloodicoontje van een bestaande plugin om deze te wijzigen.
4. Klik op :guilabel:`Publiceer` om de gewijzigde kolom te publiceren. Zie ook :ref:`hoofdstuk 19.2.11 <hoofdstuk-19-2-11>`.

.. image:: images/cms-footer-add-plugin.png
   :alt: De plugins die u in een footerkolom kunt plaatsen
   :width: 700px

**Footer plugins**
In de footer kunt u drie soorten plugins plaatsen: Tekst, Link en Pagina lijst. Wanneer u meerdere plugins in een kolom heeft, kunt u deze slepen en schikken in de gewenste volgorde.


**Footertekst wijzigen**
Met de plugin Tekst kunt u de tekst van een kolom aanpassen. U krijgt dan een pop-up editor in beeld waar u de tekst kunt opmaken en aanpassen, zoals in het volgende screenshot is weergegeven. Scheid de diverse onderdelen met een enter. Zo maakt u nieuwe 'blokken' in de footer. Er kunnen ook links worden ingevoegd. Klik op :guilabel:`Opslaan` wanneer u klaar bent met wijzigen.


.. image:: images/cms-footer-text-plugin.png
   :alt: De teksteditor van de plugin Tekst in een footerkolom
   :width: 700px


**Footer link invoegen**
Met de plugin Link voegt u een losse link toe. U kunt kiezen voor een interne link, een externe link of een bestand. Voer bij een externe link de URL in, of kies bij een interne link een van de pagina's van Open Inwoner. Vul bij "Naam" de tekst in die u voor deze link wilt gebruiken. Onder "Geavanceerde instellingen" kunt u bij "Doel" instellen dat de link in een nieuw venster opent. Het veld "Icoon" wordt in de footer niet gebruikt: dit is alleen voor de 'Ga naar' links (zie :ref:`hoofdstuk 19.2.8 <hoofdstuk-19-2-8>`).


.. image:: images/cms-footer-link-plugin.png
   :alt: Het formulier van de plugin Link in een footerkolom, met een naam en een externe link
   :width: 700px

**Paginalijst invoegen**
De plugin Pagina lijst toont de pagina's die bij **Footer** in hun pagina instellingen deze kolom hebben (zie :ref:`hoofdstuk 19.5 <hoofdstuk-19-5>`), in de volgorde van de paginaboom. Dat kunnen gewone pagina's zijn, maar ook bijvoorbeeld het contactformulier (zie :ref:`hoofdstuk 19.2.10 <hoofdstuk-19-2-10>`) en de sitemap. Zonder deze plugin in een kolom staan de pagina's van die kolom niet in de footer. Footerpagina's die niet in het hoofdmenu of het accountmenu staan, zoals de privacyverklaring, staan in de sitemap apart onderaan (zie **Sitemap** in :ref:`hoofdstuk 19.5 <hoofdstuk-19-5>`).

Een pagina wordt alleen getoond aan wie de pagina mag openen (zie **Toegang** in :ref:`hoofdstuk 19.5 <hoofdstuk-19-5>`). Het contactformulier wordt alleen getoond als het is ingeschakeld.


.. _hoofdstuk-19-2-10:

19.2.10. Contactformulier aanpassen via CMS
-------------------------------------------

Het contactformulier van Open Inwoner kan worden aangepast via het Django CMS. Hiervoor dient u eerst de configuratie voor het klantensysteem te voltooien. Zie :ref:`hoofdstuk 9.1 <configuratie-klanten-systeem>`. Daar kunt u kiezen voor een API of e-mail of beiden. Wanneer aan het Klanten Systeem een "contact formulier onderwerp" wordt toegevoegd, wordt deze zichtbaar in de keuzelijst van het gepubliceerde contactformulier.

Indien u dit nog niet gedaan heeft, maak dan eerst een pagina aan voor het contactformulier, via :guilabel:`Nieuwe pagina` in de paginalijst (zie :ref:`hoofdstuk 19.1.5 <hoofdstuk-19-1-5>`) of via :guilabel:`Maken` in de CMS-werkbalk (zie :ref:`hoofdstuk 19.2.4 <hoofdstuk-19-2-4>`). De slug bepaalt het webadres van het contactformulier.

.. image:: images/cms-contactform-add-page.png
   :alt: Een nieuwe pagina 'Contact' aanmaken voor het contactformulier
   :width: 700px

Kies daarna voor deze contactpagina onder :guilabel:`Pagina` > :guilabel:`Sjablonen` het sjabloon "CMS Contactformulier Template", en koppel onder "Geavanceerde instellingen" de Applicatie "OpenKlant applicatie". Is het klantensysteem nog niet geconfigureerd, dan toont deze pagina de melding dat de pagina niet gevonden is. Publiceer de pagina. Deze wordt direct zichtbaar als link in de sitemap. Wilt u de pagina ook in de footer, kies dan bij **Footer** in de pagina instellingen een kolom waarin de plugin Pagina lijst staat (zie :ref:`hoofdstuk 19.2.9 <hoofdstuk-19-2-9>`).

.. image:: images/cms-contactform-advanced-settings.png
   :alt: De applicatie 'OpenKlant applicatie' gekozen in de geavanceerde instellingen van de contactpagina
   :width: 700px

Met het sjabloon "CMS Contactformulier Template" heeft de pagina in de structuurweergave (zie :ref:`hoofdstuk 19.2.7 <hoofdstuk-19-2-7>`) de placeholder "Contactformulier plugin". Hierin past alleen de plugin "Contactformulier plugin": wanneer u op :guilabel:`+` klikt, opent dus direct het formulier van deze plugin. Heeft u de plugin al toegevoegd, dan klikt u op het potloodicoontje van de plugin om deze te wijzigen.

.. image:: images/cms-contactform-structure.png
   :alt: De Contactformulier plugin in de structuurweergave van de contactpagina
   :width: 700px

In het formulier van de plugin kunt u de begeleidende teksten van het contactformulier aanpassen middels een rich text editor. Zodra u uw gewenste teksten heeft opgesteld klikt u op :guilabel:`Opslaan` en daarna op :guilabel:`Publiceer`. De tekst wordt direct boven het contactformulier weergegeven.

.. image:: images/cms-contactform-plugin-texts.png
   :alt: Het formulier van de Contactformulier plugin met de beschrijvingen voor ingelogde en anonieme gebruikers
   :width: 700px

Met de velden "Beschrijving geauthenticeerde gebruikers" en "Beschrijving anonieme gebruikers" kunt u het contactformulier voor ingelogde gebruikers een andere beschrijvende tekst meegeven dan voor bezoekers die niet zijn ingelogd.

.. image:: images/cms-contactform-anonymous.png
   :alt: Het contactformulier met de beschrijving voor bezoekers die niet zijn ingelogd
   :width: 700px


.. _hoofdstuk-19-2-11:

19.2.11. Aliassen bewerken
--------------------------

Een alias is een inhoudsblok dat op meerdere pagina's tegelijk wordt hergebruikt. Wanneer u de inhoud van een alias aanpast, is die wijziging zichtbaar op alle pagina's waar de alias is geplaatst. U maakt zelf een alias aan via het plugin menu (zie :ref:`hoofdstuk 19.2.7 <hoofdstuk-19-2-7>`).

Daarnaast zijn er **statische aliassen**: aliassen die vast in de opmaak van de website zijn opgenomen. Open Inwoner gebruikt deze voor de drie kolommen van de footer (``footer_left``, ``footer_center`` en ``footer_right``, zie :ref:`hoofdstuk 19.2.9 <hoofdstuk-19-2-9>`) en voor de banner op de inlogpagina (``login_banner``). Een statische alias wordt automatisch aangemaakt zodra de betreffende pagina voor het eerst wordt getoond.

.. note::

   In oudere versies van Django CMS heetten deze blokken **statische placeholders** (*static placeholders*). Aliassen hebben, net als pagina's, een eigen versiebeheer en worden apart van de pagina's gepubliceerd.

**Werkwijze: een alias bewerken**

1. Ga naar de website terwijl u bent ingelogd als redacteur of beheerder.
2. Klik in de CMS-werkbalk op het sitemenu (zie :ref:`hoofdstuk 19.2.1 <hoofdstuk-19-2-1>`) en kies :guilabel:`Aliases...`.

.. image:: images/cms-aliases-list.png
   :alt: Het overzicht van de aliassen
   :width: 700px

3. Er verschijnt een overzicht van alle aliassen, met hun naam, onderwerp, auteur, datum van wijziging en status. U kunt zoeken op naam en filteren op site en onderwerp.
4. Zoek de alias die u wilt bewerken en klik op het oogje (:guilabel:`Voorbeeld`). De alias opent op de website. Klik in de CMS-werkbalk op :guilabel:`Bewerken` (of :guilabel:`Nieuw concept`).
5. Breng de gewenste wijzigingen aan aan de plugins binnen de alias.
6. Klik op :guilabel:`Publiceer` om de gewijzigde versie van de alias te publiceren.

Via het menu "Alias" in de CMS-werkbalk kunt u tijdens het bewerken ook de instellingen van de alias wijzigen (:guilabel:`Wijzig alias instellingen`) en zien op welke pagina's de alias gebruikt wordt (:guilabel:`Bekijk gebruik`).

.. note::

   Net als bij gewone pagina's (zie :ref:`hoofdstuk 19.1.11 <hoofdstuk-19-1-11>`) zijn wijzigingen aan een alias pas zichtbaar voor bezoekers nadat u de alias expliciet heeft gepubliceerd. Opslaan alleen is niet voldoende.


.. _hoofdstuk-19-2-12:

19.2.12. Takenlijst plugin configureren via CMS
-----------------------------------------------

De Takenlijst plugin toont een gepersonaliseerde lijst met openstaande taken voor
ingelogde gebruikers. Deze taken kunnen afkomstig zijn uit twee verschillende bronnen:

1. **ZGW API taken** - Openstaande taken uit zaakgericht werken systemen
2. **Objects API taken** - Externe taken opgeslagen in de Objects API volgens
   gestandaardiseerde JSON schemas

**Vereisten**

Voordat u de Takenlijst plugin kunt configureren, moeten de volgende koppelingen zijn
ingesteld:

1. **Objects API configuratie** - Zie :ref:`hoofdstuk 8.1 <objects-api-configuratie>`
   voor het configureren van de Objects API service. Deze koppeling is nodig om externe
   taken op te halen.

2. **Object Types configuratie** - In de Objects API moeten een of beide object types zijn
   geconfigureerd met de juiste JSON schemas. Deze object types worden automatisch
   opgehaald en zijn beschikbaar als keuze in de plugin configuratie via hun titel:

   * **Object Type (Url Taak)** - Voor URL-taken (generieke dienstverlening) volgens het volgende
     JSON schema:

     .. code-block:: json

        {
          "type": "object",
          "title": "ObjectType Taak",
          "description": "Externe klant taak schema V1.1.1",
          "required": ["titel", "status", "soort", "identificatie", "verwerker_taak_id", "eigenaar"],
          "properties": {
            "titel": {"type": "string", "description": "Weergave naam van de taak"},
            "status": {
              "enum": ["open", "afgerond", "verwerkt", "gesloten"],
              "type": "string"
            },
            "soort": {
              "enum": ["url", "portaalformulier", "ogonebetaling"],
              "type": "string"
            },
            "identificatie": {
              "type": "object",
              "description": "KVK of BSN waaraan de taak gericht is"
            },
            "url": {
              "type": "object",
              "properties": {
                "uri": {"type": "string", "format": "uri"}
              }
            },
            "verwerker_taak_id": {"type": "string", "format": "uuid"},
            "eigenaar": {"type": "string"}
          }
        }

     Het volledige schema is beschreven in de `Gitbook documentatie voor generieke
     dienstverlening
     <https://dienstverleningsplatform.gitbook.io/platform-generieke-dienstverlening-public/patronen/taken/externe-klanttaak#jsonschema-taak-object-type>`_.

     Open Inwoner toont een taak van dit type alleen als:

     - ``identificatie`` het type ``bsn`` heeft, met het BSN van de ingelogde gebruiker
       als ``value`` (bijvoorbeeld ``{"type": "bsn", "value": "123456782"}``). Taken voor
       een KVK-nummer worden niet getoond;
     - ``url.uri`` is ingevuld: dit is de link waar de gebruiker naartoe gaat;
     - de taak geen ``portaalformulier`` of ``ogonebetaling`` bevat. Taken van die soorten
       worden niet getoond.

     Een taak die hier niet aan voldoet wordt overgeslagen en in de logs gemeld.

   * **Object Type (Extern Formulier Taak)** - Voor (legacy) taken met externe
     formulieren volgens het volgende JSON schema:

     .. code-block:: json

        {
          "$id": "oip-klanttaak.schema.json",
          "type": "object",
          "title": "OIP Klanttaak",
          "required": ["titel", "status", "soort", "betrokkene", "portaalformulier",
                       "verwerker_taak_id", "eigenaar"],
          "properties": {
            "soort": {"const": "externformulier"},
            "titel": {"type": "string"},
            "status": {
              "enum": ["open", "uitgevoerd", "afgebroken", "verwerkt", "ingetrokken"],
              "type": "string"
            },
            "betrokkene": {
              "type": "object",
              "required": ["source", "levelOfAssurance", "authorizee"],
              "properties": {
                "source": {"const": "digid"},
                "levelOfAssurance": {"type": "string"},
                "authorizee": {
                  "type": "object",
                  "properties": {
                    "legalSubject": {
                      "type": "object",
                      "properties": {
                        "identifier": {"type": "string", "pattern": "^[0-9]{9}$"},
                        "identifierType": {"const": "bsn"}
                      }
                    }
                  }
                }
              }
            },
            "portaalformulier": {
              "type": "object",
              "required": ["formulier"],
              "properties": {
                "formulier": {
                  "type": "object",
                  "properties": {
                    "soort": {"const": "url"},
                    "value": {"type": "string", "format": "uri"}
                  }
                }
              }
            },
            "verwerker_taak_id": {"type": "string", "format": "uuid"},
            "eigenaar": {"type": "string"}
          }
        }

     Open Inwoner toont een taak van dit type alleen als ``betrokkene.source`` ``digid``
     is en ``identifier`` het BSN van de ingelogde gebruiker. De link van de taak is
     ``portaalformulier.formulier.value``, aangevuld met de parameter
     ``initial_data_reference`` met de UUID van het object, zodat het externe formulier de
     gegevens van de taak kan ophalen. Een taak die niet aan het schema voldoet wordt
     overgeslagen en in de logs gemeld.

3. **ZGW API configuratie** (optioneel) - Indien u ook openstaande taken uit
   zaaksystemen wilt tonen, configureer dan de ZGW API koppelingen. Zie :ref:`hoofdstuk
   13.3 <zgw-api-configuratie>`.

**Plugin toevoegen aan een pagina**

De Takenlijst plugin wordt meestal toegevoegd aan de homepage of aan een persoonlijke
'Mijn Omgeving' pagina:

1. Navigeer naar de gewenste pagina via Beheer > CMS > Pagina inhoudelijk
2. Klik op :guilabel:`Bewerken` om de pagina te bewerken
3. Open het plugin menu (de knop Wissel structuur, zie :ref:`hoofdstuk 19.2.7 <hoofdstuk-19-2-7>`)
4. Klik op :guilabel:`+` om een nieuwe plugin toe te voegen
5. Selecteer "Taken lijst Plugin" uit de lijst met beschikbare plugins
6. Configureer de plugin met de volgende velden:

**Plugin configuratie**

In het configuratiescherm van de Takenlijst plugin kunt u de volgende instellingen aanpassen:

| **Titel**
| De titel die boven de takenlijst wordt weergegeven (standaard: "Mijn Taken")

| **Object Type (Url Taak)**
| Selecteer hier het object type voor URL-taken uit de dropdown lijst. Wanneer de Objects API correct is geconfigureerd, verschijnen de beschikbare object types automatisch in de lijst op basis van hun titel. Dit object type wordt gebruikt voor externe taken met een directe URL - deze taken leiden de gebruiker direct naar een externe website of formulier.

| **Object Type (Extern Formulier Taak)**
| Selecteer hier het object type voor taken met externe formulieren uit de dropdown lijst. Wanneer de Objects API correct is geconfigureerd, verschijnen de beschikbare object types automatisch in de lijst op basis van hun titel. Dit object type wordt gebruikt voor de legacy implementatie van externe formuliertaken: de gebruiker gaat naar het externe formulier van de taak.

7. Klik op :guilabel:`Opslaan` om de configuratie op te slaan
8. Sleep de plugin naar de gewenste positie in de pagina structuur
9. Klik op :guilabel:`Publiceer` om de wijzigingen live te zetten

**Resultaat**

Na het publiceren van de pagina zien ingelogde gebruikers met een BSN een gepersonaliseerde lijst met hun taken, uit de ZGW API's en de Objects API samen. Elke taak toont:

- Status
- Titel van de taak

Een klik op de taak opent de taak (de link uit de taak) in een nieuw tabblad.

Heeft de gebruiker geen taken, is de gebruiker niet ingelogd of heeft de gebruiker geen BSN (bijvoorbeeld bij inloggen met eHerkenning), dan wordt de plugin niet getoond.

**Troubleshooting**

Als de takenlijst leeg blijft terwijl er wel taken zouden moeten zijn:

1. Controleer of de Objects en Objecttypes API service correct is geconfigureerd
2. Controleer of de object types correct zijn ingevuld in de plugin configuratie
3. Controleer of er daadwerkelijk taken in de Objects API staan met het juiste BSN


.. _hoofdstuk-19-3:

19.3. Overzicht van de plugins
==============================

Hieronder vindt u alle plugins die u via het plugin menu (zie :ref:`hoofdstuk 19.2.7 <hoofdstuk-19-2-7>`) aan een pagina kunt toevoegen. Tussen haakjes staat de groep waaronder u de plugin in de keuzelijst vindt. Welke plugins beschikbaar zijn hangt af van de plek op de pagina: zie de tabel onder de plugins.

| **Bannerafbeelding plugin** (Generiek)
| Een bannerafbeelding bovenaan de pagina. Velden: Bannerafbeelding en Aangepaste afbeeldinghoogte (in pixels; leeg laten voor de originele hoogte).

| **Bannertext plugin** (Generiek)
| Een welkomsttekst bovenaan de pagina, met een Titel en een Omschrijving. Wordt alleen aan ingelogde gebruikers getoond.

| **Tekst** (Generiek)
| Vrije tekst, op te maken met de teksteditor.

| **Afbeelding** (Generiek)
| Een afbeelding uit de bestandsbibliotheek of van een externe locatie. Onder de uitklapblokken vindt u onder andere de afmetingen, uitlijning, een onderschrift, een link en instellingen voor bijsnijden.

| **Videospeler** (Media)
| Een video uit de lijst met video's in de beheeromgeving: dezelfde video's die u bij een product kunt kiezen (zie :ref:`hoofdstuk 11.7 <hoofdstuk-11-7>`).

| **Zaken Plugin** (Generiek)
| De meest recente zaken van de ingelogde gebruiker. Velden: Titel (standaard "Mijn zaken") en het aantal getoonde zaken (1 tot en met 10, standaard 4). Alleen zichtbaar voor gebruikers met een BSN, en alleen als de koppeling met het zaaksysteem is ingesteld (zie :ref:`hoofdstuk 14 <hoofdstuk-14>`).

| **Taken lijst Plugin** (Generiek)
| De openstaande taken van de ingelogde gebruiker, zie :ref:`hoofdstuk 19.2.12 <hoofdstuk-19-2-12>`.

| **Openstaande acties** (Algemeen)
| De openstaande acties en meldingen van de ingelogde gebruiker. Veld: Titel (standaard "Openstaande acties").

| **Mijn afspraken** (Algemeen)
| De geplande balie-afspraken van de ingelogde gebruiker. Veld: Titel (standaard "Geplande balie-afspraken").

| **Externe Link plugin** (Algemeen)
| Een blok met links, zie :ref:`hoofdstuk 19.2.8 <hoofdstuk-19-2-8>`. Alleen zichtbaar voor ingelogde gebruikers.

| **Actieve samenwerkingen Plugin** (Samenwerken)
| De drie meest recente samenwerkingen van de ingelogde gebruiker.

| **Onderwerpen Plugin** (PDC)
| De uitgelichte onderwerpen, of voor ingelogde gebruikers de door hen gekozen onderwerpen.

| **Vragenlijst Plugin** (PDC)
| De uitgelichte, gepubliceerde vragenlijsten (zelfdiagnoses).

| **Productzoeker Plugin** (PDC)
| De productzoeker, waarmee bezoekers op basis van voorwaarden een passend product vinden.

| **Productlocatie Plugin** (PDC)
| Een kaart met de locaties van de producten.

| **CMS Flatpage Plugin** (Generiek)
| Een eenvoudig blok met tekst, met de titel van de pagina als kop.

De plugins Actieve samenwerkingen, Onderwerpen, Vragenlijst, Productzoeker en Productlocatie worden alleen getoond als er een gepubliceerde pagina bestaat die aan de bijbehorende applicatie (Samenwerken app of Producten app) gekoppeld is. Zie :ref:`hoofdstuk 19.4 <hoofdstuk-19-4>`.

**Plugins per plek op de pagina**

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Plek
     - Toegestane plugins
   * - Content
     - Tekst, Afbeelding, Videospeler, Zaken, Taken lijst, Openstaande acties, Mijn afspraken, Externe Link, Actieve samenwerkingen, Onderwerpen, Vragenlijst, Productzoeker, Productlocatie en CMS Flatpage. De plugin Link kan hier alleen binnen een andere plugin worden gebruikt.
   * - Bannerafbeelding
     - Bannerafbeelding
   * - Banner tekst
     - Bannertext
   * - Footer linkerzijde, Footer midden, Footer rechterzijde
     - Tekst, Link en Pagina lijst (zie :ref:`hoofdstuk 19.2.9 <hoofdstuk-19-2-9>`)
   * - Contactformulier plugin
     - Contactformulier plugin (zie :ref:`hoofdstuk 19.2.10 <hoofdstuk-19-2-10>`)
   * - Login Banner
     - Bannerafbeelding, op de inlogpagina


.. _hoofdstuk-19-4:

19.4. Overzicht van de applicaties
==================================

Een applicatie koppelt een onderdeel van Open Inwoner aan een pagina in het CMS (zie :ref:`hoofdstuk 19.1.3 <hoofdstuk-19-1-3>`). De URL van die pagina wordt het startpunt van het onderdeel: koppelt u bijvoorbeeld de applicatie "Mijn Zaken app" aan de pagina met slug ``mijn-zaken``, dan staat het zakenoverzicht op ``/mijn-zaken/``. Een applicatie kan maar aan één pagina gekoppeld zijn, en een pagina met een applicatie kan niet worden gekopieerd.

**Een onderdeel beschikbaar maken**

Een onderdeel van Open Inwoner is voor inwoners pas bereikbaar als er een **gepubliceerde** pagina is die aan de bijbehorende applicatie gekoppeld is. Het instellen van de koppelingen in de beheeromgeving (bijvoorbeeld met het zaaksysteem, zie :ref:`hoofdstuk 14 <hoofdstuk-14>`) is dus niet genoeg. Zonder zo'n pagina:

- staat het onderdeel niet in het menu;
- bestaat het adres van het onderdeel niet, en verwijzen andere pagina's (zoals de sitemap en Mijn Profiel) er niet naar;
- worden plugins die bij het onderdeel horen niet getoond (zie :ref:`hoofdstuk 19.3 <hoofdstuk-19-3>`).

Ook met een gepubliceerde pagina staat een onderdeel niet in de menu's, de footer en de sitemap zolang de functie erachter niet aanstaat: Mijn uitkeringen zonder gekoppelde SSD-dienst, het contactformulier zonder contactregistratie, Veelgestelde vragen zonder algemene vragen, en Mijn vragen en Mijn afspraken als deze in de configuratie van Mijn Profiel uitstaan.

U maakt een onderdeel beschikbaar door een pagina aan te maken, onder Geavanceerde instellingen de applicatie te kiezen (zie :ref:`hoofdstuk 19.1.9 <hoofdstuk-19-1-9>`) en de pagina te publiceren. Zodra u de applicatie kiest, krijgt de pagina de standaardinstellingen van die applicatie: in welk menu ze staat, wie haar mag openen, en het icoon en de indicator. Zo komt Mijn Profiel in het accountmenu en niet in het hoofdmenu, vragen Mijn Zaken en Mijn uitkeringen om in te loggen met DigiD of eHerkenning, en staat de pagina met producten niet in het hoofdmenu (de onderwerpen staan daar zelf al). Had de pagina al een strenger toegangsniveau, een eigen icoon, een eigen indicator of een eigen keuze voor de menu's, dan blijven die behouden, en stond de pagina voor een onderdeel, dan vervalt dat. Kiest u later een andere applicatie, dan blijven de instellingen van de pagina zoals ze zijn. In de pagina instellingen past u ze daarna naar wens aan (zie :ref:`hoofdstuk 19.5 <hoofdstuk-19-5>`). Daarnaast controleert het onderdeel zelf of iemand het mag gebruiken: zo vraagt Mijn Zaken altijd om in te loggen met DigiD of eHerkenning, ook als de pagina voor iedereen toegankelijk is. Zie :ref:`hoofdstuk 14.1 <hoofdstuk-14-1>` voor een volledig voorbeeld met Mijn Zaken.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Applicatie
     - Onderdeel
   * - Profiel app
     - Mijn Profiel: persoonsgegevens, wijzigen van gegevens, acties, contacten, gekozen onderwerpen, meldingen, afspraken en documenten. Onderdelen in- en uitschakelen via :guilabel:`Pagina` > :guilabel:`Configuratie Mijn Profiel...`, zie :ref:`hoofdstuk 19.2.2 <hoofdstuk-19-2-2>`.
   * - Berichten app
     - Berichten: het versturen en ontvangen van berichten.
   * - Samenwerken app
     - Samenwerken: de samenwerkingen (plannen) met acties en sjablonen. Zie :ref:`hoofdstuk 12 <hoofdstuk-12>`.
   * - Mijn Zaken app
     - Mijn Zaken: het zakenoverzicht en de zaakdetails met documenten, en de vragen van de gebruiker (Mijn vragen).
   * - Producten app
     - Onderwerpen en producten, de productzoeker, vragenlijsten en productlocaties. Zie :ref:`hoofdstuk 11 <hoofdstuk-11>`.
   * - Mijn uitkeringen app
     - Mijn uitkeringen: de maandspecificaties en jaaropgaven van uitkeringen.
   * - Mijn Afval app
     - Mijn Afval: de afvalgegevens van de gebruiker. Titel en beschrijving instellen via :guilabel:`Pagina` > :guilabel:`Configuratie Mijn Afval...`, zie :ref:`hoofdstuk 19.2.2 <hoofdstuk-19-2-2>`. De koppeling met Open Afval stelt u in bij :ref:`hoofdstuk 7.1 <hoofdstuk-7-1>`.
   * - OpenKlant applicatie
     - Het contactformulier, zie :ref:`hoofdstuk 19.2.10 <hoofdstuk-19-2-10>`.


.. _hoofdstuk-19-5:

19.5. Menu's, toegang en menu-iconen
====================================

De instellingen van Open Inwoner voor een pagina staan onderaan de pagina instellingen (zie :ref:`hoofdstuk 19.1.9 <hoofdstuk-19-1-9>`). U opent deze via het potloodje in het paginaoverzicht, of via :guilabel:`Pagina` > :guilabel:`Pagina instellingen...` in de CMS-werkbalk.

.. image:: images/cms-frontend-page-options.png
   :alt: De onderdelen Tonen in en Toegang en menu in de pagina instellingen
   :width: 700px

**Tonen in**

Deze instellingen horen bij de versie van de pagina die u bewerkt. Bezoekers zien een wijziging pas nadat u de pagina heeft gepubliceerd.

| **Hoofdmenu**
| De pagina staat in het hoofdmenu en, voor ingelogde gebruikers, in het zijmenu. Dit geldt voor de homepage en de pagina's direct daaronder. Dit is dezelfde instelling als het vinkje in de kolom 'Menu' van het paginaoverzicht (zie :ref:`hoofdstuk 19.1.8 <hoofdstuk-19-1-8>`).

| **Accountmenu**
| De pagina staat in het menu onder de naam van de ingelogde gebruiker, boven Uitloggen. Standaard staat Mijn profiel hier.

| **Footer**
| De kolom van de footer waarin de pagina staat: links, midden of rechts. De pagina staat op de plaats van de plugin Pagina lijst in die kolom (zie :ref:`hoofdstuk 19.2.9 <hoofdstuk-19-2-9>`), in de volgorde van de paginaboom. Laat u het veld leeg, dan staat de pagina niet in de footer. Let op! Staat er in de gekozen kolom geen gepubliceerde plugin Pagina lijst, dan wordt de pagina daar niet getoond. Een nieuwe installatie plaatst deze plugin via setup-configuration in één kolom; voeg hem zo nodig toe aan de andere kolommen.

| **Sitemap**
| De pagina staat in de sitemap. Standaard staat dit aan. De sitemap toont de pagina's als de paginaboom, in groepen met ruimte ertussen: eerst de homepage, dan de pagina's in het accountmenu (zoals Mijn Profiel) met de pagina's eronder, dan de overige pagina's onder de homepage, en onderaan de pagina's in de footer, zoals de privacyverklaring en de proclaimer, in de volgorde van de footer. Een footerpagina staat onderaan, waar ze ook in de paginaboom staat, behalve als ze ook in het hoofdmenu of het accountmenu staat, zoals het contactformulier: dan staat ze bij die pagina's. Zet u het uit, dan nemen de pagina's eronder haar plaats in.

Tijdens stappen die een gebruiker eerst moet afronden, zoals inloggen of uitloggen, worden het hoofdmenu en het zijmenu niet getoond. Het accountmenu blijft zichtbaar.

Het zijmenu en de menuknop op mobiel verschijnen alleen als het hoofdmenu meer bevat dan de homepage; op mobiel verschijnt de knop ook als er onderwerpen te tonen zijn. Bezoekers die niet zijn ingelogd krijgen de menuknop dus te zien zodra er pagina's in het hoofdmenu staan die voor iedereen toegankelijk zijn. Het zijmenu is alleen voor ingelogde gebruikers.

**Toegang en menu**

Deze instellingen gelden voor de pagina in alle talen en versies. Ze gaan direct in wanneer u op :guilabel:`Opslaan` klikt, ook voor de gepubliceerde versie: publiceren is niet nodig. Om ze te kunnen wijzigen moet de pagina wel een conceptversie hebben (zie :ref:`hoofdstuk 19.1.9 <hoofdstuk-19-1-9>`).

| **Onderdeel**
| Een deel van een applicatie waar de pagina voor staat, zoals Mijn vragen (een onderdeel van Mijn Zaken) of Mijn afspraken en Meldingsvoorkeuren (onderdelen van Mijn Profiel). Zo krijgt het onderdeel een eigen plaats in de menu's en de sitemap; plaats de pagina van Meldingsvoorkeuren onder Mijn Profiel om haar daar in de sitemap te tonen. Meldingsvoorkeuren is alleen beschikbaar als Mijn meldingen aanstaat in de configuratie van Mijn Profiel en er in de Algemene configuratie minstens één soort melding aanstaat. Ook de Zelftest (de vragenlijsten voor zelfdiagnose, een onderdeel van de applicatie Producten) kan een eigen pagina hebben; plaats die onder de homepage, bij de andere diensten. De Zelftest is alleen beschikbaar als Zelfdiagnose aanstaat in de configuratie van Mijn Profiel en er een gepubliceerde vragenlijst is. De pagina leidt naar het onderdeel: wie de pagina opent, komt op het onderdeel terecht, en in het menu is de pagina actief zolang de gebruiker in het onderdeel is. De pagina staat alleen in de menu's als het onderdeel beschikbaar is, bijvoorbeeld als Mijn afspraken aanstaat in de configuratie van Mijn Profiel en de pagina van Mijn Profiel gepubliceerd is. Een pagina met een gekoppelde applicatie kan niet voor een onderdeel staan. De toegang van de pagina geldt ook voor het onderdeel zelf. Klikt u op een scherm van het onderdeel (bijvoorbeeld een vraag in Mijn vragen) op :guilabel:`Bewerken` in de CMS-werkbalk, dan opent u de pagina die voor het onderdeel staat.

| **Toegang**
| Wie de pagina mag openen. U kiest uit:

- **Iedereen**: ook bezoekers die niet zijn ingelogd;
- **Ingelogd**: alle ingelogde gebruikers;
- **Ingelogd met DigiD of eHerkenning**: gebruikers die zijn ingelogd met DigiD (BSN) of eHerkenning (KvK);
- **Beheerders**: alleen beheerders.

Een bezoeker die niet is ingelogd en de pagina niet mag openen, wordt naar de inlogpagina gestuurd. Een ingelogde gebruiker die de pagina niet mag openen, wordt naar de homepage gestuurd. De pagina staat alleen in de menu's, de footer en de sitemap voor wie de pagina mag openen. Is aan de pagina een applicatie gekoppeld, dan geldt de toegang ook voor alle onderdelen van die applicatie, behalve voor stappen die een gebruiker moet kunnen afronden, zoals het voltooien van de registratie. Beheerders kunnen alle pagina's openen.

| **Alleen tonen als …**
| Dit veld verschijnt alleen bij pagina's van een applicatie of onderdeel dat alleen voor sommige gebruikers zinvol is; het veld noemt dan voor wie. Staat het aan (de standaard), dan staat de pagina alleen in de menu's, de footer en de sitemap voor gebruikers voor wie dit geldt. Anderen kunnen de pagina nog wel openen, als de toegang dat toestaat. Zet het uit om de pagina aan iedereen te tonen die haar mag openen.

Dit geldt voor **Mijn uitkeringen**: de pagina staat dan alleen in de menu's voor gebruikers die een maandspecificatie of jaaropgave hebben in de periode die de pagina aanbiedt. Dit wordt bij het inloggen opgezocht en een dag onthouden, of korter als eerder een nieuwe maandspecificatie of jaaropgave beschikbaar komt. Zolang het niet bekend is, staat de pagina in de menu's. Gebruikers zonder BSN zien de pagina niet; beheerders zien haar altijd.

| **Indicator**
| Toont een teller naast de titel van de pagina in het menu. U kunt kiezen uit het aantal nieuwe contacten bij Samenwerken en het aantal nieuwe berichten.

| **Icoon**
| Het icoon dat in het menu naast de titel van de pagina wordt getoond. U kiest het icoon uit een vaste lijst van ruim 50 iconen, gegroepeerd per thema. Via de link "click here to view all available icons" in de helptekst opent u een overzicht van alle beschikbare iconen met hun naam. Heeft de homepage geen eigen icoon, dan krijgt ze in het menu het huisje.

.. note::

   De iconen in het menu komen uit deze vaste lijst. Dit is iets anders dan het veld "Icoon" van de plugin Link (zie :ref:`hoofdstuk 19.2.8 <hoofdstuk-19-2-8>`): daar vult u zelf de naam van een Material Icon in.


.. _hoofdstuk-19-6:

19.6. CMS-pagina's via setup-configuration
==========================================

Bij een nieuwe installatie kan de technisch beheerder de belangrijkste CMS-pagina's automatisch laten aanmaken via setup-configuration (stap ``cms_pages_config``, zie :ref:`configuration_setup_config` in de technische documentatie). Deze stap kan een gepubliceerde homepage aanmaken met een aantal standaard plugins, per applicatie een gepubliceerde pagina onder de homepage (inclusief de toegang, het icoon en de indicator, en de instellingen van Mijn Profiel), en een Pagina lijst in een van de footerkolommen, met daarin het contactformulier en de sitemap.

Let op! Wordt setup-configuration opnieuw uitgevoerd, dan worden de titels, de toegang, het icoon en de indicator, de instellingen van Mijn Profiel en de door de stap beheerde plugins op de homepage overschreven. Wijzigingen die u daar via het CMS heeft gemaakt gaan dan verloren. Overige inhoud blijft ongewijzigd.


.. _hoofdstuk-19-7:

19.7. De homepage inrichten
===========================

De homepage is de pagina die bezoekers zien op het hoofdadres van Open Inwoner (bijvoorbeeld ``https://openinwoner.nl/``). In het CMS is dit de startpagina: de pagina met het icoontje van het huisje in het paginaoverzicht (zie :ref:`hoofdstuk 19.1.2 <hoofdstuk-19-1-2>`).

.. image:: images/homepage-pagetree.png
   :alt: De startpagina in het paginaoverzicht, met het icoontje van het huisje
   :width: 700px

De homepage gebruikt het sjabloon "Home page template". Dit sjabloon heeft drie plekken waar u plugins kunt plaatsen (zie ook de tabel in :ref:`hoofdstuk 19.3 <hoofdstuk-19-3>`):

- **Bannerafbeelding**: een afbeelding bovenaan de pagina, met de plugin Bannerafbeelding.
- **Banner tekst**: een welkomsttekst voor ingelogde gebruikers, met de plugin Bannertext.
- **Content**: de inhoud van de pagina, zoals tekst, onderwerpen, de productzoeker of de zaken van de gebruiker.

**Stappenplan**

1. Maak de homepage aan via Beheer > CMS > Pagina inhoudelijk (zie :ref:`hoofdstuk 19.1.5 <hoofdstuk-19-1-5>`). Is het de eerste pagina van de website, dan wordt deze automatisch de startpagina. Wilt u een andere pagina als startpagina gebruiken, stel deze dan in via :guilabel:`Instellen als startpagina` (zie :ref:`hoofdstuk 19.1.2 <hoofdstuk-19-1-2>`).
2. Open de pagina en klik in de CMS-werkbalk op :guilabel:`Bewerken` (of :guilabel:`Nieuw concept`).
3. Open het plugin menu (zie :ref:`hoofdstuk 19.2.7 <hoofdstuk-19-2-7>`). Klik bij elke plek op :guilabel:`+` om een plugin toe te voegen. Bij Bannerafbeelding en Banner tekst is maar één soort plugin toegestaan: het formulier van die plugin opent dan direct.
4. Klik op :guilabel:`Publiceer`. Pas dan is de homepage zichtbaar voor bezoekers (zie :ref:`hoofdstuk 19.1.11 <hoofdstuk-19-1-11>`).

.. image:: images/homepage-structure.png
   :alt: Het plugin menu van de homepage met een bannerafbeelding, een bannertekst en een tekst
   :width: 700px

**Wat ziet een bezoeker die niet is ingelogd?**

Een bezoeker die niet is ingelogd ziet de bannerafbeelding, daaronder de welkomsttekst en daarna de plugins in Content. De welkomsttekst komt niet uit het CMS, maar uit de velden "Koptekst homepage" en "Introductietekst homepage" onder Algemene configuratie > Paginateksten (zie :ref:`hoofdstuk 20.1.5 <hoofdstuk-20-1-5>`). De plugin Bannertext wordt aan deze bezoekers niet getoond.

.. image:: images/homepage-anonymous.png
   :alt: De homepage voor een bezoeker die niet is ingelogd, met de welkomsttekst uit de configuratie
   :width: 700px

**Wat ziet een ingelogde inwoner?**

Een ingelogde gebruiker ziet in plaats van de welkomsttekst uit de configuratie de plugin Bannertext. Achter de titel van deze plugin staat de naam van de gebruiker, bijvoorbeeld "Welkom Gerda Gebruiker". Heeft u geen Bannertext plugin toegevoegd, dan ziet een ingelogde gebruiker geen welkomsttekst.

.. image:: images/homepage-resident.png
   :alt: De homepage voor een inwoner die is ingelogd met DigiD, met de bannertekst en de naam van de inwoner
   :width: 700px

Let op! Dit geldt voor elke pagina met het sjabloon "Home page template", niet alleen voor de homepage. Ook op andere pagina's met dit sjabloon zien bezoekers die niet zijn ingelogd de welkomsttekst uit de configuratie.

**Plugins die een applicatie nodig hebben**

De plugins Onderwerpen, Vragenlijst, Productzoeker en Productlocatie worden alleen getoond als er een gepubliceerde pagina is die aan de Producten app gekoppeld is. Voor de plugin Actieve samenwerkingen is dat een gepubliceerde pagina met de Samenwerken app. Ziet u een plugin niet op de homepage, controleer dan of de pagina met de bijbehorende applicatie bestaat en gepubliceerd is (zie :ref:`hoofdstuk 19.3 <hoofdstuk-19-3>` en :ref:`19.4 <hoofdstuk-19-4>`).

De plugin Onderwerpen toont aan bezoekers die niet zijn ingelogd de gepubliceerde onderwerpen die als uitgelicht zijn gemarkeerd (zie :ref:`hoofdstuk 11.2 <hoofdstuk-11-2>`). De titel en introductietekst boven de onderwerpen stelt u in onder Algemene configuratie > Paginateksten (zie :ref:`hoofdstuk 20.1.5 <hoofdstuk-20-1-5>`).

.. image:: images/homepage-onderwerpen.png
   :alt: De plugin Onderwerpen op de homepage, met de uitgelichte onderwerpen
   :width: 700px

**Bezoekers doorsturen naar de inlogpagina**

Wilt u dat bezoekers die niet zijn ingelogd de homepage niet zien, dan kunt u hen doorsturen naar een andere pagina, bijvoorbeeld de inlogpagina. Vul hiervoor onder Algemene configuratie het veld "Stuur niet-ingelogde gebruiker door naar" in, bijvoorbeeld met ``/accounts/login/`` (zie :ref:`hoofdstuk 20.1.1 <hoofdstuk-20-1-1>`). Na het inloggen komt de gebruiker op de homepage terecht.

.. image:: images/homepage-redirect-setting.png
   :alt: Het veld Stuur niet-ingelogde gebruiker door naar in de algemene configuratie
   :width: 700px

De bannerafbeelding op de inlogpagina stelt u niet in op de homepage, maar in de alias ``login_banner`` (zie :ref:`hoofdstuk 19.2.11 <hoofdstuk-19-2-11>`). Hierin kunt u de plugin Bannerafbeelding plaatsen.

**Als er geen gepubliceerde homepage is**

Zolang de homepage niet is gepubliceerd, worden bezoekers van het hoofdadres doorgestuurd naar de beheeromgeving. Bezoekers die niet zijn ingelogd komen daar op het inlogscherm van de beheeromgeving terecht. Controleer daarom na het inrichten altijd of de homepage gepubliceerd is.

**Homepage via setup-configuration**

Bij een nieuwe installatie kan de technisch beheerder de homepage, met een aantal standaard plugins, automatisch laten aanmaken via setup-configuration. Zie :ref:`hoofdstuk 19.6 <hoofdstuk-19-6>`.
