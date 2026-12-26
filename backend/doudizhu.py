"""斗地主规则引擎。

和 engine.py 一样，这个文件只回答三件事：牌怎么发、这一步合不合法、谁赢了。
它不导入 FastAPI，也不读写数据库：网页、WebSocket、自检都调用这里，所以规则只有一份。

牌沿用 engine.py 的写法，花色在前、点数在后，例如 "S3"、"H10"、"DA"、"C2"。
大小王没有花色，固定写成 "BJ"（小王）和 "RJ"（大王）。

斗地主的大小顺序和抽牌比点不一样，这一点最容易写错：

    3 < 4 < 5 < 6 < 7 < 8 < 9 < 10 < J < Q < K < A < 2 < 小王 < 大王

顺子、连对、飞机都不能带 2 和王，所以下面凡是找"连续"的地方，都卡在 A（14）以内。
"""

from collections import Counter
from dataclasses import dataclass, field
import random

from .engine import SUIT_NAME

# 点数从小到大。斗地主里 2 比 A 大。
DDZ_RANKS = ["3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A", "2"]
POINT_OF_RANK = {rank: index for index, rank in enumerate(DDZ_RANKS, start=3)}

JOKER_SMALL = "BJ"
JOKER_BIG = "RJ"
POINT_OF_JOKER_SMALL = 16
POINT_OF_JOKER_BIG = 17
POINT_OF_A = 14

SEATS = 3
HAND_SIZE = 17
BOTTOM_SIZE = 3
MAX_BID = 3
MAX_REDEALS = 3  # 三家连续不叫，第几次之后必须有人当地主，避免一直重发

_CARDS = [suit + rank for suit in "SHDC" for rank in DDZ_RANKS] + [JOKER_SMALL, JOKER_BIG]
_CARD_SET = set(_CARDS)


def all_cards() -> list[str]:
    """一副 54 张：四种花色各 13 张，再加大小王。"""
    return list(_CARDS)


def point_of(card: str) -> int:
    """比大小用的点数。3 最小，大王最大。"""
    if card == JOKER_SMALL:
        return POINT_OF_JOKER_SMALL
    if card == JOKER_BIG:
        return POINT_OF_JOKER_BIG
    return POINT_OF_RANK[card[1:]]


def rank_of(card: str) -> str:
    """牌面文字，用来显示。"""
    if card == JOKER_SMALL:
        return "小王"
    if card == JOKER_BIG:
        return "大王"
    return card[1:]


def suit_of(card: str) -> str:
    """花色字母。大小王没有花色，返回空字符串。"""
    return "" if card in (JOKER_SMALL, JOKER_BIG) else card[0]


def card_name(card: str) -> str:
    if card == JOKER_SMALL:
        return "小王"
    if card == JOKER_BIG:
        return "大王"
    return SUIT_NAME[card[0]] + card[1:]


def sort_cards(cards: list[str]) -> list[str]:
    """从大到小排，方便显示和比较。"""
    return sorted(cards, key=point_of, reverse=True)


def card_info(card: str) -> dict:
    return {
        "code": card,
        "suit": suit_of(card),
        "rank": rank_of(card),
        "name": card_name(card),
        "point": point_of(card),
        "red": suit_of(card) in ("H", "D") or card == JOKER_BIG,
        "joker": card in (JOKER_SMALL, JOKER_BIG),
    }


# ---------------------------------------------------------------------------
# 牌型
# ---------------------------------------------------------------------------

KIND_NAMES = {
    "single": "单张",
    "pair": "对子",
    "triplet": "三张",
    "triplet_single": "三带一",
    "triplet_pair": "三带二",
    "straight": "顺子",
    "pair_straight": "连对",
    "plane": "飞机",
    "plane_single": "飞机带单",
    "plane_pair": "飞机带对",
    "four_two": "四带二",
    "four_two_pair": "四带两对",
    "bomb": "炸弹",
    "rocket": "王炸",
}


@dataclass(frozen=True)
class Combo:
    """一手合法的牌。

    kind  牌型名字，见 KIND_NAMES
    main  主牌点数，比大小就看它
    size  张数，顺子、连对、飞机必须张数相同才能比
    label 给玩家看的名字
    """

    kind: str
    main: int
    size: int
    label: str


def _runs(points) -> list[list[int]]:
    """把点数切成一段段连续的数字。顺子、连对、飞机都靠它找。"""
    runs: list[list[int]] = []
    current: list[int] = []
    for point in sorted(set(points)):
        if current and point == current[-1] + 1:
            current.append(point)
        else:
            if current:
                runs.append(current)
            current = [point]
    if current:
        runs.append(current)
    return runs


def _rank_with(counts: Counter, size: int) -> int:
    """找出正好有 size 张的那个点数。"""
    for point, count in counts.items():
        if count == size:
            return point
    return 0


def _triplet_run(counts: Counter, length: int) -> list[int] | None:
    """找 length 个连续的三张。2 和王不能进飞机，所以卡在 A 以内。"""
    ranks = [point for point, count in counts.items() if count >= 3 and point <= POINT_OF_A]
    for run in _runs(ranks):
        if len(run) >= length:
            return run[:length]
    return None


def _leftover(counts: Counter, triplets: list[int]) -> Counter:
    """从手牌里拿走这些三张之后，剩下的牌。飞机的翅膀就是从这里来的。"""
    rest = Counter(counts)
    for point in triplets:
        rest[point] -= 3
        if rest[point] <= 0:
            del rest[point]
    return rest


