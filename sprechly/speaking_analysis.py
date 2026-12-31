"""Evaluates freely spoken German with word lists only: it compares words and does not understand the content."""
import re
from collections import Counter, defaultdict

from sprechly.speech_compare import plain_spelling

# A stretch this long without any word of the topic is worth a second look.
OFF_TOPIC_SECONDS = 45
OFF_TOPIC_WORDS = 40
# With only a word or two to look for, silence about them means nothing.
FEWEST_TOPIC_WORDS = 3
# The words of a point have to come up close together.
POINT_WINDOW_WORDS = 30
SHORT_ANSWER_WORDS = 10
REPEATED_WORDS = 8
# The opening and the closing have to stand at the edges of a talk.
EDGE_SHARE = 0.25
EDGE_WORDS = 40

_FUNCTION_WORDS = set("""
aber ab alle allem allen aller alles als am an ander andere anderem anderen anderer anderes auch auf aus ausser
bei beide beiden beim bevor bin bis bist da dabei dadurch dafür dagegen daher damit danach daneben daran darauf
daraus darin darüber darum darunter das dass davon davor dazu dein deine deinem deinen deiner dem den denen denn der
deren des deshalb dessen deswegen die dies diese diesem diesen dieser dieses dir dich doch dort du durch dürfen darf
durfte ein eine einem einen einer eines einige einigen einiger einiges er es etwas euch euer eure für gegen gewesen
habe haben hat hatte hatten hier hin hinter ich ihm ihn ihnen ihr ihre ihrem ihren ihrer ihres im immer in indem ins
ist jede jedem jeden jeder jedes jemand jene jenem jenen jener jetzt kann kannst kein keine keinem keinen keiner
können könnte könnten machen macht man manche manchem manchen mancher manchmal mehr mein meine meinem meinen meiner
meines mich mir mit möchte möchten müssen muss musste nach nachdem neben nicht nichts nie niemand noch nun nur ob
obwohl oder ohne schon sei sein seine seinem seinen seiner seines seit selber selbst sich sie sind so sobald solche
solchem solchen solcher soll sollen sollte sollten sondern sonst sowie sowohl trotzdem über um und uns unser unsere
unserem unseren unserer unter viel viele vielen vieler vom von vor während wann war waren warum was weder weg wegen
weil weiter welche welchem welchen welcher welches wem wen wenig wenige wenn wer werde werden wie wieder will wir
wird wo wobei wohin wollen wollte worden wurde wurden würde würden zu zum zur zwar zwischen
""".split())
# Little words that say nothing about the topic but are worth hearing about when they pile up.
_FILLERS = set("""
äh ähm also bisschen dann danach eben echt eigentlich einfach einmal ganz gar genau gern gerne gut halt heute irgendwie
ja ziemlich mal natürlich nämlich oft okay quasi richtig sagen sehr sozusagen super toll überhaupt vielleicht voll
wahrscheinlich wichtig wirklich zuerst
""".split())
# Verbs and nouns that fit any topic, so they do not show that a talk stayed with its own.
_GENERAL_WORDS = _FUNCTION_WORDS | _FILLERS | set("""
beispiel finde finden gibt geben geht gehen komme kommen kommt leute mag machen meinung mensch menschen möglichkeit
möglichkeiten nachteil nachteile person personen sache sachen sage sehen sieht tag tage thema viele vorteil vorteile
vortrag wissen zeit
""".split()) | {
    adjective + ending
    for adjective in "ander besser best eigen ganz gross gut klein kurz lang neu schlecht schön toll wichtig".split()
    for ending in ("", "e", "em", "en", "er", "es")
}

