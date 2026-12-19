"""The case is data. The narrator never gets to write evidence."""

import secrets
from copy import deepcopy
from itertools import product

from .evidence import AXES, SCENES, build_records, combine, matches, options, readings, validate_records
from .venues import VENUES

# Name, public occupation, private stake. The stake is a reason to lie, not proof of guilt.
CAST = [
    ("Vera Bell", "Jazz singer", "Vale owned the only recording of your debut. He planned to sell it under someone else’s name."),
    ("Felix Hart", "Magician", "You stole your best trick from Vale. Tonight he threatened to teach it to the whole ballroom."),
    ("Iris Dale", "Botanist", "You sold Vale a common orchid as a rare specimen. He wanted a public apology at midnight."),
    ("Hugo Frost", "Watchmaker", "You pawned the original works of the hotel clock. Vale recognised them in a shop window."),
    ("Nina Park", "Photographer", "Your prize-winning shot was staged. Vale kept the negatives that could prove it."),
    ("Otis Gray", "Hotel chef", "Vale was about to publish your family recipes as his own. He even kept your mother’s notes."),
    ("Ada Stone", "Architect", "Vale took credit for your design of the hotel. He planned to erase your signature from the plans."),
    ("Leo Finch", "Ski champion", "You paid a rival to lose the winter cup. Vale had a copy of the cheque."),
    ("Mira Shah", "Novelist", "Vale recognised his private letters in your bestseller. He had already called a newspaper."),
    ("Kit Reed", "Concierge", "You have been renting the empty suites for cash. Vale asked to see the books tonight."),
    ("Bea Lane", "Art dealer", "You sold Vale a fake portrait. The real one was due to arrive with the morning train."),
]
MIN_PLAYERS, MAX_PLAYERS = 4, len(CAST)

MISSIONS = [
    "Improvise two lines of a New Year’s song. Get someone to sing the second line back.",
    "Convince another guest to describe your alibi without using your name.",
    "Ask two guests which flower they would leave for Vale. Remember both answers.",
    "Persuade a guest to explain the camera clock aloud before anyone votes.",
    "Get another guest to reconstruct a photo with you on the call.",
    "Invent a midnight menu. Get someone to order your most suspicious dish.",
    "Talk the group through an escape route using the lock register.",
    "Get a guest to challenge your alibi, then talk them out of accusing you.",
    "Weave two other guests’ statements into a ten-second ghost story.",
    "Interview two guests about their keys without giving away your secret.",
    "Offer to trade a fictional painting for an alibi. Get someone to accept.",
]


def make_truth(size, rng=None, venue="hotel"):
    if not MIN_PLAYERS <= size <= MAX_PLAYERS:
        raise ValueError("Unsupported number of guests")
    rng = rng or secrets.SystemRandom()
    cast = rng.sample(range(len(CAST)), size)
    culprit = rng.randrange(size)
    axes = VENUES[venue]["axes"]
    records = build_records(rng, axes)
    # Plant a different near miss for each deduction. Distribute other
    # candidates over inconsistent pairs so the first act cannot solve it.
    patterns = [(False, True, True), (True, False, True), (True, True, False)]
    extras = list(product((True, False), repeat=3))[1:]
    while len(patterns) < size - 1:
        patterns.extend(rng.sample(extras, min(len(extras), size - 1 - len(patterns))))
    rng.shuffle(patterns)
    patterns.insert(culprit, (True, True, True))
    profiles = [{} for _ in range(size)]
    for key, buckets in zip(axes, zip(*patterns)):
        answer = combine(key, records[key])
        # Every offered timestamp must actually occur, even at a four-seat table.
        # A photograph at a different time cannot establish an alibi.
        timing = {}
        if key == "photo":
            other_times = [t for t in SCENES[key]["choices"] if t != answer]
            decoy_seats = rng.sample([i for i, fits in enumerate(buckets) if fits], 2)
            timing = dict(zip(decoy_seats, other_times))
        for i, (profile, fits) in enumerate(zip(profiles, buckets)):
            choices = [v for v in options(key) if matches(key, v, answer) == fits]
            if i in timing:
                choices = [v for v in choices if v.endswith(timing[i])]
            profile[key] = rng.choice(choices)
    return {"culprit": culprit, "cast": cast, "profiles": profiles, "records": records, "venue":venue}


