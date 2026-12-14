"""Chaque texte du programme (tr("...")) existe dans toutes les langues, avec les memes %s / %d."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tools_i18n  # noqa: E402

missing, bad = tools_i18n.check()
ok = True
for code in missing:
    if missing[code] or bad[code]:
        ok = False
        print("%s : %d manquants, %d formats faux" % (code, len(missing[code]), len(bad[code])))
        for t in (missing[code] + bad[code])[:30]:
            print("   ", repr(t)[:110])
print("LANGUES OK (%d textes, %d langues)" % (len(tools_i18n.texts()), len(missing) + 1) if ok else "LANGUES : ECHEC")
sys.exit(0 if ok else 1)