_COMPARATIVES_NOT = "immer|aber|oder|wieder|einer|keiner|jeder|dieser|unser|leider|sicher|nur|ausser|über|unter"
_TALK_PARTS = (
    ("introduction", "start", "In meinem Vortrag geht es um …", (
        r"(mein|das|unser) thema (ist|heute|lautet|heisst)", r"thema (meines|meiner|dieses|von meinem)",
        r"in (meinem|diesem|meiner) (vortrag|präsentation)", r"mein vortrag",
        r"ich (möchte|will|werde|würde)( \w+){0,8} (sprechen|reden|erzählen|berichten|vorstellen|zeigen|erklären)",
        r"(heute|jetzt) (spreche|rede|erzähle|möchte|geht)", r"ich (spreche|rede|erzähle|berichte)( \w+){0,3} (über|von)",
        r"geht es( \w+)? um", r"es geht( \w+)? um", r"zu beginn", r"am anfang", r"ich beginne mit",
    )),
    ("options", "any", "Es gibt mehrere Möglichkeiten. Erstens …", (
        r"(verschiedene|mehrere|viele|zwei|drei|vier|einige|andere|unterschiedliche)n? "
        r"(möglichkeit|art|weg|lösung|variant|option|form|alternativ|method|idee)\w*",
        r"es gibt( \w+)? (verschiedene|mehrere|viele|einige|unterschiedliche|zwei|drei)",
        r"(eine|die) (andere|weitere|zweite|dritte|erste|nächste) (möglichkeit|variante|option|lösung|alternative|art|form|idee)",
        r"eine möglichkeit", r"entweder( \w+){1,15} oder", r"zum einen", r"erstens", r"zweitens",
        r"man (kann|könnte) (auch|aber auch|stattdessen)", r"alternativ\w*",
    )),
    ("advantage", "any", "Ein grosser Vorteil ist, dass …", (
        r"\w*vorteil\w*", r"positiv\w*", r"sprech?en dafür", r"spricht (dafür|für)", r"pluspunkt\w*", r"das gute (daran|ist)",
        r"praktisch\w*", r"profitier\w*", r"(gut|schön|toll|super) (ist|daran|finde ich)", r"es lohnt sich",
    )),
    ("disadvantage", "any", "Ein Nachteil ist, dass …", (
        r"\w*nachteil\w*", r"negativ\w*", r"sprech?en dagegen", r"spricht (dagegen|gegen)", r"minuspunkt\w*",
        r"das schlechte (daran|ist)", r"problem\w*", r"schwierig\w*", r"der haken", r"(schlecht|schade) (ist|daran|finde ich)",
    )),
    ("comparison", "any", "Im Vergleich dazu ist …", (
        r"im vergleich", r"verglichen mit", r"vergleich\w*", r"im gegensatz", r"im unterschied", r"unterschied\w*",
        rf"(?!(?:{_COMPARATIVES_NOT}) )\w{{3,}}er als", r"mehr als", r"weniger als", r"(genauso|ebenso|so) \w+ wie",
        r"hingegen", r"einerseits", r"andererseits", r"auf der (einen|anderen) seite", r"ähnlich wie",
    )),
    ("example", "any", "Zum Beispiel habe ich …", (
        r"(zum |ein |mein )?beispiel\w*", r"beispielsweise", r"ich kenne( \w+){0,3}",
        r"(freund|freundin|bekannte|bekannter|kollege|kollegin|nachbar|nachbarin) von mir",
        r"meine?n?r? (freund|freundin|kollege|kollegin|nachbar|nachbarin|bruder|schwester|mutter|vater|familie)",
        r"in meine[mr] (heimat|heimatland|stadt|land|dorf|familie|firma|beruf|leben)", r"bei (mir|uns)( zu hause)?",
        r"letzte[ns]? (jahr|woche|monat|sommer|winter)", r"(aus|nach) meiner erfahrung", r"meine erfahrung\w*",
        r"ich habe( \w+)? (selbst|selber|einmal|schon oft)",
    )),
    ("opinion", "any", "Meiner Meinung nach …", (
        r"meiner (meinung|ansicht|auffassung) nach", r"nach meiner (meinung|ansicht)", r"aus meiner sicht", r"meine meinung",
        r"ich (finde|meine|denke|glaube|persönlich|bevorzuge|empfehle)", r"(finde|denke|glaube) ich",
        r"ich bin( \w+)? (der meinung|der ansicht|überzeugt|dafür|dagegen)", r"für mich (ist|sind|persönlich|bedeutet)",
        r"ich halte( \w+){1,6} für", r"ich würde( mich)?( \w+)? (entscheiden|empfehlen|sagen|lieber)",
    )),
    ("conclusion", "end", "Zusammenfassend kann man sagen, dass …", (
        r"zum (schluss|abschluss|ende)", r"am (schluss|ende)", r"abschliessend", r"zusammenfassend", r"zusammengefasst",
        r"fasse( \w+){0,3} zusammen", r"insgesamt", r"alles in allem", r"kurz gesagt", r"(mein )?fazit", r"schliesslich",
        r"(vielen|herzlichen) dank", r"danke für\w*", r"(haben sie|gibt es)( \w+)? fragen",
    )),
)
_TALK_PATTERNS = {name: patterns for name, _place, _example, patterns in _TALK_PARTS}
_DISCUSSION_PARTS = (
    ("opinion", "any", "Ich finde, dass …", _TALK_PATTERNS["opinion"]),
    ("reason", "any", "Ich denke so, weil …", (
        r"weil", r"denn", r"deshalb", r"deswegen", r"darum", r"der grund\w*", r"aus diesem grund", r"nämlich", r"daher",
    )),
    ("agreement", "any", "Da haben Sie recht, und …", (
        r"(da|damit) (haben sie|hast du)( \w+)? recht", r"das stimmt", r"das ist richtig", r"ich stimme( \w+){0,4} zu",
        r"(ich bin )?einverstanden", r"das sehe ich( \w+)? (auch|genauso) so", r"das sehe ich genauso", r"ein gut\w+ (punkt|argument|idee)",
        r"ich verstehe", r"das kann ich( \w+)? verstehen",
    )),
    ("disagreement", "any", "Das sehe ich anders, denn …", (
        r"das sehe ich( \w+)? anders", r"ich bin( \w+)? anderer meinung", r"(ich bin|damit bin ich)( \w+)? nicht einverstanden",
        r"das stimmt( \w+)? nicht", r"das glaube ich nicht", r"(ja|gut|stimmt|recht|richtig|verstehe) aber", r"aber",
        r"trotzdem", r"im gegenteil", r"ich bezweifle",
    )),
    ("example", "any", "Zum Beispiel habe ich …", _TALK_PATTERNS["example"]),
    ("conclusion", "end", "Zusammenfassend bin ich dafür, weil …", (
        r"ich bin( \w+){0,2} (dafür|dagegen)", r"zusammenfassend", r"zusammengefasst", r"fasse( \w+){0,3} zusammen",
        r"insgesamt", r"alles in allem", r"zum schluss", r"am ende", r"(mein )?fazit", r"kurz gesagt",
        r"(deshalb|darum|also)( \w+)? bin ich",
    )),
)
_PARTS = {
    mode: [(name, place, example, re.compile(r"\b(?:" + "|".join(patterns) + r")\b"))
           for name, place, example, patterns in parts]
    for mode, parts in (("talk", _TALK_PARTS), ("discussion", _DISCUSSION_PARTS))
}