def parse_combo(cards: list[str]) -> Combo | None:
    """认牌型。认不出来返回 None。

    判断顺序有讲究：先认短的、特征明显的，再认长的。
    比如 "333444" 既能看成飞机，也没有别的解释，所以先判飞机。
    """
    if not cards:
        return None
    if any(card not in _CARD_SET for card in cards):
        return None
    if len(set(cards)) != len(cards):
        return None

    points = sorted(point_of(card) for card in cards)
    counts = Counter(points)
    size = len(cards)

    if size == 2 and set(points) == {POINT_OF_JOKER_SMALL, POINT_OF_JOKER_BIG}:
        return Combo("rocket", POINT_OF_JOKER_BIG, 2, "王炸")
    if size == 4 and len(counts) == 1:
        return Combo("bomb", points[0], 4, "炸弹")
    if size == 1:
        return Combo("single", points[0], 1, "单张")
    if size == 2 and len(counts) == 1:
        return Combo("pair", points[0], 2, "对子")
    if size == 3 and len(counts) == 1:
        return Combo("triplet", points[0], 3, "三张")
    if size == 4 and sorted(counts.values()) == [1, 3]:
        return Combo("triplet_single", _rank_with(counts, 3), 4, "三带一")
    if size == 5 and sorted(counts.values()) == [2, 3]:
        return Combo("triplet_pair", _rank_with(counts, 3), 5, "三带二")
    if size == 6 and sorted(counts.values()) in ([1, 1, 4], [2, 4]):
        return Combo("four_two", _rank_with(counts, 4), 6, "四带二")
    if size == 8 and sorted(counts.values()) == [2, 2, 4]:
        return Combo("four_two_pair", _rank_with(counts, 4), 8, "四带两对")

    # 顺子：五张起，每张点数都不同，一路连上去，不能带 2 和王。
    if size >= 5 and len(counts) == size and max(points) <= POINT_OF_A:
        if len(_runs(points)) == 1:
            return Combo("straight", max(points), size, f"{size} 张顺子")

    # 连对：三对起。
    if (
        size >= 6
        and size % 2 == 0
        and all(count == 2 for count in counts.values())
        and max(points) <= POINT_OF_A
    ):
        if len(_runs(points)) == 1:
            return Combo("pair_straight", max(points), size, f"{size // 2} 连对")

    # 飞机：两段起。
    if size % 3 == 0 and all(count == 3 for count in counts.values()):
        length = size // 3
        if length >= 2 and max(points) <= POINT_OF_A and len(_runs(points)) == 1:
            return Combo("plane", max(points), size, f"{length} 连飞机")

    if size % 5 == 0:
        length = size // 5
        if length >= 2:
            triplets = _triplet_run(counts, length)
            if triplets:
                wings = _leftover(counts, triplets)
                # 翅膀必须是 length 个对子，而且不能和三张的点数撞上。
                if (
                    len(wings) == length
                    and all(count == 2 for count in wings.values())
                    and not set(wings) & set(triplets)
                ):
                    return Combo("plane_pair", max(triplets), size, f"{length} 连飞机带对")

    if size % 4 == 0:
        length = size // 4
        if length >= 2:
            triplets = _triplet_run(counts, length)
            if triplets:
                wings = _leftover(counts, triplets)
                if len(wings) == length and not set(wings) & set(triplets):
                    return Combo("plane_single", max(triplets), size, f"{length} 连飞机带单")

    return None


def combo_beats(combo: Combo, target: Combo | None) -> bool:
    """combo 能不能压过 target。target 为空表示自己先出牌，随便出。"""
    if target is None:
        return True
    if combo.kind == "rocket":
        # 一副牌只有一张小王和一张大王，两张王炸碰不到一起；真碰上也算压不过。
        return target.kind != "rocket"
    if target.kind == "rocket":
        return False
    if combo.kind == "bomb" and target.kind != "bomb":
        return True
    if combo.kind != "bomb" and target.kind == "bomb":
        return False
    # 剩下两种可能：都是炸弹，或者牌型和张数都一样的普通牌型。
    if combo.kind != target.kind or combo.size != target.size:
        return False
    return combo.main > target.main


def describe(cards: list[str]) -> str:
    """把这手牌说成一句话，写在日志里。"""
    combo = parse_combo(cards)
    text = "、".join(card_name(card) for card in sort_cards(cards))
    if combo is None:
        return f"不成牌型的 {text}"
    return f"{combo.label}（{text}）"


# ---------------------------------------------------------------------------
# 找牌：机器人出牌和网页「提示」都用这里
# ---------------------------------------------------------------------------


def _group(hand: list[str]) -> dict[int, list[str]]:
    groups: dict[int, list[str]] = {}
    for card in hand:
        groups.setdefault(point_of(card), []).append(card)
    return groups


def _pick_wings(
    groups: dict[int, list[str]],
    banned: set[int],
    count: int,
    per_point: int,
) -> list[str] | None:
    """挑翅膀。先用点数最小的散牌；实在不够，才去拆炸弹。"""
    for allow_bomb in (False, True):
        picked: list[str] = []
        for point in sorted(groups):
            if point in banned:
                continue
            cards = groups[point]
            if len(cards) < per_point:
                continue
            if not allow_bomb and len(cards) == 4:
                continue
            picked.extend(cards[:per_point])
            if len(picked) >= count * per_point:
                return picked[: count * per_point]
    return None