def derive(truth, rng=None):
    rng = rng or secrets.SystemRandom()
    profiles = truth["profiles"]
    acts = {}
    rota = list(range(len(profiles)))
    rng.shuffle(rota)
    for number, key in enumerate(VENUES[truth["venue"]]["axes"]):
        data = truth["records"][key]
        answer = combine(key, data)
        leads = [rota[(2 * number + offset) % len(rota)] for offset in (0, 1)]
        others = [seat for seat in rota if seat not in leads]
        rng.shuffle(others)
        keepers = leads + others
        # Shuffle independently of the document pair to avoid revealing the
        # other record holder's identity from a card about that character.
        cycle = list(keepers)
        rng.shuffle(cycle)
        subjects = dict(zip(cycle, cycle[1:] + cycle[:1]))
        cards = []
        for i, owner in enumerate(keepers):
            suspect = subjects[owner]
            actual = profiles[suspect][key]
            # A weakened report may include a decoy only if that suspect
            # stays on the same side of the exclusion after the handoff.
            decoys = [v for v in options(key) if v != actual and
                      (matches(key, actual, answer) or not matches(key, v, answer))]
            cards.append({"owner": owner, "suspect": suspect, "allowed": [actual],
                          "backup": sorted([actual, rng.choice(decoys)]),
                          "link": i if i < 2 else None})
        acts[key] = {"key": key, "data": deepcopy(data), "cards": cards}
    return {"truth": truth, "acts": acts}


def solve(size, acts):
    """Use only observed evidence. An incomplete chain eliminates nobody."""
    possible = set(range(size))
    for act in acts:
        if not {0, 1}.issubset({c["link"] for c in act["cards"]}):
            continue
        key = act["key"]
        answer = combine(key, act["data"])
        for card in act["cards"]:
            if not any(matches(key, v, answer) for v in card["allowed"]):
                possible.discard(card["suspect"])
    return possible


def verify(case):
    truth, acts = case["truth"], case["acts"]
    profiles = truth["profiles"]
    size = len(profiles)
    seats = set(range(size))
    venue = VENUES.get(truth.get("venue"))
    if (not venue or set(acts) != set(venue["axes"]) or set(acts) != set(truth["records"])
            or len(set(truth["cast"])) != size):
        raise ValueError("Incomplete case")
    for key, act in acts.items():
        cards = act["cards"]
        if (act["key"] != key or act["data"] != truth["records"][key]
                or not validate_records(key, act["data"])
                or len(cards) != size or {c["suspect"] for c in cards} != seats
                or sorted(c["link"] for c in cards if c["link"] is not None) != [0, 1]):
            raise ValueError("Invalid evidence chain")
        answer = combine(key, act["data"])
        if key == "photo" and {p[key].split()[-1] for p in profiles} != set(SCENES[key]["choices"]):
            raise ValueError("The photographs give away the answer")
        for c in cards:
            actual = profiles[c["suspect"]][key]
            if (c["owner"] not in seats or c["allowed"] != (c["backup"] if c.get("archive") else [actual])
                    or actual not in c["backup"] or len(set(c["backup"])) != 2
                    or not set(c["backup"]) <= set(options(key))
                    or any(matches(key, v, answer) for v in c["backup"]) != matches(key, actual, answer)):
                raise ValueError("Contradictory evidence")
        if len(solve(size, [a for k, a in acts.items() if k != key])) < 2:
            raise ValueError("A deduction is redundant")
    if solve(size, acts.values()) != {truth["culprit"]}:
        raise ValueError("No unique solution")


def reseal(case, departed, recipients):
    """Keep public observations intact. Replace unpublished ones in private."""
    rng = secrets.SystemRandom()
    for act in case["acts"].values():
        cards = act["cards"]
        for card in cards:
            if card["owner"] == departed and not card.get("shared"):
                other_links = {c["owner"] for c in cards if c["link"] is not None}
                separate = [i for i in recipients if i not in other_links] if card["link"] is not None else []
                pool = separate or recipients
                alternatives = [i for i in pool if i != card["suspect"]]
                card.update(owner=rng.choice(alternatives or pool), allowed=card["backup"], archive=True)
    verify(case)


def character(case, seat):
    return CAST[case["truth"]["cast"][seat]]


def describe(case, key, card):
    name = character(case, card["suspect"])[0]
    if key not in AXES:
        return f"{name} · {SCENES[key]['unit']} · " + " or ".join(card["allowed"])
    if card.get("archive"):
        subject = {"mask": "mask order", "key": "key slip", "photo": "camera sighting"}[key]
        return f"A damaged {subject} for {name} leaves two possibilities — " + " or ".join(card["allowed"]) + "."
    value = card["allowed"][0]
    if key == "photo":
        place, time = value.split()
        return f"{name} appears in the {place} camera frame stamped {time}."
    if key == "mask":
        return f"The costume receipt for {name} lists a {value} mask."
    return f"The brass key signed out to {name} carries a {value} stamp."


def link_record(key, act, card):
    if card["link"] is None:
        return None
    title, text = readings(key, act["data"], card.get("archive", False))[card["link"]]
    return {"title": title, "text": text}
