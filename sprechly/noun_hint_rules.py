"""Word lists for noun-gender hints: capitalized words the dictionary gets wrong.

German nouns are found by capitalization plus a dictionary lookup, but a capital
letter alone does not make a noun: sentence openings after a colon, quoted
speech, names, city adjectives, and English phrases are capitalized too, and
many of them share their spelling with a rare dictionary noun. A missing hint is
better than a wrong one, so these lists only ever hide hints.

All words are casefolded unless the name says SURFACES.
"""


def _words(text):
    return frozenset(word.casefold() for word in text.split())


def _surfaces(text):
    return frozenset(text.split())


# Never a gendered noun in practice ("Easy German", "Danke dir", "zum Greifen").
NEVER_NOUN_SURFACES = _surfaces("""
    German Germans AprilTag AprilTags Danke Greifen
""")

# Function words, interjections, and numerals. As nouns they always come with a
# determiner ("das Jetzt", "ein klares Nein", "eine rote Eins").
FUNCTION_WORD_FORMS = _words("""
    ab aber ach acht achtzehn ade ah aha all als an ans auch auf aus bald bei bin bis
    bist da dann das dass denn doch dort drei dreizehn dreißig durch eben ei eins elf
    etwas falls fast fünf fünfzehn fünfzig für gegen genau gerade gestern hallo hast
    hat hatte hi hier hin hundert ist ja jetzt juhu kann kaum leider live los
    man manche manchem manchen mancher manches mehr mit na nach neun neunzehn
    neunzig näher nein
    nicht nie noch nun nur ob oder oh ohne okay ok plus seit selbst sechs sehr
    sechzehn sechzig sieben siebzehn siebzig sind so sobald sogar soll sowieso sonst super tja top total trotz tschüs
    tschüss um und unter viel vier vierzehn vierzig vom von vor war wann warum was weder
    weil wem wen wenig wenn wer wie wieder wird wo wohin wow wäre zu zehn zum
    zur zwanzig zwei zwölf über
    abends achtzig mittags morgens nachmittags nachts vormittags
    montags dienstags mittwochs donnerstags freitags samstags sonntags
""")

# Verb forms and other words that are ordinary nouns mid-sentence, but not at the
# start of quoted speech ("Macht es Sinn?") or before their subject ("Haben Sie").
CLAUSE_OPENING_FORMS = _words("""
    achte achten antworte antworten arbeite arbeiten bitte bitten danken denke
    denken ehe esse essen fang fange fangen folge folgen frage fragen glaube glauben gucke gut
    haben halt halte heiße heißen hilfe hole hoffe höre hören kaufe kaufen können lache
    lachen laufe laufen laut lauf lebe leben lehre leide lerne lernen lese lesen
    liebe lieben macht mache nehme nutze packe pass plane rate raten rede reden
    reise reisen rufe ruf sage sagen schade schau schaue schlafe schreibe schreiben
    sehe sehen sende sitze sorge sorgen spare spiele spielen sprechen spreche starte
    stelle stellen stimme stimmt stopp suche suchen teile teilen trage treffe treffen
    trinke trinken versuche versuchen waren warte warten weg wegen weiß werde werden wette
    will wisse wissen wollen wünsche wünschen zahle zahlen zeige
""")

SUBJECT_PRONOUNS = _words("ich du er sie es wir ihr man")

# Plural cues before such a plural ("viele Reden"); numbers count too.
PLURAL_QUANTIFIER_FORMS = _words("""
    alle beide einige etliche manche mehrere solche viele wenige zahllose zahlreiche
    zwei drei vier fünf sechs sieben acht neun zehn elf zwölf zwanzig hundert tausend
""")

