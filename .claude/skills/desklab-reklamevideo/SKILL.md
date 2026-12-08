---
name: desklab-reklamevideo
description: Lag en ferdig annonsevideo (Meta/TikTok, 9:16 og 4:5) for et DeskLab-produkt fra ekte klipp – fjern vannmerker/tekst, beat-synkede kutt, kule overganger og effekter, sluttkort med navn, pris, 14-day returns og CE/RoHS, og lisensfri musikk. Bruk når eieren sender videoklipp og ber om reklame, annonse, «ads», TikTok-video eller ny versjon av en video.
---
# DeskLab-reklamevideo

Lever korte statuslinjer på norsk underveis. Alt arbeid skjer i scratchpad; ferdige filer sendes med SendUserFile.

## Faste regler (eieren har bedt om disse)
- **Ekte opptak, ikke animasjon**, når eieren sender klipp. 3D/animasjon kun hvis eieren ber om det.
- **Ingen tekst før sluttkortet.** Bare produktnavn på slutten.
- **Prisen vises aldri før sluttkortet.**
- Sluttkortet skal ha: `Produktnavn™` → pris → chips **«14-day returns»** og **«CE & RoHS certified»** (kun sertifiseringer som faktisk er dokumentert for produktet) → «Shop now →» → `thedesklab.store`.
- Kule overganger (whip/motion blur, zoom-punch, flash på drop, glitch, dip-to-black) og effekter (bloom, chroma, light leak, vignett, grain) – synket til takten.
- Ingen medisinske påstander, ingen oppfunne funksjoner. Produktet skal se ut som referansebildene.
- Musikk: eierens egen sang kan brukes i en versjon, men **betalt annonse skal bruke den lisensfrie versjonen** (opphavsrett). Lever alltid begge.
- Rettigheter: bruk bare klipp eieren har tillatelse til. Spør hvis det er uklart.

## Steg
1. **Inn:** Kopier klippene til `scratchpad/<prosjekt>/in/` (v1.mp4, v2.mp4 …). `ffprobe` for oppløsning/fps/lengde. Lag kontaktark (`fps=1,tile`) og se på dem. Transkriber evt. lyd med faster-whisper (les lyd via `soundfile`, ikke filsti).
2. **Rens:** `scripts/clean.py` – tegn-maske (tophat/blackhat/farge) + `cv2.inpaint` på vannmerke-regioner, egne masker for innbrent tekst. Juster `regions()` per klipp (posisjon og tidsvindu). Sjekk stillbilder før/etter. Ikke bruk ffmpeg `delogo` (gir synlige flekker).
3. **Takt:** Finn BPM og første slag i sangen; sett beat-grid `B(k)`. Kutt på slag, «drop» på første vokal/refreng.
4. **Klipp:** `scripts/edit.py` – `SEG` (start, slutt, kilde, kildetid) og `TR` (overgang per kutt). 1080x1920, 30 fps. `BORDER_REPLICATE` (ikke REFLECT). Ken Burns + beat-pulse.
5. **Sluttkort:** `scripts/endcard.html` + `scripts/render_end.js` (Playwright) → `endf/e_###.jpg`. Oppdater produktbilde, navn, pris.
6. **Lyd:** `scripts/audio5.py` – versjon A (eierens sang + SFX) og B (original, lisensfri synth-pop på samme grid). Whoosh på overganger, boom/klikk på flash, pop på sluttkort-elementer. Loudnorm to-pass til −14 LUFS.
7. **Mux og eksport:** libx264 crf 21, AAC 192k, `+faststart`. Lag 4:5 (1080x1350) ved behov. Navn: `<Produkt>-Meta-MED-SANGEN.mp4` og `<Produkt>-Meta-LISENSFRI-MUSIKK.mp4`.
8. **Kontroll:** kontaktark av ferdig video, sjekk at ingen tekst/pris dukker opp før sluttkortet, at vannmerker er borte, og at lyden ikke klipper. Send filene og nevn kjente svakheter ærlig.

## Skript
`scripts/` inneholder referanseversjonen fra GlowBar™-annonsen (des. 2026). Kjør fra prosjektmappen (relative stier `in/`, `endf/`). Avhengigheter: python3, opencv, numpy, scipy, soundfile, ffmpeg, Playwright (forhåndsinstallert Chromium).
