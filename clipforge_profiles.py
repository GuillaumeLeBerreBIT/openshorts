"""Per-project editorial policy. Never apply preferences to the shared API process."""
import os
import re

BRIEFS = {
    "podcast": "podcast",
    "gaming": "gaming highlights with outplays, tension, surprises and reactions. Keep the setup and outcome",
    "esports": "esports analysis explaining a decision, draft, positioning or objective and its consequence",
    "education": "educational explanations with an example and a practical takeaway",
    "entertainment": "entertainment with funny setups, genuine reactions and complete punchlines",
    "custom": "highlights that match the creator's editorial instructions",
}
GAMING = ("gaming", "esports")
LAYOUTS = ("auto", "screen", "top-left", "top-right", "bottom-left", "bottom-right")
LEAGUE = (
    "League of Legends, Summoner's Rift, Baron Nashor, Elder Dragon, Rift Herald, Atakhan, "
    "Void Grubs, bot lane, mid lane, wave management, gank, jungle, teamfight, ADC, LEC, LCK, "
    "LPL, Worlds, T1, G2, Gen.G, HLE, BLG, Faker, Caps, Chovy, Zeus, Ruler, Caedrel, "
    "Azir, Orianna, Jinx, Ahri, Aatrox, K'Sante, Kai'Sa, Yone, Lee Sin, Sylas, Syndra, Naafiri, Xin Zhao, Seraphine, Flash, Smite"
)


def environment(project):
    return {"CLIPFORGE_" + key.upper(): project.get(key, default) for key, default in (
        ("instructions", ""), ("profile", "podcast"), ("vocabulary", ""),
        ("game", "general"), ("game_layout", "auto"))}


def profile():
    return os.getenv("CLIPFORGE_PROFILE", "podcast") if os.getenv("CLIPFORGE") == "1" else "podcast"


def _terms():
    if os.getenv("CLIPFORGE") == "1":
        for raw in re.split("[,;\\n]", os.getenv("CLIPFORGE_VOCABULARY", "")):
            term = raw.strip()
            if term:
                yield term


def spelling():
    """Only explicit single-word corrections can change recognised words."""
    aliases = {}
    for term in _terms():
        pair = re.fullmatch(r"(\w+)\s*=\s*(\w+)", term)
        if pair:
            aliases[pair[1].casefold()] = pair[2]
    if not aliases:
        return lambda text: text

    def correct(text):
        return re.sub(r"\w+", lambda m: aliases.get(m[0].casefold(), m[0]), text)

    return correct


def vocabulary():
    if os.getenv("CLIPFORGE") != "1":
        return ""
    terms = ", ".join(term.split("=")[-1].strip() for term in _terms())
    if profile() in GAMING and os.getenv("CLIPFORGE_GAME") == "league":
        terms += ", " + LEAGUE
    return ", ".join(dict.fromkeys(t.strip() for t in re.split("[,;\n]", terms) if t.strip()))


def review_hints():
    """Keep the short-window decoder focused on the creator's own names."""
    terms = [term.split("=")[-1].strip() for term in _terms()]
    if os.getenv("CLIPFORGE_GAME") == "league":
        terms += ["gold lead", "Baron", "teamfight", "Smite", "Flash"]
    return ", ".join(dict.fromkeys(terms))