# Noun plurals that are far more often a nominalized infinitive ("das Malen").
INFINITIVE_LIKE_FORMS = _words("""
    abbauen abdrücken abhängen ablösen abnehmen abrufen anhängen anrufen arbeiten
    aufrufen ausgehen ausgleichen ausrufen baggern basteln besuchen beten betteln
    beweisen bewerben bleiben blicken bloggen bluten boßeln brauen bummeln buchen
    docken dolmetschen donnern drehen drucken drücken dämpfen einarbeiten
    einkaufen ekeln entscheiden erlösen feiern fesseln feuern filtern filzen fliegen
    fließen flechten foltern führen futtern föhnen gendern geizen gewinnen greifen
    gucken gurgeln haken halten hämmern handarbeiten handwerken hängen harken hauen
    haushalten heben heiraten hetzen hobeln hocken hopsen jodeln kassieren kauen
    kegeln kitzeln kleben klettern klingeln knacken knallen knobeln kotzen krabbeln
    kuscheln kämmen landen lecken leihen leiten lieben liegen loben mahlen malen malern
    melden meistern nacharbeiten nachfeiern nuckeln paddeln parken pauken pendeln
    pennen picken picknicken pilgern pinseln plauschen prügeln pudern putzen reden reiben reiten rodeln rufen rutschen räumen rülpsen sägen schalten
    schaudern schauen schaukeln scherzen schimmeln schleppen schließen schlucken
    schminken schmökern schnarchen schneidern schneiden schnippeln schnorcheln
    schnurren schreien schwingen schüleraustauschen segeln siegen sitzen skaten
    speichern spülen stapeln starten steigen stemmen stillen streichen streiten
    stricken suchen surfen tadeln tanken tanzen tauchen tauschen tratschen trommeln
    täuschen töpfern umbauen unterrichten vergleichen verleihen verstecken
    verzichten warten wechseln weinen werkeln wickeln widerrufen wirbeln wischen
    wundern würfeln zaubern zielen zucken zurufen zuspielen zweifeln
""")

# First names and other people's names. Never a hint, not even after "der" or "die":
# "der Tom kennt" is a relative clause and "die Maria" is not a plural.
PERSON_NAME_FORMS = _words("""
    alex alija amber amelie anna arno augustus barbie bartel benjamin bertram bobby
    caesar charlotte clementine cäsar daphne dirk doris ellen ema emilia
    erika franziska fritz goliath guido henning henry hermann holmes horst hugo ilse
    irene iwan jean jochen johannes karsten kate kiki klaus kora kris lars lena lore
    lotte lulu mac maren maria marianne marie milan minna molly myron nils noah taro
    thora tom tommy toni urs wolfram xanthippe zenzi
""")

# Names, places, languages, and brands whose spelling is also a noun with another
# gender or number. Only a matching determiner ("die Fulda", "das Rosa") makes
# them that noun.
NAME_LIKE_FORMS = _words("""
    angel aurora bob casanova gala jasmin kai lenz marina nacho nikolaus oscar rosa
    teddy viola

    aalen acerra ahlen altenburg angers anhalt assen bingen borken bremen ceylon
    chemnitz china colorado delaware döbeln eger fulda genua gera gronau guinea
    göttingen haltern hamm homburg ilmenau kabul kalmar kaschmir kiel konstanz krems
    leimen lenzen lunden madison malta manchester mississippi missouri namur narwa
    niger ohio oldenburg omaha orleans oxford pensa porto prag radom ravensburg reims
    riad rom samara siegen simmern steyr suriname tennessee thorn thun tibet tulln
    velden wacken wels wichita wien wuppertal ypern zschopau

    mandarin

    amazon bayer bayern penny puma real visa
""")

# Nouns that are also common surnames ("Emil Krebs", "Frau König").
SURNAME_FORMS = _words("""
    bach bauer baum beck becker berg berger bergmann braun brandt busch engel fischer
    frank franke fuchs graf grimm groß hahn haas holz horn jung jäger kaiser keller
    klein koch kohl kraus krause krebs kuhn könig köhler lang lange lorenz magyar
    maurer müller pohl richter ritter roth sauer save schmidt schneider schreiber
    schuster schwarz seidel sommer stein vogel vogt voigt wagner weber weiß winter
    wolf wutz zens ziegler zimmermann
""")
TITLE_FORMS = _words("frau fräulein herr herrn dr doktor prof professor")
ABBREVIATED_TITLE_FORMS = _words("dr prof")
FIRST_NAME_FORMS = PERSON_NAME_FORMS | _words("""
    familie

    albert alexander andrea andreas angela anja anke annette antje astrid axel barbara
    ben bernd birgit brian carl carsten christian christina christine claudia clemens
    daniel daniela david dennis dieter elke emil emma erich erik eva felix ferdinand
    florian frank friedrich georg gerd gerhard gisela günter günther hanna hannah hans
    harald hartmann heike heinrich heinz helga helmut ines ingrid jakob jan jana jens
    joachim johann johanna jonas josef judith julia julian jörg jürgen karin karl
    katharina katja katrin kerstin kevin konrad laura lea leon leonie leuthold lisa
    ludwig luisa lukas manfred manuel marc marcel marco mario mark markus martin
    martina matthias max melanie michael moritz nadja nicole nina oliver otto patrick
    paul paula peppa peter petra philipp rainer ralf richard robert rolf sabine sandra
    sara sarah sebastian silke simon sofia sophia sophie stefan stefanie steffen
    stephan susanne sven thomas thorsten tim tobias torsten ulrich ursula ute uwe
    vanessa walter werner wilhelm willy wolfgang yvonne
""")

