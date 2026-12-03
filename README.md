
# Campus-Lagerbestand

Webbasierte Anwendung zur Prüfung und Gegenüberstellung von
Rechnungen und Lieferscheinen mit integrierter Lagerbestandsverwaltung.

## Projektbeschreibung

Die Anwendung wurde im Rahmen des IHK-Abschlussprojekts
für den Ausbildungsberuf Fachinformatiker Anwendungsentwicklung
entwickelt.

Ziel ist die Digitalisierung und Vereinfachung des Abgleichs
von Rechnungen, Lieferscheinen und Lagerbeständen.

## Funktionsumfang

- Benutzeranmeldung und Abmeldung
- Dashboard mit Rechnungsstatus und aktuellen Vorgängen
- Verwaltung von Rechnungen und Rechnungspositionen
- Verwaltung von Lieferscheinen und Lieferpositionen
- Zuordnung mehrerer Lieferscheine zu einer Rechnung
- Berücksichtigung von Teillieferungen
- Automatische Ermittlung des Rechnungsstatus
- Erkennung von Mengenabweichungen
- Lagerbestandsverwaltung
- Manuelle Korrekturen, Schäden und Retouren
- Geschützter Dokumentenupload und Download
- Excel-Export von Rechnungen und Lagerbeständen
- Datensicherung und Wiederherstellungsprüfung

Die Erfassung der Dokumentpositionen erfolgt manuell.
Eine automatische Texterkennung (OCR) ist nicht Bestandteil
der Anwendung.

## Technologien

| Technologie | Verwendung |
|---|---|
| Python 3.13 | Programmiersprache |
| Django 6.0.4 | Webframework |
| SQLite | Relationale Datenbank |
| Bootstrap 5.3.3 | Benutzeroberfläche |
| HTML / CSS | Darstellung |
| openpyxl | Excel-Export |
| Pillow | Bildvalidierung |
| python-dotenv | Umgebungskonfiguration |
| Git / GitHub | Versionsverwaltung |

## Installation unter Windows

Voraussetzungen:

- Python 3.13
- Git
- PowerShell

Repository herunterladen:

```powershell
git clone https://github.com/JanisSpilva/IHK-LagerProjekt.git
cd IHK-LagerProjekt
```

Virtuelle Umgebung erstellen und aktivieren:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Abhängigkeiten installieren:

```powershell
python -m pip install -r requirements.txt
```

## Umgebungskonfiguration

Beispielkonfiguration kopieren:

```powershell
Copy-Item .env.example .env
```

Zwei unterschiedliche geheime Schlüssel erzeugen:

```powershell
python -c "import secrets; print(secrets.token_hex(48))"
```

Den Befehl zweimal ausführen und die erzeugten Schlüssel
in der Datei `.env` eintragen.

Die Datei `.env` darf nicht veröffentlicht werden.

## Datenbank einrichten

```powershell
python manage.py migrate
python manage.py createsuperuser
```

## Anwendung starten

```powershell
python manage.py runserver
```

Die Anwendung ist lokal erreichbar unter:

http://127.0.0.1:8000/

Django-Administration:

http://127.0.0.1:8000/admin/

## Qualitätssicherung

```powershell
python manage.py check
python manage.py test core
```

Die automatisierten Tests überprüfen unter anderem:

- Rechnungs- und Lieferscheinvergleich
- Teillieferungen und Mengenabweichungen
- Lagerbestandsberechnung
- Schutz manueller Bestandskorrekturen
- Authentifizierung und Zugriffsschutz
- Dateivalidierung
- Geschützte Dokumentendownloads
- Excel-Formula-Injection
- HTML-Escaping zum Schutz vor XSS

## Datensicherung

Vor der Datensicherung den Entwicklungsserver beenden.

```powershell
.\backup.ps1
```

Die Sicherungen werden in zeitgestempelten Verzeichnissen
unter `backups/` abgelegt.

## Wiederherstellungstest

```powershell
python test_restore.py
```

Der Wiederherstellungstest überprüft die Datenbankintegrität,
den Zugriff auf die gespeicherten Datensätze sowie die
Verfügbarkeit referenzierter Dokumentdateien.

Die ursprüngliche Datenbank wird dabei nicht verändert.

## Produktivkonfiguration

Eine separate Produktivkonfiguration befindet sich unter:

config/settings_production.py

Prüfung der sicherheitsrelevanten Einstellungen:

```powershell
python manage.py check --deploy --settings=config.settings_production
```

Für den tatsächlichen Produktivbetrieb sind ein geeigneter
Webserver, HTTPS, eine sichere Infrastruktur und eine
angepasste Umgebungskonfiguration erforderlich.

HSTS ist erst nach erfolgreicher HTTPS-Konfiguration
zu aktivieren.

Der Django-Entwicklungsserver ist nicht für den
Produktivbetrieb vorgesehen.

## Datenschutz und Sicherheit

Geheime Schlüssel, lokale Datenbanken, hochgeladene Dokumente,
Datensicherungen und virtuelle Python-Umgebungen werden
nicht im Git-Repository gespeichert.

Die Dateivalidierung ersetzt keine vollständige
Schadsoftwareprüfung.

## Projektstatus

Die Anwendung wurde lokal implementiert und getestet.
Die Produktivkonfiguration wurde vorbereitet.

Eine tatsächliche Bereitstellung in der
Unternehmensinfrastruktur wurde noch nicht verifiziert.
