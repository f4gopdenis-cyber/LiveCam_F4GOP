"""Outil de developpement : liste les textes a traduire (tous les tr("...") du programme)
et verifie que chaque langue les a tous.   python tools_i18n.py [--manquants]"""
import ast
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DIRS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"]
# textes passes a tr() par une variable (noms des themes, marque « Autres », modeles serveurs, boussole)
EXTRA = ["Système (Windows)", "Sombre", "Clair", "Bleu Kenwood", "Néon (style TxPix)", "Personnalisé",
         "Autres (serveur déjà lancé)", "Hamlib rigctld (déjà lancé)", "Hamlib (rigctld)", "O"] + \
        ["dir:" + d for d in DIRS]


def texts():
    found = set(EXTRA)
    for f in glob.glob(os.path.join(HERE, "stationlive", "*.py")) + [os.path.join(HERE, "station_live.py")]:
        tree = ast.parse(open(f, encoding="utf-8").read())
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and (isinstance(n.func, ast.Name) and n.func.id == "tr"
                                            or isinstance(n.func, ast.Attribute) and n.func.attr == "tr") and n.args \
                    and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
                found.add(n.args[0].value)
    return sorted(found)


def check():
    """-> {langue: [textes manquants]} et {langue: [traductions dont les %s/%d ne collent pas]}"""
    import re
    all_t = texts()
    missing, bad = {}, {}
    for path in sorted(glob.glob(os.path.join(HERE, "stationlive", "lang", "*.json"))):
        code = os.path.basename(path)[:-5]
        table = json.load(open(path, encoding="utf-8"))
        missing[code] = [t for t in all_t if not table.get(t)]
        fmt = re.compile(r"%(?:\(\w+\))?[-+#0]*\d*(?:\.\d+)?[sdfxXr%]")
        bad[code] = [t for t in all_t if table.get(t) and sorted(fmt.findall(t)) != sorted(fmt.findall(table[t]))]
    return missing, bad


if __name__ == "__main__":
    if "--manquants" in sys.argv:
        m, b = check()
        for code in m:
            print(code, "manquants :", len(m[code]), " formats faux :", len(b[code]))
            for t in m[code][:20] + b[code][:20]:
                print("   ", repr(t)[:100])
        sys.exit(1 if any(m.values()) or any(b.values()) else 0)
    json.dump(texts(), sys.stdout, ensure_ascii=False, indent=1)
