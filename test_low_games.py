"""Check the games played for low alone (razz, 2-7 and badugi) against a plain Python evaluator.

Run it with the built module on PYTHONPATH: python test_low_games.py
"""
import collections
import itertools
import random
import sys
sys.path.insert(0, ".")
sys.path.insert(0, ".libs")

from pokereval import PokerEval

pokereval = PokerEval()

DECK = [r + s for r in "23456789TJQKA" for s in "hdcs"]
TYPES = ["NoPair", "OnePair", "TwoPair", "Trips", "Straight", "Flush", "FlHouse", "Quads", "StFlush"]


def ranks_of(cards, ace_low):
    order = ace_low and "A23456789TJQK" or "23456789TJQKA"
    return [order.index(c[0]) for c in cards]


def rank5(cards, a5):
    """(type, ranks that decide a tie, highest first) of five cards: the lower the better."""
    counts = collections.Counter(ranks_of(cards, a5))
    ranks = sorted(counts, key=lambda r: (counts[r], r), reverse=True)
    shape = sorted(counts.values(), reverse=True)
    if shape[0] == 1:
        flush = not a5 and len(set(c[1] for c in cards)) == 1
        straight = not a5 and ranks[0] - ranks[4] == 4  # the ace is high: 5432A is not one
        return (flush and straight and 8 or flush and 5 or straight and 4 or 0, ranks)
    return ({4: 7, 3: shape[1] == 2 and 6 or 3, 2: shape[1] == 2 and 2 or 1}[shape[0]], ranks)


def low5(cards, a5):
    return min(rank5(c, a5) for c in itertools.combinations(cards, 5))


def badugi(cards, ace_low):
    """(cards missing, ranks from the highest down): the lower the better."""
    for n in (4, 3, 2, 1):
        hands = [sorted(ranks_of(c, ace_low), reverse=True) for c in itertools.combinations(cards, n)
                 if len(set(x[0] for x in c)) == n and len(set(x[1] for x in c)) == n]
        if hands:
            return (4 - n, min(hands))


GAMES = {
    "razz": lambda cards: low5(cards, True),
    "lowball": lambda cards: low5(cards, True),
    "lowball27": lambda cards: low5(cards, False),
    "badugi": lambda cards: badugi(cards, True),
    "badugi_acehigh": lambda cards: badugi(cards, False),
}
assert sorted(GAMES) == sorted(PokerEval.LOW_GAMES)

rng = random.Random(27)

# Every four card badugi hand there is, against the known number of each size
for game in PokerEval.BADUGI_GAMES:
    found = collections.Counter(len(pokereval.best_hand("low", list(c), game=game)) - 1 for c in itertools.combinations(DECK, 4))
    assert found == {4: 17160, 3: 154440, 2: 96252, 1: 2873}, (game, found)

# The flushes among all 2-7 hands, which are the high hands but for the 5432A straights
found = collections.Counter(pokereval.best_hand("low", list(c), game="lowball27")[0] for c in itertools.combinations(DECK, 5))
assert found == {"NoPair": 1302540 + 1020, "OnePair": 1098240, "TwoPair": 123552, "Trips": 54912, "Straight": 10200 - 1020,
                 "Flush": 5108 + 4, "FlHouse": 3744, "Quads": 624, "StFlush": 40 - 4}, found

# Same cards, same ranks, and values that order the hands as the Python evaluator does
for game, rule in sorted(GAMES.items()):
    is_badugi = game in PokerEval.BADUGI_GAMES
    hands = []
    for i in range(6000):
        deck = DECK
        if i % 3 == 1:  # few ranks, for pairs and full houses
            deck = [c for c in DECK if c[0] in "A234"]
        elif i % 3 == 2:  # few suits
            deck = [c for c in DECK if c[1] in "hd"]
        cards = rng.sample(deck, rng.choice(is_badugi and [4, 5, 5] or [5, 6, 7]))
        value, hand = pokereval.best("low", cards, game=game)
        expected = rule(cards)
        used = [pokereval.card2string(c) for c in hand[1:]]
        assert len(set(used)) == len(used) and set(used) <= set(cards), (game, cards, hand)
        if is_badugi:
            assert hand[0] == "Badugi" and len(used) == 4 - expected[0], (game, cards, used, expected)
            assert ranks_of(used, game == "badugi") == expected[1], (game, cards, used, expected)
            assert len(set(c[1] for c in used)) == len(used), (game, cards, used)
        else:
            assert hand[0] == TYPES[expected[0]], (game, cards, hand, expected)
            assert rank5(used, game != "lowball27") == expected, (game, cards, used, expected)
            assert used[0][0] == cards[ranks_of(cards, game != "lowball27").index(expected[1][0])][0], (game, cards, used)
        hands.append((value, expected))
    hands.sort()
    for a, b in zip(hands, hands[1:]):
        assert cmp(a[0], b[0]) == cmp(a[1], b[1]), (game, a, b)

# Who wins at 2-7, with five cards or the best five of seven
for i in range(2000):
    n, k = rng.choice([2, 3, 4]), rng.choice([5, 7])
    deck = i % 2 and DECK or [c for c in DECK if c[0] in "A23456789"]
    cards = rng.sample(deck, n * k)
    pockets = [cards[k * p:k * p + k] for p in range(n)]
    values = [low5(p, False) for p in pockets]
    assert pokereval.winners(game="lowball27", pockets=pockets, board=[]) == {
        "low": [p for p in range(n) if values[p] == min(values)]}, pockets

# Side low without a game is what it was: an eight or better
assert pokereval.best_hand("low", ["2h", "3h", "4h", "5h", "9s"]) == ["Nothing"]
assert pokereval.card2string(pokereval.best_hand("low", ["2h", "3h", "4h", "5h", "8s"])[1:]) == ["8s", "5h", "4h", "3h", "2h"]

# These games have no high hand, and no board
for call in (lambda: pokereval.best("hi", ["2s", "Ks", "Qh", "Qd"], game="badugi"),
             lambda: pokereval.best("low", ["2s", "Ks", "Qh", "Qd"], ["5d", "6d", "7d"], game="razz")):
    try:
        call()
    except RuntimeError:
        pass
    else:
        raise AssertionError("expected a RuntimeError")

print "low games: all checks passed"