def find_plays(hand: list[str], target: Combo | None = None) -> list[tuple[Combo, list[str]]]:
    """列出这手牌现在能打出的组合。

    target 为空表示自己先出牌；否则只留下能压过 target 的组合。
    这里列的是"够用"的一套，不追求把所有带牌方式都列全：机器人够用，提示够用。
    """
    groups = _group(hand)
    plays: list[tuple[Combo, list[str]]] = []

    def add(cards: list[str]) -> None:
        combo = parse_combo(cards)
        if combo is None:
            return
        if not combo_beats(combo, target):
            return
        plays.append((combo, sort_cards(cards)))

    # 单张、对子、三张、炸弹
    for cards in groups.values():
        for size in (1, 2, 3, 4):
            if len(cards) >= size:
                add(cards[:size])

    # 王炸
    if POINT_OF_JOKER_SMALL in groups and POINT_OF_JOKER_BIG in groups:
        add([groups[POINT_OF_JOKER_SMALL][0], groups[POINT_OF_JOKER_BIG][0]])

    # 三带一、三带二
    for point, cards in groups.items():
        if len(cards) < 3:
            continue
        for other, others in groups.items():
            if other == point:
                continue
            add(cards[:3] + others[:1])
            if len(others) >= 2:
                add(cards[:3] + others[:2])

    # 顺子：五张起
    singles = sorted(point for point in groups if point <= POINT_OF_A)
    for index in range(len(singles)):
        run = [singles[index]]
        for point in singles[index + 1 :]:
            if point == run[-1] + 1:
                run.append(point)
            else:
                break
        for length in range(5, len(run) + 1):
            add([groups[point][0] for point in run[:length]])

    # 连对：三对起
    pairs = sorted(point for point, cards in groups.items() if len(cards) >= 2 and point <= POINT_OF_A)
    for index in range(len(pairs)):
        run = [pairs[index]]
        for point in pairs[index + 1 :]:
            if point == run[-1] + 1:
                run.append(point)
            else:
                break
        for length in range(3, len(run) + 1):
            add([card for point in run[:length] for card in groups[point][:2]])

    # 飞机、四带二：翅膀只挑一种最小的组合，够机器人和提示用
    triple_points = sorted(point for point, cards in groups.items() if len(cards) >= 3 and point <= POINT_OF_A)
    for index in range(len(triple_points)):
        run = [triple_points[index]]
        for point in triple_points[index + 1 :]:
            if point == run[-1] + 1:
                run.append(point)
            else:
                break
        for length in range(2, len(run) + 1):
            body = [card for point in run[:length] for card in groups[point][:3]]
            banned = set(run[:length])
            singles_wings = _pick_wings(groups, banned, length, 1)
            if singles_wings:
                add(body + singles_wings)
            pairs_wings = _pick_wings(groups, banned, length, 2)
            if pairs_wings:
                add(body + pairs_wings)

    # 四带二、四带两对
    for point, cards in groups.items():
        if len(cards) < 4:
            continue
        banned = {point}
        singles_wings = _pick_wings(groups, banned, 2, 1)
        if singles_wings:
            add(cards[:4] + singles_wings)
        pairs_wings = _pick_wings(groups, banned, 2, 2)
        if pairs_wings:
            add(cards[:4] + pairs_wings)

    return _dedupe(plays)


def _dedupe(plays: list[tuple[Combo, list[str]]]) -> list[tuple[Combo, list[str]]]:
    """同一个牌型、同样点数、同样张数只留一个，去掉花色造成的重复。"""
    seen = set()
    unique = []
    for combo, cards in plays:
        key = (combo.kind, combo.main, combo.size, tuple(sorted(point_of(card) for card in cards)))
        if key in seen:
            continue
        seen.add(key)
        unique.append((combo, cards))
    return unique


def hint_options(hand: list[str], target: Combo | None, limit: int = 8) -> list[dict]:
    """给网页「提示」按钮用：从小到大列出几种打法。"""
    plays = find_plays(hand, target)
    order = {"rocket": 2, "bomb": 1}
    plays.sort(key=lambda item: (order.get(item[0].kind, 0), item[0].main, item[0].size))
    options = []
    for combo, cards in plays[:limit]:
        options.append({"cards": cards, "label": combo.label, "size": combo.size})
    return options


# ---------------------------------------------------------------------------
# 机器人
# ---------------------------------------------------------------------------


def hand_strength(hand: list[str]) -> int:
    """粗略估一手牌的分量。只看大牌和炸弹，够机器人叫分用。"""
    score = 0
    for card in hand:
        point = point_of(card)
        if point == POINT_OF_JOKER_BIG:
            score += 6
        elif point == POINT_OF_JOKER_SMALL:
            score += 4
        elif point == 15:  # 2
            score += 2
        elif point == POINT_OF_A:
            score += 1
    counts = Counter(point_of(card) for card in hand)
    score += 6 * sum(1 for count in counts.values() if count == 4)
    return score


