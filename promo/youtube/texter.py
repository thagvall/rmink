"""What the YouTube channel says: the channel itself, the playlists and each film."""

KANAL = {
    "Namn": "Hegwaldr",
    "Användarnamn, i den här ordningen": "@hegwaldr\n@hegwaldr.se\n@hegwaldr_se",
    "Beskrivning": """Gjort för hand. Kvar i generationer.

Hegwaldr gör det komplexa konkret, beständigt och användbart, med AI som verktyg och handen som utgångspunkt.

Här visar vi hur det fungerar. Först ut är rmink, som låter penna och papper möta det digitala. Skriv eller rita för hand på en reMarkable, och få tillbaka en rättad läxa, en måttsatt ritning eller en planerad vecka.

Välj en spellista efter det du vill göra: skola, bygg, kalender eller börja från början.

rmink är gratis och har öppen källkod.""",
    "Länkar": "rmink: https://rmink.hegwaldr.eu\nrmink för skola: https://rmink.hegwaldr.eu/skola\nrmink för bygg: https://rmink.hegwaldr.eu/bygg\nKällkoden: https://github.com/thagvall/rmink",
    "Nyckelord": "Hegwaldr, rmink, reMarkable, reMarkable 2, handskrift, digitalt bläck, handritning, läxa, ritning, AI",
}

LISTOR = [
    ("rmink: börja här", "Vad rmink är och vad du kan göra med det. Börja med den långa filmen.", ["lang", "rmink", "kartan"]),
    ("rmink för skola", "Läxor och arbetsböcker som besvaras med pennan och kommer tillbaka rättade, med facit.", ["laxan", "skolan", "arbetsboken"]),
    ("rmink för bygg", "Från handritning till digital ritning med mått, frågor och alternativ, varv för varv.", ["garaget", "bastun", "bygg", "ritning", "bastun-ops", "ops", "bastun-3d"]),
    ("rmink för kalender", "Kalendern på plattan: boka och bocka av med pennan, tillsammans med Google Kalender.", ["kalendern"]),
    ("Hegwaldr", "Namnet, märket och berättelsen bakom Hegwaldr.", ["hegwaldr"]),
]

FOT = """rmink är gratis och har öppen källkod. Provat på reMarkable 2.
Källkoden: https://github.com/thagvall/rmink

rmink – av Hegwaldr. Gjort för hand. Kvar i generationer.

Inte knutet till eller godkänt av reMarkable AS. "reMarkable" är ett varumärke som tillhör reMarkable AS."""

# The films that are up get a new upload: the voice is calmer (promo/ljud.py) and the slogan in the opening is new.
# bygg.py prepares a film here again although it has "uppe". Empty this when the new ones are up.
BYTS = {"lang", "laxan", "garaget", "bastun", "kalendern", "skolan", "arbetsboken", "bygg", "ritning", "bastun-ops", "ops", "rmink", "hegwaldr",
        "kartan", "bastun-3d"}  # fmt: skip

