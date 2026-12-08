#!/usr/bin/env python3
"""PreToolUse-hook: stopper medisinske/helsepåstander i annonse- og produkttekst (CLAUDE.md: «Ingen medisinske påstander»).

Kjøres før Write, Edit og Shopify-mutasjoner. Finner den en forbudt formulering,
blokkeres kallet (exit 2) og Claude får beskjed om å skrive om teksten.
Filer under .claude/ (agenter, skills, denne hooken) sjekkes ikke.
"""
import json
import re
import sys

FORBUDT = [
    (r"\bcur(e|es|ed|ing)\b", "cure"),
    (r"\bheal(s|ed|ing)?\b", "heal"),
    (r"\b(relieve[sd]?|reliev(ing)?|eliminat\w*|stop[sp]?\w*)\s+(back|neck|wrist|joint|shoulder)?\s*pain\b", "relieves pain"),
    (r"\bpain[- ]?(relief|free)\b", "pain relief"),
    (r"\b(reduce[sd]?|prevent\w*|eliminat\w*|no more|end[s]?)\s+(digital\s+)?eye[- ]?strain\b", "reduces eye strain"),
    (r"\bprotect\w*\s+your\s+(eyes|eyesight|vision)\b", "protects your eyes"),
    (r"\b(fix(es)?|correct\w*|cure\w*)\s+(your\s+)?posture\b", "fixes posture"),
    (r"\b(treat\w*|prevent\w*)\s+(insomnia|headaches?|migraines?|carpal tunnel|back pain|neck pain)\b", "treats/prevents condition"),
    (r"\bclinically[- ](proven|tested)\b", "clinically proven"),
    (r"\bdoctor[- ](recommended|approved)\b", "doctor recommended"),
    (r"\bmedical[- ]grade\b", "medical-grade"),
    (r"\bfda[- ](approved|cleared)\b", "FDA approved"),
    (r"\bkurerer\b|\bhelbreder\b|\bfjerner\s+(rygg|nakke)smerter\b", "kurerer/helbreder"),
]


def tekst_fra(tool, inp):
    if tool == "Write":
        return inp.get("file_path", ""), inp.get("content", "")
    if tool == "Edit":
        return inp.get("file_path", ""), inp.get("new_string", "")
    return "", json.dumps(inp.get("variables", inp), ensure_ascii=False)


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    tool = data.get("tool_name", "")
    sti, tekst = tekst_fra(tool, data.get("tool_input", {}) or {})
    if "/.claude/" in sti.replace("\\", "/") or sti.endswith(("CLAUDE.md", ".py", ".js", ".json", ".css", ".liquid")):
        return 0
    funn = []
    for mønster, navn in FORBUDT:
        m = re.search(mønster, tekst, re.IGNORECASE)
        if m:
            funn.append(f"«{m.group(0)}» ({navn})")
    if not funn:
        return 0
    print(
        "Blokkert av DeskLab-regel: ingen medisinske påstander i annonse-/produkttekst.\n"
        "Fant: " + ", ".join(funn) + "\n"
        "Skriv om til konkrete, ikke-medisinske fordeler (f.eks. «softer, even light», "
        "«a tidier desk», «comfortable height») og prøv igjen.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