def plan_hand(hand: list[str]) -> list[list[str]]:
    """把一手牌粗分成几手，机器人靠它决定先出哪一手。

    顺序是：王炸、炸弹先留着，然后顺子、连对、飞机，最后三张、对子、单张。
    剩下的三张会尽量带走一张小单牌或一对小对子，少出一手是一手。
    这只是"看得过去"的分法，不是最优解。
    """
    cards_of: dict[int, list[str]] = {}
    for card in hand:
        cards_of.setdefault(point_of(card), []).append(card)
    plan: list[list[str]] = []

    def count(point: int) -> int:
        return len(cards_of.get(point, []))

    def take(points: list[int]) -> None:
        taken = []
        for point in points:
            taken.append(cards_of[point].pop())
            if not cards_of[point]:
                del cards_of[point]
        plan.append(taken)

    if count(POINT_OF_JOKER_SMALL) and count(POINT_OF_JOKER_BIG):
        take([POINT_OF_JOKER_SMALL, POINT_OF_JOKER_BIG])

    for point in sorted(point for point in list(cards_of) if count(point) == 4):
        take([point] * 4)

    while True:
        ranks = sorted(point for point in cards_of if point <= POINT_OF_A)
        run = next((item for item in _runs(ranks) if len(item) >= 5), None)
        if run is None:
            break
        take(run)

    while True:
        ranks = sorted(point for point in cards_of if count(point) >= 2 and point <= POINT_OF_A)
        run = next((item for item in _runs(ranks) if len(item) >= 3), None)
        if run is None:
            break
        take([point for point in run for _ in range(2)])

    while True:
        ranks = sorted(point for point in cards_of if count(point) >= 3 and point <= POINT_OF_A)
        run = next((item for item in _runs(ranks) if len(item) >= 2), None)
        if run is None:
            break
        take([point for point in run for _ in range(3)])

    # 三张带牌：优先带走最小的散牌，其次带走一对，手数能少一手是一手。
    for point in sorted(item for item in list(cards_of) if count(item) == 3):
        singles = sorted(other for other in cards_of if count(other) == 1)
        if singles:
            wing = singles[0]
            triplet = list(cards_of[point])
            del cards_of[point]
            wing_card = cards_of[wing].pop()
            if not cards_of[wing]:
                del cards_of[wing]
            plan.append(triplet + [wing_card])
            continue
        pairs = sorted(other for other in cards_of if count(other) == 2)
        if pairs:
            wing = pairs[0]
            triplet = cards_of.pop(point)
            plan.append(triplet + cards_of.pop(wing))
            continue
        plan.append(cards_of.pop(point))

    for size in (2, 1):
        while True:
            point = next((item for item in sorted(cards_of) if count(item) >= size), None)
            if point is None:
                break
            take([point] * size)

    return plan


def _rivals_of(game: "Game", pid: str) -> list[str]:
    """真正要赢过的人：地主眼里是两个农民，农民眼里只有地主。"""
    if game.landlord is None:
        return opponents_of(game, pid)
    if pid == game.landlord:
        return [other for other in game.order if other != pid]
    return [game.landlord]


def _planned_plays(game: "Game", pid: str) -> list[tuple[Combo, list[str]]]:
    """把 plan_hand 分好的每一手连牌型一起拿出来。"""
    plan = plan_hand(game.players[pid].hand)
    plays: list[tuple[Combo, list[str]]] = []
    for cards in plan:
        combo = parse_combo(cards)
        if combo is not None:
            plays.append((combo, cards))
    return plays


def _lead_choice(game: "Game", pid: str) -> list[str]:
    """自己先出牌时出什么。

    能一把走完就走完。平时先出最小的一手，不主动送炸弹；
    但对手只剩一两张时先出对方接不住的长牌，队友只剩一张且就坐在下家时，
    递一张最小的单牌过去。这些都是"看得过去"的牌理，不是最优解。
    """
    hand = game.players[pid].hand
    if parse_combo(hand) is not None:
        return list(hand)

    planned = _planned_plays(game, pid)
    normal = [(combo, cards) for combo, cards in planned if combo.kind not in ("bomb", "rocket")]
    if not normal:
        normal = planned
    if not normal:
        return [hand[0]]

    def low_first(items: list[tuple[Combo, list[str]]]) -> list[str]:
        return list(min(items, key=lambda item: (item[0].main, -item[0].size))[1])

    # 农民配合：队友就在下家、手里只剩一张，递最小的单牌让他走。
    if game.landlord is not None and side_of(game, pid) == "farmers":
        teammate = next(
            (other for other in game.order if other not in (pid, game.landlord)),
            None,
        )
        if teammate is not None and _next_pid(game, pid) == teammate:
            if len(game.players[teammate].hand) == 1:
                # 队友就在下一家，接得住就直接走完。从整手牌里挑最小的一张，
                # 哪怕它本来是计划里三带一的翅膀或者对子的一部分。
                smallest = min(hand, key=point_of)
                return [smallest]

    rivals = _rivals_of(game, pid)
    danger = min((len(game.players[other].hand) for other in rivals), default=99)
    if danger == 1:
        # 对手只剩一张，单牌就是递刀。有别的牌不出单，实在只能出单就出最大的。
        safe = [item for item in normal if item[0].kind != "single"]
        if safe:
            return low_first(safe)
        singles = [item for item in normal if item[0].kind == "single"]
        if singles:
            return list(max(singles, key=lambda item: item[0].main)[1])
    elif danger == 2:
        # 对手只剩两张，先出至少三张的牌，对面两张管不上；
        # 没有这种牌就出大单张，至少不让他用一张小牌轻松接过去。
        safe = [item for item in normal if item[0].size >= 3]
        if safe:
            return low_first(safe)
        singles = [item for item in normal if item[0].kind == "single"]
        if singles:
            return list(max(singles, key=lambda item: item[0].main)[1])
        pairs = [item for item in normal if item[0].kind == "pair"]
        if pairs:
            return list(max(pairs, key=lambda item: item[0].main)[1])
    return low_first(normal)