_UMLAUTS = str.maketrans("äöü", "aou")
_ENDING = re.compile(r"(?:ern|em|er|en|es|st|e|n|s|t)$")


def stem(word):
    """A rough word stem, the same for "Brot" and "Brote" or "backen" and "gebacken"."""
    word = re.sub(r"[^a-z0-9]", "", plain_spelling(word).translate(_UMLAUTS))
    if len(word) > 6 and re.match(r"ge.*(?:t|en)$", word):
        word = word[2:]
    while len(word) > 4 and (shorter := _ENDING.sub("", word)) != word and len(shorter) > 2:
        word = shorter
    return word


def related(first, second):
    """Whether two stems belong together, also as parts of a compound: "Brot" and "Brotteig"."""
    if first == second:
        return True
    short, long = sorted((first, second), key=len)
    # A longer rest keeps short words apart: "Zeit" and "Zeitung", "Auto" and "Autor".
    rest = 3 if len(short) > 4 else 4
    return len(short) >= 4 and len(long) - len(short) >= rest and (long.startswith(short) or long.endswith(short))


def _plain(word):
    return re.sub(r"[^\wäöü]", "", plain_spelling(word))


def _content_stems(text):
    parts = re.findall(r"[^\W_]+", plain_spelling(text))
    return list(dict.fromkeys(stem(part) for part in parts if part not in _GENERAL_WORDS and len(part) > 2))


