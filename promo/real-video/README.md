# rmink skola-video av riktiga sidor från plattan

En tyst, textad video (cirka 51 s, svenska) gjord av en riktig arbetsbok på
plattan, *Plus och minus* i `rmink/Skola/Matematik/Plus och minus/`: appens
mappvy, omslaget, elevens egen handstil (skriven igen streck för streck från
`.rm`-filen), *Kör nästa varv*, den rättade revisionen r02, facitlagret och
resultatsidan (6 av 41 p). 16:9 och 4:5.

Sidorna är inte omritade: `pages.py` renderar varje PDF-sida i de nedladdade
`.rmdoc`-filerna med bläcket på, som plattan visar dem. Mappvyn är en
skärmbild av reMarkables skrivbordsapp, sparad som `promo/out/real/app-folder.png`.

```bash
# ladda ner revisionerna (från repots rot, med projektets venv)
python -c "from rmink import cloud; t = cloud.load_token(); b = '/rmink/Skola/Matematik/Plus och minus/Plus och minus'
open('r02.rmdoc', 'wb').write(cloud.get(t, b + '/Plus och minus r02 · 6 av 41 p'))
open('r01.rmdoc', 'wb').write(cloud.get(t, b + '/Tidigare/Plus och minus r01_2'))"
python promo/real-video/pages.py promo/out/real r01=r01.rmdoc r02=r02.rmdoc
python promo/real-video/render.py sv wide --stills 7,13,19,26,32,38,44   # granskningsark
python promo/real-video/render.py sv wide    # → promo/out/rmink-skola-real-sv-16x9.mp4
python promo/real-video/render.py sv tall    # → promo/out/rmink-skola-real-sv-4x5.mp4
```

Kamerans lägen och ringarna i `video.html` anges i sidpixlar i renderingarna på
200 dpi (1243 × 1657); de mättes med PyMuPDF:s `search_for` på PDF:en.

## Varumärket

Videon bär Hegwaldrs identitet (filerna delas i `promo/brand/`, kopior från
hegwaldr-repot): nattblått runt enheterna med gult som accent, Barlow Semi
Condensed för kapitel, rubriker och stegrad, Inter för texten. Logotypen visas
stort i de första sekunderna med "rmink – av Hegwaldr", sitter sedan uppe till
vänster och signerar det ljusa slutkortet.

Plattans sidor laddades ner före 2.30, så logotypen som rmink trycker nu läggs
på dem i `video.html` där 2.30 sätter den: "rmink av" och den enfärgade
logotypen vid omslagets fot, och den lilla skölden 42 pt från vänster längst ner
på varje senare sida (`hegwaldr-mark.svg` och `hegwaldr-lockup.svg` här är
kopior av `src/rmink/brand/`). Själva sidlayouten är fortfarande den tidigare.