def _break_cost(hand: list[str], cards: list[str]) -> int:
    """出这几张牌的代价：拆炸弹最亏，拆三张、对子、王炸也要算。"""
    have = Counter(point_of(card) for card in hand)
    use = Counter(point_of(card) for card in cards)
    cost = 0
    for point, used in use.items():
        owned = have[point]
        if owned == 4 and used < 4:
            cost += 6
        elif owned == 3 and used < 3:
            cost += 3
        elif owned == 2 and used < 2:
            cost += 2
    if have[POINT_OF_JOKER_SMALL] and have[POINT_OF_JOKER_BIG]:
        if not (use[POINT_OF_JOKER_SMALL] and use[POINT_OF_JOKER_BIG]):
            cost += 4
    return cost


def _follow_choice(game: "Game", pid: str) -> list[str] | None:
    """跟牌：能压就压最小的，但不当"猪队友"，也不轻易动炸弹。返回 None 表示不出。"""
    hand = game.players[pid].hand
    options = find_plays(hand, game.top)
    if not options:
        return None

    # 能一次出完，直接赢。
    for _, cards in options:
        if len(cards) == len(hand):
            return cards

    # 农民不压自己的队友。
    if side_of(game, pid) == "farmers" and game.top_pid and side_of(game, game.top_pid) == "farmers":
        return None

    normal = [(combo, cards) for combo, cards in options if combo.kind not in ("bomb", "rocket")]
    if normal:
        return min(normal, key=lambda item: (_break_cost(hand, item[1]), item[0].main, len(item[1])))[1]

    # 只剩炸弹能压。真正要防的对手快走完了才值得炸；
    # 农民只盯地主，不能因为队友手牌少就替他着急扔炸弹。
    rivals = _rivals_of(game, pid)
    danger = min((len(game.players[other].hand) for other in rivals), default=99)
    if danger <= 2:
        return min(options, key=lambda item: item[0].main)[1]
    return None


def _bot_bid(game: "Game", player: "Player") -> int:
    """机器人叫分：牌好就叫高分，叫不过人家就不叫。"""
    strength = hand_strength(player.hand)
    if strength >= 11:
        want = 3
    elif strength >= 8:
        want = 2
    elif strength >= 5:
        want = 1
    else:
        want = 0
    if want <= game.bid_high:
        return 0
    return want


# ---------------------------------------------------------------------------
# 对局
# ---------------------------------------------------------------------------


@dataclass
class Player:
    pid: str
    name: str
    is_bot: bool = False
    hand: list[str] = field(default_factory=list)
    played: list[str] = field(default_factory=list)  # 出过的牌，用来核对牌没丢
    last_play: list[str] = field(default_factory=list)  # 最近一手，给网页显示
    bid: int | None = None  # 叫的分，0 表示不叫
    passed: bool = False  # 本轮是否说过"不出"
    played_count: int = 0  # 出过几手，春天要看它


@dataclass
class Game:
    id: str
    mode: str  # solo 人机 / match 三人匹配
    players: dict[str, Player]
    order: list[str]  # 三个座位
    bottom: list[str] = field(default_factory=list)
    phase: str = "bidding"  # bidding 叫分 / playing 出牌 / finished 结束
    landlord: str | None = None
    base: int = 1  # 底分，等于叫到的分
    bombs: int = 0  # 炸弹次数，倍数 = 2 的这么多次方
    spring: bool = False
    turn: str = ""
    top: Combo | None = None  # 当前要压的牌
    top_pid: str | None = None
    passes: int = 0  # 连续几家不出
    bid_high: int = 0
    bid_high_pid: str | None = None
    bid_turn: str = ""
    redeals: int = 0
    winner_side: str | None = None  # landlord / farmers
    reason: str = ""
    log: list[str] = field(default_factory=list)
    saved: bool = False


def side_of(game: Game, pid: str) -> str:
    """地主还是农民。"""
    return "landlord" if pid == game.landlord else "farmers"


def opponents_of(game: Game, pid: str) -> list[str]:
    """座位上的另外两家，不区分队友和对手。"""
    return [other for other in game.order if other != pid]


def _say(game: Game, text: str) -> None:
    game.log.append(text)
    if len(game.log) > 60:
        del game.log[:-60]


def _actor(game: Game) -> str:
    """现在轮到谁动。叫分阶段看 bid_turn，出牌阶段看 turn。"""
    if game.phase == "bidding":
        return game.bid_turn
    if game.phase == "playing":
        return game.turn
    return ""


def current_actor(game: Game) -> str:
    """对外用这个名字。接口层靠它判断现在该不该让机器人动。"""
    return _actor(game)


def is_bot_turn(game: Game) -> bool:
    """现在轮到的是不是机器人。网页靠它显示"思考中"。"""
    actor = _actor(game)
    player = game.players.get(actor)
    return player is not None and player.is_bot


def _next_pid(game: Game, pid: str) -> str:
    index = game.order.index(pid)
    return game.order[(index + 1) % SEATS]


