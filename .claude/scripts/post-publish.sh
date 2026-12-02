#!/usr/bin/env bash
# Nachbearbeitung neuer Blog-Artikel — läuft automatisch vor jedem Deploy
# (.github/workflows/pages.yml) und kann jederzeit lokal im Repo-Root laufen.
#   0. Bekannte Falschschreibungen von Firmennamen korrigieren (fix-names.py)
#   1. Quellen-Box mit verifizierten Primärquellen ergänzen
#   2. Glass-Designsystem + Navigation + Impressum-Footer einbinden (add_glass_css.py)
#   3. Blog-Archiv um fehlende Artikel ergänzen (nur, wenn blog/archiv.html existiert)
# Alle Schritte sind idempotent. Ein Fehler in einem Schritt bricht nichts ab,
# sondern erzeugt nur eine Warnung — die Seite wird trotzdem veröffentlicht.
cd "$(dirname "$0")/../.." || exit 0
D=.claude/scripts

step() {
  echo "▶ $1"
  shift
  if ! "$@"; then
    echo "::warning::Nachbearbeitung fehlgeschlagen: $*"
  fi
}

step "Firmennamen korrigieren"  python3 "$D/fix-names.py"
# Design-Einbindung (apply-glow.py) bewusst NICHT automatisch: das Design wird
# seitenweit über das Glass-Designsystem gesteuert (Entscheidung 02.12.2026).
step "Quellen-Box ergänzen"     python3 "$D/add-sources.py"
# Glass-Designsystem, Navigation (nav.js), Impressum-Footer, Consent-Fix für neue Seiten
step "Designsystem einbinden"   python3 add_glass_css.py
if [ -f blog/archiv.html ] && [ -f "$D/build-archiv.py" ]; then
  step "Blog-Archiv aktualisieren" python3 "$D/build-archiv.py"
fi
exit 0
