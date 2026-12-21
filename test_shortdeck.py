"""Check the short deck (6+ hold'em) games against a plain Python evaluator.

Run it with the built module on PYTHONPATH: python test_shortdeck.py
"""
import collections
import itertools
import random
import sys
sys.path.insert(0, ".")
sys.path.insert(0, ".libs")

from pokereval import PokerEval

pokereval = PokerEval()

RANKS = "6789TJQKA"
DECK = [r + s for r in RANKS for s in "hdcs"]
ORDER = {
    "shortdeck": ["NoPair", "OnePair", "TwoPair", "Trips", "Straight", "FlHouse", "Flush", "Quads", "StFlush"],
    "shortdeck_trips": ["NoPair", "OnePair", "TwoPair", "Straight", "Trips", "FlHouse", "Flush", "Quads", "StFlush"],
}


def rank5(cards):
    """(type name, ranks that decide a tie, highest first) of five cards."""
    counts = collections.Counter(RANKS.index(c[0]) for c in cards)
    ranks = sorted(counts, key=lambda r: (counts[r], r), reverse=True)
    shape = sorted(counts.values(), reverse=True)
    flush = len(set(c[1] for c in cards)) == 1
    top = None
    if len(ranks) == 5:
        if ranks[0] - ranks[4] == 4:
            top = ranks[0]
        elif ranks == [8, 3, 2, 1, 0]:
            top = 3
    if top is not None:
        return (flush and "StFlush" or "Straight", [top])
    if flush:
        return ("Flush", ranks)
    return ({4: "Quads", 3: shape[1] == 2 and "FlHouse" or "Trips",
             2: shape[1] == 2 and "TwoPair" or "OnePair", 1: "NoPair"}[shape[0]], ranks)


def best(cards, game):
    hands = [rank5(c) for c in itertools.combinations(cards, 5)]
    return max((ORDER[game].index(name), ranks) for name, ranks in hands)


def ev(game, pockets, board):
    """The share of the pot each player wins over every way to finish the board."""
    used = board + sum(pockets, [])
    share, boards = [0.0] * len(pockets), 0
    for rest in itertools.combinations([c for c in DECK if c not in used], 5 - len(board)):
        values = [best(p + board + list(rest), game) for p in pockets]
        winners = [i for i, v in enumerate(values) if v == max(values)]
        for i in winners:
            share[i] += 1.0 / len(winners)
        boards += 1
    return boards, [int(s / boards * 1000 + 1e-9) for s in share]


rng = random.Random(6)

for game in sorted(ORDER):
    # Every five card hand there is, against the known number of each type
    found = collections.Counter(pokereval.best_hand("hi", list(c), game=game)[0]
                                for c in itertools.combinations(DECK, 5))
    assert found == {"NoPair": 122400, "OnePair": 193536, "TwoPair": 36288, "Trips": 16128, "Straight": 6120,
                     "FlHouse": 1728, "Flush": 480, "Quads": 288, "StFlush": 24}, (game, found)

    # Seven cards: same type, same five ranks, and values that order the hands
    # as the Python evaluator does
    hands = []
    for i in range(6000):
        cards = rng.sample(DECK, 7)
        if i % 2:  # half of them with few ranks and suits, for the rare types
            cards = rng.sample([c for c in DECK if c[1] in "hd" or c[0] in "789"], 7)
        value, hand = pokereval.best("hi", cards, game=game)
        kind, ranks = best(cards, game)
        assert hand[0] == ORDER[game][kind], (game, cards, hand)
        five = [pokereval.card2string(c) for c in hand[1:]]
        assert len(set(five)) == 5 and set(five) <= set(cards), (game, cards, five)
        assert rank5(five) == (hand[0], ranks), (game, cards, five)
        hands.append((value, (kind, ranks)))
    hands.sort()
    for a, b in zip(hands, hands[1:]):
        assert cmp(a[0], b[0]) == cmp(a[1], b[1]), (game, a, b)

    # Equities on the flop, turn and river, and who wins on the river
    for i in range(60):
        n = rng.choice([2, 2, 3, 4])
        shown = rng.choice([3, 4, 5])
        cards = rng.sample(DECK, 2 * n + shown)
        pockets = [cards[2 * p:2 * p + 2] for p in range(n)]
        board = cards[2 * n:]
        result = pokereval.poker_eval(game=game, pockets=pockets, board=board + ["__"] * (5 - shown))
        boards, expected = ev(game, pockets, board)
        assert result["info"][0] == boards, (game, pockets, board, result)
        for e, x in zip(result["eval"], expected):
            assert abs(e["ev"] - x) <= 1, (game, pockets, board, result, expected)
        if shown == 5:
            values = [best(p + board, game) for p in pockets]
            assert pokereval.winners(game=game, pockets=pockets, board=board) == {
                "hi": [p for p in range(n) if values[p] == max(values)]}

# The hands that tell the rankings apart
straight_or_trips = dict(pockets=[["9c", "8d"], ["Kd", "Kh"]], board=["Ks", "Jd", "Ts", "7d", "6h"])
assert pokereval.winners(game="shortdeck", **straight_or_trips) == {"hi": [0]}
assert pokereval.winners(game="shortdeck_trips", **straight_or_trips) == {"hi": [1]}
for game in ORDER:
    flush_or_full = dict(pockets=[["Ah", "9h"], ["Kc", "Ks"]], board=["Qh", "Jh", "6h", "Kd", "Qs"])
    assert pokereval.winners(game=game, **flush_or_full) == {"hi": [0]}
    low_straight = pokereval.best_hand("hi", ["As", "6h", "7s", "8d", "9c", "Kd", "Qh"], game=game)
    assert pokereval.card2string(low_straight[1:]) == ["9c", "8d", "7s", "6h", "As"], low_straight

# Before the flop: sampled close to the exact figure, and no card below a six dealt
exact = pokereval.poker_eval(game="shortdeck", pockets=[["As", "Ks"], ["Qh", "Qd"]], board=["__"] * 5)
assert exact["info"][0] == 201376  # 32 cards, choose 5
sample = pokereval.poker_eval(game="shortdeck", pockets=[["As", "Ks"], ["Qh", "Qd"]], board=["__"] * 5, iterations=100000)
assert abs(exact["eval"][0]["ev"] - sample["eval"][0]["ev"]) <= 10, (exact, sample)

# A card that is not in the deck, and a game that does not exist
for call in (lambda: pokereval.poker_eval(game="shortdeck", pockets=[["2s", "Ks"], ["Qh", "Qd"]], board=["__"] * 5),
             lambda: pokereval.best("hi", ["2s", "Ks", "Qh", "Qd", "Js"], game="shortdeck"),
             lambda: pokereval.poker_eval(game="nosuchgame", pockets=[["As", "Ks"], ["Qh", "Qd"]], board=["__"] * 5)):
    try:
        call()
    except RuntimeError:
        pass
    else:
        raise AssertionError("expected a RuntimeError")

print "short deck: all checks passed"