def assert_conserved(game: Game) -> None:
    """54 张牌一张都不能少、不能重复。用来抓住发牌和出牌写错。

    底牌在叫分阶段是单独放着的；定下地主之后，它已经进了地主的手牌，
    这里就不能再算一遍，否则会数出 57 张。
    """
    zone: list[str] = []
    for player in game.players.values():
        zone.extend(player.hand)
        zone.extend(player.played)
    if game.landlord is None:
        zone.extend(game.bottom)
    if len(zone) != len(_CARDS) or len(set(zone)) != len(_CARDS):
        raise RuntimeError(f"牌张数不对：{len(zone)}")
    if set(zone) != _CARD_SET:
        raise RuntimeError("牌面对不上")


def new_game(
    game_id: str,
    mode: str,
    seats: list[tuple[str, str, bool]],
    shuffle: bool = True,
) -> Game:
    """开一局。seats 是三个座位，顺序就是出牌顺序，每项是（编号、名字、是不是机器人）。"""
    if len(seats) != SEATS:
        raise ValueError(f"斗地主需要 {SEATS} 位玩家")
    players = {pid: Player(pid=pid, name=name, is_bot=is_bot) for pid, name, is_bot in seats}
    game = Game(id=game_id, mode=mode, players=players, order=[pid for pid, _, _ in seats])
    label = "单机" if mode == "solo" else "匹配"
    _say(game, f"{label}斗地主开始。三家各 {HAND_SIZE} 张，底牌 {BOTTOM_SIZE} 张。")
    deal(game, shuffle=shuffle)
    return game


def deal(game: Game, shuffle: bool = True) -> None:
    """发牌：一家 17 张，留 3 张底牌。"""
    cards = all_cards()
    if shuffle:
        random.shuffle(cards)
    for player in game.players.values():
        player.hand = []
        player.played = []
        player.last_play = []
        player.bid = None
        player.passed = False
        player.played_count = 0
    for index, pid in enumerate(game.order):
        game.players[pid].hand = sort_cards(cards[index * HAND_SIZE : (index + 1) * HAND_SIZE])
    game.bottom = sort_cards(cards[SEATS * HAND_SIZE :])
    game.phase = "bidding"
    game.landlord = None
    game.base = 1
    game.bombs = 0
    game.spring = False
    game.turn = ""
    game.top = None
    game.top_pid = None
    game.passes = 0
    game.bid_high = 0
    game.bid_high_pid = None
    game.winner_side = None
    game.reason = ""
    _start_bidding(game)
    assert_conserved(game)


def _start_bidding(game: Game) -> None:
    """叫分从谁开始。重发过就换个人先叫，免得总是同一个人。"""
    game.bid_turn = game.order[game.redeals % SEATS]
    game.bid_high = 0
    game.bid_high_pid = None
    for player in game.players.values():
        player.bid = None
    _say(game, f"请 {game.players[game.bid_turn].name} 先叫分（1 到 {MAX_BID} 分，也可以不叫）")


def bid(game: Game, pid: str, score: int) -> str | None:
    """叫分。0 表示不叫。成功返回 None，失败返回给玩家看的原因。"""
    if game.phase != "bidding":
        return "现在不是叫分的时间"
    if game.bid_turn != pid:
        return "还没轮到你叫分"
    if score not in (0, 1, 2, 3):
        return f"叫分只能是 0 到 {MAX_BID}"
    if score != 0 and score <= game.bid_high:
        return f"要叫就得比 {game.bid_high} 分高"

    player = game.players[pid]
    player.bid = score
    if score > game.bid_high:
        game.bid_high = score
        game.bid_high_pid = pid
        _say(game, f"{player.name} 叫 {score} 分")
    else:
        _say(game, f"{player.name} 不叫")

    if score == MAX_BID:
        _finish_bidding(game)
        return None

    game.bid_turn = _next_pid(game, pid)
    if all(item.bid is not None for item in game.players.values()):
        _finish_bidding(game)
    return None


def _finish_bidding(game: Game) -> None:
    """叫分结束：要么定下地主，要么重发。"""
    if game.bid_high == 0:
        game.redeals += 1
        if game.redeals > MAX_REDEALS:
            forced = game.order[game.redeals % SEATS]
            game.landlord = forced
            game.base = 1
            _say(game, f"三家都不叫，{game.players[forced].name} 被推为地主")
        else:
            _say(game, "三家都不叫，重新发牌")
            deal(game)
            return

    if game.landlord is None:
        game.landlord = game.bid_high_pid
        game.base = max(1, game.bid_high)
    landlord = game.players[game.landlord]
    landlord.hand = sort_cards(landlord.hand + game.bottom)
    game.phase = "playing"
    game.turn = game.landlord
    game.top = None
    game.top_pid = None
    game.passes = 0
    _say(
        game,
        f"{landlord.name} 当地主，底分 {game.base}。底牌是 "
        + "、".join(card_name(card) for card in game.bottom),
    )
    assert_conserved(game)


def multiplier(game: Game) -> int:
    """倍数：每个炸弹翻一倍，春天再翻一倍。"""
    return (2**game.bombs) * (2 if game.spring else 1)


def stake(game: Game) -> int:
    """这一局值多少分 = 底分 × 倍数。"""
    return game.base * multiplier(game)