FILMER = {
    "lang": {
        "mapp": "1 En penna. Nio världar",
        "uppe": "https://youtu.be/9qLqASC9jts",
        "voice": "3d-video",
        "filmer": [("rmink-3d-sv-16x9-tommy2.mp4", "Film")],
        "titel": "En penna. Nio världar. | rmink för reMarkable",
        "text": """Tänk dig att kombinera den analoga känslan av penna och papper med det digitala. Det du skriver för hand blir något som lever vidare.

Filmen går igenom nio områden, med samma penna i alla: bild till bläck, konst, skola, bygg, kalender, beredskap, karta, konsult och Sigurd.

Sju av dem finns nu. Beredskap och Sigurd är på väg. 3D-bilderna är illustrationer. Sidorna på plattan är rminks egna.

Vad vill du se mer av? Skriv gärna en kommentar.

Prova: https://rmink.hegwaldr.eu
Skola: https://rmink.hegwaldr.eu/skola
Bygg: https://rmink.hegwaldr.eu/bygg

KAPITEL
""",
        "efter": "Kartdata © OpenStreetMap-bidragsgivare, https://www.openstreetmap.org/copyright\n\n",
        "taggar": "rmink, reMarkable, reMarkable 2, handskrift, digitalt bläck, penna och papper, läxa, handritning, kalender, Hegwaldr",
        "kategori": "Vetenskap och teknik",
        "lista": "rmink: börja här",
    },
    "laxan": {
        "uppe": "https://youtu.be/4oiTZ0pmM7E och https://youtube.com/shorts/t8GDcHAnK0Q",
        "mapp": "2 Läxan",
        "voice": "laxa-video",
        "filmer": [("rmink-laxa-sv-16x9-tommy2.mp4", "Film"), ("rmink-laxa-sv-9x16-tommy2.mp4", "Short")],
        "titel": "Läxan på plattan: skriv för hand, få den rättad | rmink för skola",
        "short": "Läxan på plattan: skriv för hand, få den rättad",
        "text": """Tisdag kväll, läxa i matte. Pappa ber Claude om en läxa och den landar på plattan. Alva svarar med pennan, precis som på papper. Claude läser handstilen, rättar varje svar och lägger in facit på ett eget lager.

En fråga blir fel. Alva tänder facit, ser hur det var tänkt och rättar själv.

Så gör du en egen: https://rmink.hegwaldr.eu/skola
Prova rmink: https://rmink.hegwaldr.eu

""",
        "efter": "Alva och läxan är påhittade exempel.\n\n",
        "taggar": "rmink, reMarkable, läxa, matte, årskurs 3, multiplikation, division, arbetsbok, handskrift, rätta läxor, Claude, Hegwaldr",
        "kategori": "Utbildning",
        "lista": "rmink för skola",
    },
    "garaget": {
        "uppe": "https://youtu.be/lOrwvJ_RAd8",
        "mapp": "3 Garaget",
        "voice": "garage-video",
        "filmer": [("rmink-garage-sv-16x9-tommy2.mp4", "Film")],
        "titel": "Hur tjock ska bottenplattan vara? Från handritning till ritning | rmink för bygg",
        "text": """Ett garage på sex gånger fyra och en halv meter, ritat för hand, med en fråga på sidan: hur tjock ska bottenplattan vara?

Tillbaka kommer en digital ritning och fyra alternativ, A till D, med lager, tjocklek, U-värde, vikt och kostnad. Svaret skrivs med pennan, och nästa revision ritas efter det.

Så gör du: https://rmink.hegwaldr.eu/bygg
Prova rmink: https://rmink.hegwaldr.eu

""",
        "efter": "Garaget är ett exempel och värdena är uppskattningar. Konstruktören bestämmer tjocklek och armering.\n\n",
        "taggar": "rmink, reMarkable, garage, bottenplatta, platta på mark, ritning, handritning, bygga garage, U-värde, isolering, Claude, Hegwaldr",
        "kategori": "Vetenskap och teknik",
        "lista": "rmink för bygg",
    },
    "bastun": {
        "uppe": "https://youtu.be/RxGS5fWgRUU",
        "mapp": "4 Bastun",
        "voice": "bastu-video",
        "filmer": [("rmink-bastu-sv-16x9-tommy2.mp4", "Film")],
        "titel": "Bastun: från handritning till möte med snickaren | rmink för bygg",
        "text": """Lördag på landet. Stefan ritar en bastu för hand: väggar, dörrar, kamin, lava och två mått. Claude ritar den digitalt och ställer två frågor om det som saknas. Stefan svarar med pennan på samma sida.

Två veckor senare kommer snickaren förbi och ser att bastudörren ska öppna utåt. En ring och ett ord på plattan räcker, och nästa revision ritas mitt i mötet.

Så gör du: https://rmink.hegwaldr.eu/bygg
Prova rmink: https://rmink.hegwaldr.eu

""",
        "efter": "Stefan, snickaren och bastun är påhittade exempel. Fråga kommunen om vad som gäller för din tomt och för en ny eldstad.\n\n",
        "taggar": "rmink, reMarkable, bastu, bygga bastu, vedkamin, ritning, handritning, snickare, stuga, Claude, Hegwaldr",
        "kategori": "Vetenskap och teknik",
        "lista": "rmink för bygg",
    },
    "kalendern": {
        "uppe": "https://youtu.be/1woZWR9oLNY och https://youtube.com/shorts/aQcn3H8IByo",
        "mapp": "5 Kalendern",
        "voice": "kalender-video",
        "filmer": [("rmink-kalender-sv-16x9-tommy2.mp4", "Film"), ("rmink-kalender-sv-9x16-tommy2.mp4", "Short")],
        "titel": "Planera veckan för hand, tillsammans med Google Kalender | rmink för kalender",
        "short": "Planera veckan för hand, tillsammans med Google Kalender",
        "text": """Söndag kväll, och veckan ska planeras. Kalendern ligger på plattan, och du bokar med pennan: skriv på timraden, dra ett streck för längden eller skriv klockslagen. Ett frågetecken gör bokningen preliminär.

Läs av plattan från mobilen. Claude läser handstilen, du rättar det som blev fel, och nästa varv kommer tillbaka med bläcket som bokningar bredvid mötena från Google Kalender. Kryssa för det som är klart, och be Claude lägga in det nya i Google Kalender.

Prova rmink: https://rmink.hegwaldr.eu

""",
        "efter": "Personerna och mötena är påhittade exempel. Du behöver din egen Claude, och kopplingen till Google Kalender för att lägga in bokningar där. Google Kalender är ett varumärke som tillhör Google LLC.\n\n",
        "taggar": "rmink, reMarkable, kalender, planering, veckoplanering, Google Kalender, digital kalender, handskrift, Claude, Hegwaldr",
        "kategori": "Vetenskap och teknik",
        "lista": "rmink för kalender",
    },
    "skolan": {
        "uppe": "https://youtu.be/YrJFrJv09ig",
        "mapp": "6 Skolan",
        "voice": "school-video",
        "filmer": [("rmink-skola-sv-16x9-tommy2.mp4", "Film")],
        "titel": "Arbetsböcker på reMarkable: eleven skriver, rmink rättar | rmink för skola",
        "text": """Matte, svenska och engelska för årskurs 1 till 9, som arbetsböcker på plattan. Välj ämne, moment och årskurs. Claude skriver uppgifterna, och eleven svarar med pennan: ett kryss, flera kryss eller ett skrivet svar.

Varje svar rättas mot facit. Resultatet samlas sist, en kort kommentar förklarar det som blev fel, och facit ligger i ett eget lager som går att tända.

Så gör du en egen: https://rmink.hegwaldr.eu/skola
Prova rmink: https://rmink.hegwaldr.eu

""",
        "efter": "Uppgifterna och svaren är exempel. Du behöver din egen Claude för att göra och rätta arbetsböcker.\n\n",
        "taggar": "rmink, reMarkable, arbetsbok, matte, svenska, engelska, rättstavning, rätta prov, facit, handskrift, Claude, Hegwaldr",
        "kategori": "Utbildning",
        "lista": "rmink för skola",
    },
    "arbetsboken": {
        "uppe": "https://youtu.be/YBIZBGoliX8",
        "mapp": "7 En riktig arbetsbok",
        "voice": "real-video",
        "filmer": [("rmink-skola-real-sv-16x9-tommy2.mp4", "Film")],
        "titel": "En riktig arbetsbok i matte på reMarkable, rättad av rmink | rmink för skola",
        "text": """Plus och minus, på en riktig platta. Sidorna i filmen kommer från en arbetsbok som har besvarats med pennan och rättats av rmink.

Du ser mappen på plattan, svaren för hand, den rättade revisionen, facit i sitt eget lager och resultatsidan med poäng för varje fråga.

Så gör du en egen: https://rmink.hegwaldr.eu/skola
Prova rmink: https://rmink.hegwaldr.eu

""",
        "efter": "Bara de första frågorna är besvarade, därför är poängen låg. Du behöver din egen Claude för att göra och rätta arbetsböcker.\n\n",
        "taggar": "rmink, reMarkable, arbetsbok, matte, plus och minus, tiokamrater, rätta läxor, facit, handskrift, Claude, Hegwaldr",
        "kategori": "Utbildning",
        "lista": "rmink för skola",
    },
    "bygg": {
        "uppe": "https://youtu.be/i5UUutU1agE",
        "mapp": "8 Garaget varv för varv",
        "voice": "bygg-video",
        "filmer": [("rmink-bygg-real-sv-16x9-tommy2.mp4", "Film")],
        "titel": "Ett garage från handritning till revision 8 | rmink för bygg",
        "text": """Ett garage på sex gånger fyra och en halv meter, varv för varv. Sidorna kommer från en riktig platta.

rmink ritar digitalt, sätter ut mått och ställer frågor. Bottenplattan får fyra alternativ, och svaren skrivs för hand på raderna. Varje varv blir en ny revision, och de äldre ligger kvar.

Så gör du: https://rmink.hegwaldr.eu/bygg
Prova rmink: https://rmink.hegwaldr.eu

""",
        "efter": "Garaget är ett exempel och värdena är uppskattningar. Konstruktören bestämmer tjocklek och armering, och kommunen vad som gäller för din tomt.\n\n",
        "taggar": "rmink, reMarkable, garage, ritning, handritning, revision, bottenplatta, nockhöjd, tomtgräns, Claude, Hegwaldr",
        "kategori": "Vetenskap och teknik",
        "lista": "rmink för bygg",
    },
    "ritning": {
        "uppe": "https://youtu.be/a-8qitBEvRA",
        "mapp": "9 Från handritning till digital ritning",
        "voice": "sketch-video",
        "filmer": [("rmink-sketch-sv-16x9-tommy2.mp4", "Film")],
        "titel": "Från handritning till digital ritning på reMarkable | rmink för bygg",
        "text": """Rita på plattan och få tillbaka en digital ritning. Markera den med pennan, så kommer nästa revision.

Filmen går igenom hela tanken med en altan som exempel: hur rmink läser strecken, hur Claude tolkar dem, granskning med ring och kryss, förslag sida vid sida, detaljer, mobilfoto av en pappersritning och delning som SVG och PDF.

Prova den interaktiva demon: https://rmink.hegwaldr.eu/ritning
Så gör du: https://rmink.hegwaldr.eu/bygg

""",
        "efter": "Altanen är ett exempel. Varianter och detaljsidor visas i filmen som koncept.\n\n",
        "taggar": "rmink, reMarkable, handritning, digital ritning, ritning, altan, bygglov, revision, granskning, SVG, PDF, DXF, Claude, Hegwaldr",
        "kategori": "Vetenskap och teknik",
        "lista": "rmink för bygg",
    },
    "bastun-ops": {
        "uppe": "https://youtu.be/lXK1QyMEfyQ och https://youtube.com/shorts/AYQUWa71yYA",
        "mapp": "10 Bastun till Open PDF Studio",
        "voice": "bastu-ops-video",
        "filmer": [("rmink-bastu-ops-sv-16x9-tommy2.mp4", "Film"), ("rmink-bastu-ops-sv-9x16-tommy2.mp4", "Short")],
        "titel": "Från handritad bastu till PDF i skala, öppnad i Open PDF Studio | rmink för bygg",
        "short": "Från handritad bastu till PDF i skala",
        "text": """En bastu på tre gånger två meter, ritad för hand på plattan med lavor, aggregat, lampa och glasdörr. Claude ritar den digitalt och ställer fyra frågor, och svaren skrivs med pennan.

När ritningen är klar blir den en PDF på A3 i skala 1:20. I Open PDF Studio går lagren att släcka ett i taget, och skalan följer med, så att det går att mäta direkt i ritningen.

Så gör du: https://rmink.hegwaldr.eu/bygg
Prova rmink: https://rmink.hegwaldr.eu

""",
        "efter": "Open PDF Studio är fri programvara från OpenAEC. rmink är ett fristående projekt. Fråga kommunen om vad som gäller för din tomt.\n\n",
        "taggar": "rmink, reMarkable, bastu, bygga bastu, ritning, handritning, PDF, Open PDF Studio, skala, lager, mäta i PDF, Claude, Hegwaldr",
        "kategori": "Vetenskap och teknik",
        "lista": "rmink för bygg",
    },
    "ops": {
        "uppe": "https://youtu.be/3v-x3Ck5h70 och https://youtube.com/shorts/RFvfyP6DCXs",
        "mapp": "11 Ritningen på bygget",
        "voice": "ops-video",
        "filmer": [("rmink-ops-sv-16x9-tommy2.mp4", "Film"), ("rmink-ops-sv-9x16-tommy2.mp4", "Short")],
        "titel": "Ta med ritningen ut på bygget och skriv direkt på den | rmink för bygg",
        "short": "Ta med ritningen ut på bygget och skriv direkt på den",
        "text": """Ett A3-ark i skala 1:25 läggs på plattan, liggande som på papper. Tryck på en ruta för att gå närmare och skriv direkt på ritningen: ett streck längs väggen, ett kryss och en rad till den som ritar.

rmink hämtar bläcket och lägger varje streck där det skrevs, på ett eget lager i PDF:en. I Open PDF Studio blir strecket en mätning och krysset räknas som ett stycke.

Så gör du: https://rmink.hegwaldr.eu/bygg
Prova rmink: https://rmink.hegwaldr.eu

""",
        "efter": "Open PDF Studio är fri programvara från OpenAEC. rmink är ett fristående projekt. Garaget är ett exempel.\n\n",
        "taggar": "rmink, reMarkable, byggplats, ritning, A3, PDF, Open PDF Studio, mäta i PDF, mängdning, digitalt bläck, Hegwaldr",
        "kategori": "Vetenskap och teknik",
        "lista": "rmink för bygg",
    },
    "rmink": {
        "uppe": "https://youtu.be/K7IzX8DRH5I och https://youtube.com/shorts/OaV1gQinPWI",
        "mapp": "12 rmink i korthet",
        "voice": "promo-video",
        "filmer": [("rmink-promo-sv-16x9-tommy2.mp4", "Film"), ("rmink-promo-sv-9x16-tommy2.mp4", "Short")],
        "titel": "Gör dina papperslappar till riktigt bläck på reMarkable | rmink i korthet",
        "short": "Gör dina papperslappar till riktigt bläck på reMarkable",
        "text": """Fota en handskriven lapp och få den som riktiga pennstreck på plattan. Inte en bild bakom anteckningarna, utan streck som går att sudda och flytta.

Släpp in ett foto i webbappen, välj platta och ladda ner, eller skicka direkt via reMarkable Cloud. Porträtt, ritningar och logotyper fungerar också, med flera stilar för skuggorna.

Prova gratis: https://rmink.hegwaldr.eu

""",
        "efter": "",
        "taggar": "rmink, reMarkable, reMarkable 2, Paper Pro, handskrift, digitalt bläck, foto till anteckning, porträtt, logotyp, Claude, Hegwaldr",
        "kategori": "Vetenskap och teknik",
        "lista": "rmink: börja här",
    },
    "hegwaldr": {
        "mapp": "13 Hegwaldr",
        "uppe": "https://youtu.be/1tNn1d5D48Y",
        "voice": "hegwaldr-video",
        "filmer": [("hegwaldr-film-sv-16x9-tommy2.mp4", "Film")],
        "titel": "Hegwaldr: stenhuggaren och vikingen, då och nu",
        "text": """Namnet Hegwaldr står i runor på en medeltida dopfunt på Gotland.

Stenhuggaren ristar en runsten och hugger en dopfunt ur ett block av sandsten. Vikingen tränar med yxa och sköld. Den ena lever i fred, den andra i krig.

Dagens Hegwaldr har nya verktyg. Dopfunten ritas för hand på en reMarkable och blir en 3D-modell på ett talat kommando. En överenskommelse ändras med rösten och skrivs under med pennan. Pennan och rösten ger orden kraft.

Mer om det vi gör: https://rmink.hegwaldr.eu

KAPITEL
0:00 Stenhuggaren
0:24 Dopfunten
0:39 I dag: från handritning till 3D
0:51 Vikingen
1:05 I dag: pennan och rösten
1:20 Två män

""",
        "efter": "Runorna med namnet finns på dopfunten i Etelhems kyrka. Dopfunten i Stånga kyrka tillskrivs samma mästare. Filmen är en fri tolkning: figurerna, runstenen och hur arbetet gick till är vår egen skildring. Scenerna från i dag är animerade och visar en idé. Att styra med rösten och få en 3D-modell finns inte i rmink än.\n\n",
        "taggar": "Hegwaldr, Hegvald, dopfunt, Stånga kyrka, Etelhem, Gotland, runor, runsten, stenhuggare, viking, medeltid, 3D-animation, reMarkable, 3D-modell, röststyrning",
        "kategori": "Vetenskap och teknik",
        "lista": "Hegwaldr",
        "fot": "Hegwaldr. Gjort för hand. Kvar i generationer.",
    },
    "kartan": {
        "mapp": "14 Kartan",
        "uppe": "https://youtube.com/shorts/oam0q0uTl94",
        "voice": "karta-video",
        "filmer": [("rmink-karta-sv-9x16-tommy2.mp4", "Short")],
        "titel": "Vattnet är slut: märk ut behovet på kartan och få svar | rmink karta",
        "short": "Vattnet är slut: märk ut behovet på kartan och få svar | rmink karta",
        "text": """Vattnet är slut i hela trappuppgången. Maria tar fram kartan över Kungsholmen på plattan, ritar en ruta på Kungsholmsgatan och skriver V1 och tre utropstecken bredvid. rmink läser vad som är ritat och var, och svaret kommer som ett ärende: behovet med adress, närmaste mat och vatten och vägen till två skyddsrum.

Kartan själv ändras aldrig. Varje fråga blir ett eget ärende.

Så gör du en egen karta: https://github.com/thagvall/rmink/blob/main/docs/karta.md
Mer om rmink: https://rmink.hegwaldr.eu

""",
        "efter": """Maria och huset är påhittade. Kartan, adresserna och avstånden är rminks egna svar. Skyddsrum är låsta i fredstid, och registret kan avvika från verkligheten. Vid en verklig kris: följ myndigheternas information på krisinformation.se.

Kartdata © OpenStreetMap-bidragsgivare, https://www.openstreetmap.org/copyright
Skyddsrum: Myndigheten för civilt försvar.

""",
        "taggar": "rmink, reMarkable, reMarkable 2, karta, beredskap, skyddsrum, Kungsholmen, OpenStreetMap, digitalt bläck, Hegwaldr",
        "kategori": "Vetenskap och teknik",
        "lista": "rmink: börja här",
    },
    "bastun-3d": {
        "uppe": "https://youtu.be/IzOQPTsYRSY",
        "mapp": "15 Bastun i 3D",
        "voice": "bastu-3d-video",
        "filmer": [("rmink-bastu-3d-sv-16x9-tommy2.mp4", "Film")],
        "titel": "Bastun i 3D: från handritning till modell, med svar på vägen | rmink för bygg",
        "text": """En bastu på tre gånger två meter, ritad för hand på plattan med två mått och en lista. rmink gör en digital ritning av den, och Claude frågar om det som är oklart: hur brett är fönstret, hur bred är glasdörren, och är måtten invändiga?

Svaren skrivs med pennan. Sedan kommer en fråga till: hur är väggen uppbyggd? Fyra alternativ, A till D, med skikt och tjocklek. En bokstav på plattan räcker.

När inga frågor är kvar blir ritningen en 3D-modell. Gå runt bastun, välj delarna i ett träd och ta isär väggen skikt för skikt.

Handritning till digital ritning finns nu. 3D är på väg.

Så gör du: https://rmink.hegwaldr.eu/bygg
Prova rmink: https://rmink.hegwaldr.eu

""",
        "efter": "Svaren i filmen är exempel, och väggarna är typexempel, inget byggunderlag. Låt någon kunnig granska stomme, fukt och brandskydd, och följ aggregatets anvisning. Trädet och 3D-vyn är filmens egna bilder av modellen.\n\n",
        "taggar": "rmink, reMarkable, bastu, bygga bastu, handritning, ritning, 3D-modell, väggens uppbyggnad, isolering, bastufolie, Claude, Hegwaldr",
        "kategori": "Vetenskap och teknik",
        "lista": "rmink för bygg",
    },
}

# The long film's chapters: the scene in timeline.json that each one begins with
KAPITEL = [("card", "Penna och papper möter det digitala"), ("in-ink", "Bild till bläck"), ("in-konst", "Konst"), ("in-skola", "Skola"),
           ("in-bygg", "Bygg"), ("in-kalender", "Kalender"), ("in-beredskap", "Beredskap"), ("in-karta", "Karta"),
           ("in-konsult", "Konsult"), ("in-sigurd", "Sigurd"), ("final", "Allt med en penna")]  # fmt: skip

VAL = [
    ("Publik", "Nej, inte gjord för barn. Läxan visar ett barn men riktar sig till föräldrar och lärare."),
    ("Ändrat innehåll / AI", "Nej. Filmerna är tydligt tecknade eller animerade, och rösten är din egen."),
    ("Betald marknadsföring", "Nej."),
    ("Språk", "Svenska, både för filmen och för titel och beskrivning."),
    ("Synlighet", "Olistad först. Titta igenom den och ändra sedan till Offentlig."),
]