def sentences(words):
    """Group the words into sentences, and at long pauses when recognition set no full stop."""
    groups = []
    for index, word in enumerate(words):
        previous = words[index - 1] if index else None
        ended = previous and (
            (re.search(r"[.!?]$", previous["word"]) and not re.fullmatch(r"(?:\w|\d+|bzw|usw|ca|dr|nr)\.", previous["word"].lower()))
            or word["start"] - previous["end"] > 1.5
        )
        if not groups or ended:
            groups.append([])
        groups[-1].append(word)
    return [{
        "text": " ".join(word["word"] for word in group), "start": group[0]["start"], "end": group[-1]["end"],
    } for group in groups]


def structure(words, mode):
    plain = [_plain(word["word"]) for word in words]
    # Where each word begins in the joined text, to find the time of a match again.
    starts, position = [], 0
    for word in plain:
        starts.append(position)
        position += len(word) + 1
    text = " ".join(plain)
    edge = max(EDGE_WORDS, round(len(plain) * EDGE_SHARE))
    first_end = starts[edge] if edge < len(starts) else len(text)
    last_start = starts[-edge] if edge < len(starts) else 0
    parts = []
    for name, place, example, pattern in _PARTS[mode]:
        match = pattern.search(text, last_start if place == "end" else 0, first_end if place == "start" else len(text))
        part = {"part": name, "found": bool(match)}
        if match:
            first = next(index for index in range(len(starts) - 1, -1, -1) if starts[index] <= match.start())
            last = next(index for index in range(len(starts) - 1, -1, -1) if starts[index] < match.end())
            part["phrase"] = " ".join(word["word"] for word in words[first:last + 1]).strip(".,;:!?")
            part["start"] = words[first]["start"]
        else:
            part["example"] = example
        parts.append(part)
    return parts


def points_mentioned(words, points, title):
    stems = [stem(word["word"]) for word in words]
    topic = _content_stems(title)
    results = []
    for point in points:
        wanted = _content_stems(point)
        # Words of the title come up all the time and prove nothing about a point.
        wanted = [wish for wish in wanted if wish not in topic] or wanted
        hits = [(index, wish) for index, word_stem in enumerate(stems) for wish in wanted if related(wish, word_stem)]
        best = []
        for first, (start, _wish) in enumerate(hits):
            near = {}
            for index, wish in hits[first:]:
                if index - start >= POINT_WINDOW_WORDS:
                    break
                near.setdefault(wish, index)
            if len(near) > len(best):
                best = sorted(near.values())
        results.append({
            "text": point, "found": bool(best) and len(best) * 2 >= len(wanted),
            "words": [words[index]["word"].strip(".,;:!?") for index in best],
            "start": words[best[0]]["start"] if best else None,
        })
    return results


def _whole_sentences(words):
    """Without the rest of a sentence at both ends, unless recognition set hardly any full stops."""
    ends = [index + 1 for index, word in enumerate(words) if re.search(r"[.!?]$", word["word"])]
    first, last = (ends[0], ends[-1]) if ends else (0, len(words))
    return words[first:last] if last - first >= len(words) / 2 else words


def topic_course(words, title, points, seconds):
    """When words of the topic came up, and the long stretches without any."""
    wanted = _content_stems(" ".join([title, *points]))
    if len(wanted) < FEWEST_TOPIC_WORDS or not words:
        return {"checked": False, "hits": [], "gaps": []}
    hits = [index for index, word in enumerate(words)
            if _plain(word["word"]) not in _GENERAL_WORDS
            and any(related(wish, stem(word["word"])) for wish in wanted)]
    gaps = []
    for before, after in zip([-1, *hits], [*hits, len(words)]):
        inside = words[before + 1:after]
        start = words[before]["end"] if before >= 0 else 0
        end = words[after]["start"] if after < len(words) else seconds
        if len(inside) >= OFF_TOPIC_WORDS and end - start >= OFF_TOPIC_SECONDS:
            inside = _whole_sentences(inside)
            gaps.append({
                "start": round(inside[0]["start"], 1), "end": round(inside[-1]["end"], 1),
                "text": " ".join(word["word"] for word in inside),
            })
    return {"checked": True, "hits": [round(words[index]["start"], 1) for index in hits], "gaps": gaps}