def play(game: Game, pid: str, cards: list[str]) -> str | None:
    """出牌。合法性只在服务器判断，调用方不用自己先算。"""
    if game.phase != "playing":
        return "现在不是出牌的时间"
    if game.turn != pid:
        return "还没轮到你"
    if not cards:
        return "请先选牌"
    if len(set(cards)) != len(cards):
        return "同一张牌不能出两次"
    player = game.players[pid]
    for card in cards:
        if card not in player.hand:
            return "有牌不在你的手里"

    combo = parse_combo(cards)
    if combo is None:
        return "这几张牌凑不出合法牌型"
    if not combo_beats(combo, game.top):
        return f"压不过上家的{game.top.label}"

    for card in cards:
        player.hand.remove(card)
    player.played.extend(cards)
    player.last_play = sort_cards(cards)
    player.passed = False
    player.played_count += 1

    game.top = combo
    game.top_pid = pid
    game.passes = 0
    if combo.kind in ("bomb", "rocket"):
        game.bombs += 1
        _say(game, f"{player.name} 出了{describe(cards)}，倍数翻到 {multiplier(game)}")
    else:
        _say(game, f"{player.name} 出了{describe(cards)}")

    assert_conserved(game)

    if not player.hand:
        _finish(game, pid, f"{player.name} 先出完了牌")
        return None

    game.turn = _next_pid(game, pid)
    if side_of(game, pid) == "landlord":
        _say(game, f"轮到 {game.players[game.turn].name}")
    return None


def pass_turn(game: Game, pid: str) -> str | None:
    """不出。两家人都不出，就由上一手出牌的人重新起头。"""
    if game.phase != "playing":
        return "现在不是出牌的时间"
    if game.turn != pid:
        return "还没轮到你"
    if game.top is None:
        return "这一轮你先出牌，不能不出"

    player = game.players[pid]
    player.passed = True
    # 这一轮已经轮到过他但没出牌，网页该显示「不出」，不能再挂着他上一轮出的牌。
    # 正在桌面上的牌在 game.top 里另有一份，不受影响。
    player.last_play = []
    game.passes += 1
    _say(game, f"{player.name} 不出")

    if game.passes >= SEATS - 1:
        winner = game.top_pid
        game.top = None
        game.top_pid = None
        game.passes = 0
        for item in game.players.values():
            item.passed = False
            item.last_play = []
        game.turn = winner
        _say(game, f"两家都不出，{game.players[winner].name} 重新出牌")
    else:
        game.turn = _next_pid(game, pid)
    return None


def surrender(game: Game, pid: str) -> str | None:
    """认输。叫分阶段认输也认，谁认输就算谁那一方输。"""
    if pid not in game.players:
        return "你不在这局游戏里"
    if game.phase == "finished":
        return "对局已经结束"

    if game.landlord is None:
        # 还没定地主就认输：地主算叫分最高的人，没人叫就算认输的人。
        game.landlord = game.bid_high_pid or pid
        game.base = max(1, game.bid_high)
    _finish(game, None, f"{game.players[pid].name} 认输", loser=pid)
    return None


def _finish(game: Game, winner: str | None, reason: str, loser: str | None = None) -> None:
    """结束对局。winner 为空表示是有人认输，这时候看 loser。"""
    if game.phase == "finished":
        return
    game.phase = "finished"
    game.turn = ""
    if loser is not None:
        game.winner_side = "landlord" if side_of(game, loser) == "farmers" else "farmers"
    else:
        game.winner_side = side_of(game, winner)

    # 春天：地主赢，两个农民一手没出；反春：农民赢，地主只出了一手。
    if game.winner_side == "landlord":
        farmers = [item for item in game.players.values() if item.pid != game.landlord]
        game.spring = all(item.played_count == 0 for item in farmers)
    else:
        game.spring = game.players[game.landlord].played_count <= 1

    game.reason = reason + ("（春天，倍数翻倍）" if game.spring else "")
    winner_name = game.players[game.landlord].name if game.winner_side == "landlord" else "农民"
    _say(game, f"对局结束，{winner_name}获胜：{game.reason}。底分 {game.base}，倍数 {multiplier(game)}")


def score_for(game: Game, pid: str) -> int:
    """这一局某位玩家的得失分。地主一打二，所以地主赢得多、也输得多。"""
    if game.phase != "finished" or game.winner_side is None:
        return 0
    value = stake(game)
    won = (game.winner_side == "landlord") == (side_of(game, pid) == "landlord")
    if side_of(game, pid) == "landlord":
        return 2 * value if won else -2 * value
    return value if won else -value


def you_win(game: Game, pid: str) -> bool:
    if game.phase != "finished" or game.winner_side is None:
        return False
    return (game.winner_side == "landlord") == (side_of(game, pid) == "landlord")


# ---------------------------------------------------------------------------
# 机器人推进
# ---------------------------------------------------------------------------


def bot_step(game: Game) -> bool:
    """让该动的机器人走一步。返回是否真的走了。"""
    if game.phase == "finished":
        return False
    pid = _actor(game)
    player = game.players.get(pid)
    if player is None or not player.is_bot:
        return False

    if game.phase == "bidding":
        bid(game, pid, _bot_bid(game, player))
        return True

    cards = _lead_choice(game, pid) if game.top is None else _follow_choice(game, pid)
    if cards:
        play(game, pid, cards)
    else:
        pass_turn(game, pid)
    return True


def run_bots(game: Game, limit: int = 400) -> None:
    """一直让机器人走，直到轮到真人或者对局结束。自检里三家都是机器人，就整局自己走完。"""
    for _ in range(limit):
        if game.phase == "finished":
            return
        if not bot_step(game):
            return