# "Berliner Gehwege", "im Weißen Haus": adjectives when a capitalized word follows.
CITY_ADJECTIVE_FORMS = _words("""
    aachener amsterdamer athener augsburger basler berliner berner bielefelder bochumer bonner brandenburger
    bremer brüsseler dortmunder dresdner dresdener duisburger düsseldorfer erfurter
    essener frankfurter freiburger genfer hallenser hamburger hannoveraner heidelberger
    innsbrucker jenaer karlsruher kasseler kieler kärntner kölner leipziger linzer londoner
    lübecker madrider mailänder mainzer mannheimer moskauer münchner münchener münsteraner
    nürnberger osnabrücker pariser potsdamer prager regensburger römer rostocker
    salzburger schweizer straßburger stuttgarter thüringer tiroler trierer ulmer warschauer
    weimarer wiener wiesbadener würzburger zürcher zürcherer
""")
NAME_ADJECTIVE_FORMS = frozenset(
    f"{stem}{ending}"
    for stem in _words("""
        alt blau deutsch dritt einzeln erst gelb gerad groß grün gut halb heilig
        international kalt klein lang letzt modern neu oberst rot schwarz
        schön vereinigt weiß weit zentral zweit
    """)
    for ending in ("e", "em", "en", "er", "es")
)

# English (or other foreign) words that are German nouns only on their own:
# "Double Dipping", "Real Madrid", "Mickey Mouse".
FOREIGN_PHRASE_START_FORMS = _words("""
    bon call champions don double eagle el elevation foundation go green homo last mini motion real space
    summer triple
""")
FOREIGN_PHRASE_END_FORMS = _words("dust go mouse note rage speed")
FOREIGN_NEIGHBOR_WORDS = _words("""
    and are by erectus for from his how is it my not of on our sapiens that the this to with your
""")

# "die Süße" is a noun, but "der Süße" is a nominalized masculine adjective.
DER_MASCULINE_ADJECTIVE_FORMS = _words("blonde neue süße")

# After "dem", the old dative -e ("dem Pakete") is nearly always a misread plural or a
# relative clause; only set phrases still use it.
DATIVE_E_FORMS = (
    "falle", "gange", "grunde", "hause", "hofe", "jahre", "kriege", "lande", "laufe",
    "leibe", "rande", "sinne", "stande", "tage", "tode", "wege", "wohle", "zuge",
)

WEAK_DETERMINER_FORMS = _words("""
    der die das den dem des zur zum im am beim vom ins ans aufs fürs übers durchs ums
    dieser diese dieses diesen diesem jener jene jenes jenen jenem
    welcher welche welches welchen welchem jeder jede jedes jeden jedem
""")
# Adjectives after these are adverbial and never masculine ("im Großen und Ganzen").
ADVERBIAL_DATIVE_FORMS = _words("am im")
FULL_DATIVE_FORMS = _words("""
    dem diesem jenem jedem welchem einem keinem meinem deinem seinem ihrem unserem eurem
""")

# Gender-neutral spellings: "Kolleg*innen", "Praktikant:in", "Schüler/-innen".
GENDER_SUFFIX_MARKS = frozenset({"*", "_", ":", "/", "·"})
GENDER_SUFFIXES = frozenset({"in", "innen"})

# Acronyms the dictionary spells in mixed case.
ACRONYM_FORMS = _words("lkw lkws pkw pkws")
# "Jeans" is no genitive of "Jean".
NON_GENITIVE_FORMS = _words("jeans")