def repeated_words(words, topic_text):
    topic = _content_stems(topic_text)
    counts, spellings = Counter(), defaultdict(Counter)
    for word in words:
        plain = _plain(word["word"])
        if len(plain) < 2 or plain in _FUNCTION_WORDS or plain.isdigit():
            continue
        word_stem = plain if plain in _FILLERS else stem(plain)
        if any(related(wish, word_stem) for wish in topic):
            continue
        counts[word_stem] += 1
        spellings[word_stem][word["word"].strip(".,;:!?«»„“\"()")] += 1
    least = max(4, round(len(words) / 100))
    return [{
        "word": word_stem if word_stem in _FILLERS else _usual_spelling(spellings[word_stem]), "count": count,
    } for word_stem, count in counts.most_common(REPEATED_WORDS) if count >= least]


def _usual_spelling(spellings):
    # Without the capital letter of a sentence start, when the word is written both ways.
    usual = spellings.most_common(1)[0][0]
    return usual.lower() if spellings[usual.lower()] else usual


def answers(words, turns, seconds):
    """What was said after each question or argument of a discussion."""
    results = []
    for index, turn in enumerate(turns):
        end = turns[index + 1]["start"] if index + 1 < len(turns) else seconds
        own = [word for word in words if turn["start"] <= (word["start"] + word["end"]) / 2 < end
               or index + 1 == len(turns) and word["start"] >= end]
        results.append({
            "prompt": turn["prompt"], "start": turn["start"], "words": len(own), "sentences": sentences(own),
            "short": len(own) < SHORT_ANSWER_WORDS,
        })
    return results


def evaluate(recording):
    words = recording["words"]
    seconds = recording["duration_seconds"]
    mode, title, points = recording["mode"], recording["title"], recording["points"]
    return {
        "duration_seconds": seconds,
        "word_count": len(words),
        "words_per_minute": round(len(words) * 60 / seconds) if seconds else 0,
        "repeated": repeated_words(words, " ".join([title, *points])),
        "structure": structure(words, mode) if words else [],
        "points": points_mentioned(words, points, title) if mode == "talk" else [],
        "topic": topic_course(words, title, points, seconds),
        "answers": answers(words, recording["turns"], seconds) if mode == "discussion" else [],
        "sentences": sentences(words),
    }


def feedback_prompt(recording):
    talk = recording["mode"] == "talk"
    spoken = "\n\n".join(
        [f"Gegenseite: {answer['prompt']}\nIch: {' '.join(sentence['text'] for sentence in answer['sentences']) or '(keine Antwort)'}"
         for answer in answers(recording["words"], recording["turns"], recording["duration_seconds"])]
    ) if not talk and recording["turns"] else " ".join(word["word"] for word in recording["words"])
    points = "\n".join(f"- {point}" for point in recording["points"])
    return "\n".join([
        f"Ich lerne Deutsch und habe {'einen kurzen Vortrag' if talk else 'eine Diskussion'} frei gesprochen.",
        "Eine Spracherkennung hat den Text aufgeschrieben. Sie macht manchmal Fehler, vor allem bei Satzzeichen, "
        "Endungen und Namen. Wenn etwas komisch aussieht, kann es an ihr liegen.",
        "",
        f"{'Thema' if talk else 'Frage'}: {recording['title']}",
        *([f"{'Meine Stichpunkte' if talk else 'Argumente der Gegenseite'}:", points] if points else []),
        "",
        "Bitte antworte in einfachem Deutsch mit kurzen Sätzen und mit diesen vier Teilen:",
        "",
        "### Grammatik",
        "Nenne höchstens sechs wichtige Fehler. Schreib jedes Mal: mein Satz, der richtige Satz und die Regel in einem Satz.",
        "",
        "### Aufbau und Thema",
        "Passt alles zum Thema? Nenne Stellen, die nicht passen. Was fehlt?" if talk else
        "Habe ich auf die Argumente geantwortet? Wo fehlt eine Begründung?",
        "",
        "### Bessere Wörter",
        "Gib mir fünf Ausdrücke, die besser oder natürlicher klingen, mit je einem Beispiel aus meinem Text.",
        "",
        "### So klingt es gut",
        "Schreib meinen Text korrigiert und natürlich auf. Behalte meine Ideen und meine Sprachstufe.",
        "",
        "Mein Text:",
        spoken,
    ])