def rules_text() -> dict:
    """规则说明的正文。网页读这份，避免和引擎里的数字各写一遍。"""
    return {
        "title": "斗地主",
        "hand_size": HAND_SIZE,
        "bottom_size": BOTTOM_SIZE,
        "max_bid": MAX_BID,
        "lines": [
            f"一副牌 54 张（含大小王），三家各发 {HAND_SIZE} 张，留 {BOTTOM_SIZE} 张底牌。",
            "大小顺序：3 最小，往上依次到 A，然后 2，最后是小王、大王。花色不分大小。",
            "叫分：按座位轮流叫 1 到 3 分，也可以不叫。叫得最高的人当地主，叫到的分就是底分。",
            "三家都不叫就重新发牌，连着几次没人叫，会推一个人当地主。",
            f"地主拿走 {BOTTOM_SIZE} 张底牌，手上共 {HAND_SIZE + BOTTOM_SIZE} 张，并且由地主先出牌。",
            "牌型：单张、对子、三张、三带一、三带二、顺子（5 张起）、连对（3 对起）、飞机（2 段起）、四带二、四带两对。",
            "顺子、连对、飞机都不能带 2 和大小王。",
            "比大小：牌型和张数都一样才能比，比的是主牌点数。",
            "炸弹（四张一样的）能压任何普通牌型，王炸（大小王）最大，能压炸弹。",
            "压不过就点「不出」。两家都出了「不出」，就由上一手出牌的人重新起头。",
            "谁先把手里的牌出完，谁那一方就赢：地主一个人一方，两个农民一方。",
            "算分：底分 × 倍数。每出一个炸弹或王炸翻一倍。春天（地主赢且农民一手没出）也翻一倍。",
            "地主赢了拿两倍分数，两个农民各输一份；农民赢了反过来。",
            "开始游戏是两个机器人陪你打。房间匹配需要三位已经登录的玩家。",
            "谁赢了只由服务器计算。客户端只负责把你的动作送上去。",
        ],
    }


def remaining_cards(game: Game, pid: str) -> list[dict]:
    """记牌器：除了自己手里的牌，还有哪些牌没露面。

    没露面的牌 = 整副牌 - 自己手里的 - 已经打出去的。
    别人手里握着的、以及还没被地主拿走的底牌，都算"没露面"。
    """
    seen = Counter(point_of(card) for card in game.players[pid].hand)
    for player in game.players.values():
        for card in player.played:
            seen[point_of(card)] += 1

    rows = []
    for rank in DDZ_RANKS:
        point = POINT_OF_RANK[rank]
        rows.append({"rank": rank, "left": 4 - seen.get(point, 0), "total": 4})
    rows.append({"rank": "小王", "left": 1 - seen.get(POINT_OF_JOKER_SMALL, 0), "total": 1})
    rows.append({"rank": "大王", "left": 1 - seen.get(POINT_OF_JOKER_BIG, 0), "total": 1})
    return rows


def view_for(game: Game, pid: str) -> dict:
    """发给某一位玩家的状态。别家的手牌只给张数，不给具体是什么。"""
    me = game.players[pid]
    seat = game.order.index(pid)
    actor = _actor(game)

    others = []
    for offset in (1, 2):
        rival_seat = (seat + offset) % SEATS
        rival = game.players[game.order[rival_seat]]
        others.append(
            {
                "seat": rival_seat,
                "side": "right" if offset == 1 else "left",
                "name": rival.name,
                "hand_count": len(rival.hand),
                "is_bot": rival.is_bot,
                "is_landlord": rival.pid == game.landlord,
                "is_turn": game.phase == "playing" and actor == rival.pid,
                "is_bid_turn": game.phase == "bidding" and actor == rival.pid,
                "bid": rival.bid,
                "passed": rival.passed,
                "last_play": list(rival.last_play),
            }
        )

    top = None
    if game.top is not None and game.top_pid is not None:
        top = {
            "seat": game.order.index(game.top_pid),
            "cards": list(game.players[game.top_pid].last_play),
            "label": game.top.label,
            "kind": game.top.kind,
            "main": game.top.main,
            "size": game.top.size,
            "by_you": game.top_pid == pid,
        }

    result = None
    if game.phase == "finished":
        result = {
            "you_win": you_win(game, pid),
            "winner_side": game.winner_side,
            "landlord_name": game.players[game.landlord].name if game.landlord else "",
            "reason": game.reason,
            "score": score_for(game, pid),
            "base": game.base,
            "multiplier": multiplier(game),
        }

    return {
        "game": "ddz",
        "mode": game.mode,
        "phase": game.phase,
        "seat": seat,
        "you": {
            "name": me.name,
            "hand": sort_cards(me.hand),
            "hand_count": len(me.hand),
            "is_landlord": me.pid == game.landlord,
            "is_turn": game.phase == "playing" and actor == pid,
            "is_bid_turn": game.phase == "bidding" and actor == pid,
            "bid": me.bid,
            "passed": me.passed,
            "last_play": list(me.last_play),
        },
        "others": others,
        "bottom": sort_cards(game.bottom) if game.landlord else [],
        "bottom_hidden": game.landlord is None,
        "base": game.base,
        "bombs": game.bombs,
        "multiplier": multiplier(game),
        "stake": stake(game),
        "spring": game.spring,
        "bid_high": game.bid_high,
        "bid_high_seat": game.order.index(game.bid_high_pid) if game.bid_high_pid else None,
        "redeals": game.redeals,
        "top": top,
        "hand_counts": [len(game.players[item].hand) for item in game.order],
        "remaining": remaining_cards(game, pid),
        "bot_thinking": is_bot_turn(game),
        "result": result,
        "log": list(game.log[-14:]),
    }
