"""不启动网页，直接把斗地主引擎跑一遍。

在项目根目录执行：

    python -m backend.ddz_demo
"""

import random

from . import doudizhu as ddz


def expect(condition: bool, text: str) -> None:
    if not condition:
        raise SystemExit("失败: " + text)


def kind_of(cards: list[str]) -> str | None:
    combo = ddz.parse_combo(cards)
    return None if combo is None else combo.kind


def check_patterns() -> None:
    """牌型识别。左边是牌，右边是应该认出来的牌型，None 表示不合法。"""
    table: list[tuple[list[str], str | None]] = [
        (["S3"], "single"),
        (["S3", "H3"], "pair"),
        (["S3", "H3", "D3"], "triplet"),
        (["S2", "H2", "D2"], "triplet"),
        (["S3", "H3", "D3", "C4"], "triplet_single"),
        (["S3", "H3", "D3", "C4", "S4"], "triplet_pair"),
        (["S3", "H4", "D5", "C6", "S7"], "straight"),
        (["S10", "HJ", "DQ", "CK", "SA"], "straight"),
        (["S3", "H4", "D5", "C6", "S7", "H8", "D9", "C10", "SJ", "HQ", "DK", "CA"], "straight"),
        (["S3", "H3", "D4", "C4", "S5", "H5"], "pair_straight"),
        (["S3", "H3", "D3", "C4", "S4", "H4"], "plane"),
        (["S3", "H3", "D3", "C4", "S4", "H4", "D5", "C6"], "plane_single"),
        (["S3", "H3", "D3", "C4", "S4", "H4", "D5", "C5", "S6", "H6"], "plane_pair"),
        (["S7", "H7", "D7", "C7"], "bomb"),
        (["BJ", "RJ"], "rocket"),
        (["S7", "H7", "D7", "C7", "S3", "H4"], "four_two"),
        (["S7", "H7", "D7", "C7", "S3", "H3"], "four_two"),
        (["S7", "H7", "D7", "C7", "S3", "H3", "S4", "H4"], "four_two_pair"),
        # 下面这些都不该被认成牌型
        (["S3", "H4"], None),
        (["S3", "H4", "D5", "C6"], None),
        (["HJ", "DQ", "CK", "SA", "S2"], None),
        (["S3", "H3", "D3", "C3", "S3"], None),
        (["S3", "H3", "D4", "C4", "S5", "H6"], None),
        (["S3", "H3", "D3", "C4", "S4", "H4", "D5"], None),
        (["BJ", "RJ", "S3"], None),
        (["S3", "H3", "D3", "C3", "S4", "H4", "D4", "C4"], None),
        ([], None),
    ]
    for cards, wanted in table:
        got = kind_of(cards)
        expect(
            got == wanted,
            f"{cards} 应该认成 {wanted}，实际是 {got}",
        )
    print(f"牌型识别通过：{len(table)} 组牌都认对了。")


def combo(cards: list[str]) -> ddz.Combo:
    parsed = ddz.parse_combo(cards)
    expect(parsed is not None, f"{cards} 应该是合法牌型")
    return parsed


def check_beats() -> None:
    """比大小。"""
    straight5 = combo(["S3", "H4", "D5", "C6", "S7"])
    straight5_high = combo(["H4", "D5", "C6", "S7", "H8"])
    straight6 = combo(["S3", "H4", "D5", "C6", "S7", "H8"])
    pair5 = combo(["S5", "H5"])
    pair3 = combo(["S3", "H3"])
    single_two = combo(["S2"])
    single_ace = combo(["SA"])
    single_joker = combo(["BJ"])
    bomb = combo(["S7", "H7", "D7", "C7"])
    rocket = combo(["BJ", "RJ"])

    expect(ddz.combo_beats(straight5_high, straight5), "同样长的顺子应该比点数")
    expect(not ddz.combo_beats(straight5, straight5_high), "小顺子压不过大顺子")
    expect(not ddz.combo_beats(straight6, straight5), "张数不同的顺子不能比")
    expect(ddz.combo_beats(pair5, pair3), "大对子应该压过小对子")
    expect(ddz.combo_beats(single_two, single_ace), "2 应该比 A 大")
    expect(ddz.combo_beats(single_joker, single_two), "小王应该比 2 大")
    expect(ddz.combo_beats(bomb, straight5), "炸弹应该压过顺子")
    expect(not ddz.combo_beats(straight5, bomb), "顺子压不过炸弹")
    expect(ddz.combo_beats(rocket, bomb), "王炸应该压过炸弹")
    expect(not ddz.combo_beats(bomb, rocket), "炸弹压不过王炸")
    expect(not ddz.combo_beats(rocket, rocket), "王炸不能压王炸")
    expect(ddz.combo_beats(straight5, None), "自己先出牌时随便出")
    print("比大小通过：炸弹、王炸、顺子张数、2 与大小王都判对了。")


def check_deal() -> None:
    game = ddz.new_game("deal", "match", [("1", "甲", False), ("2", "乙", False), ("3", "丙", False)])
    expect(len(game.bottom) == ddz.BOTTOM_SIZE, "底牌应该是 3 张")
    for pid in game.order:
        expect(len(game.players[pid].hand) == ddz.HAND_SIZE, "每家应该 17 张")
    all_cards = [card for player in game.players.values() for card in player.hand] + game.bottom
    expect(len(all_cards) == 54, "三家手牌加底牌应该是 54 张")
    expect(len(set(all_cards)) == 54, "发的牌不能重复")
    ddz.assert_conserved(game)
    print("发牌通过：54 张牌不重不漏，一家 17 张，底牌 3 张。")


def check_bidding() -> None:
    """叫分：轮次、必须叫得更高、叫到 3 分就定下来。"""
    seats = [("1", "甲", False), ("2", "乙", False), ("3", "丙", False)]
    game = ddz.new_game("bid", "match", seats)
    expect(game.bid_turn == "1", "第一次叫分应该从甲开始")
    expect(ddz.bid(game, "2", 1) == "还没轮到你叫分", "没轮到的人不能叫分")
    expect(ddz.bid(game, "1", 4) == "叫分只能是 0 到 3", "分数越界应该被拒绝")

    expect(ddz.bid(game, "1", 1) is None, "甲叫 1 分应该成功")
    expect(game.landlord is None, "还有两家没叫，不该定地主")
    expect(ddz.bid(game, "2", 1) == "要叫就得比 1 分高", "不能叫和别人一样的分")
    expect(ddz.bid(game, "2", 0) is None, "乙可以不叫")
    expect(game.landlord is None, "还有一家没叫，不该定地主")
    expect(ddz.bid(game, "3", 2) is None, "丙叫 2 分应该成功")
    expect(game.landlord == "3", "叫分最高的人当地主")
    expect(game.base == 2, "底分应该等于叫到的分")
    expect(game.phase == "playing", "三家都叫完之后应该进入出牌阶段")

    # 叫到 3 分，后面的人不用再叫
    game = ddz.new_game("bid3", "match", seats)
    expect(ddz.bid(game, "1", 3) is None, "直接叫 3 分应该成功")
    expect(game.landlord == "1", "叫 3 分的人应该当地主")
    expect(game.base == 3, "底分应该等于叫到的分")
    expect(game.phase == "playing", "定下地主后应该进入出牌阶段")
    expect(len(game.players["1"].hand) == ddz.HAND_SIZE + ddz.BOTTOM_SIZE, "地主应该拿走底牌")
    expect(game.turn == "1", "应该由地主先出牌")
    ddz.assert_conserved(game)

    # 三家都不叫：重发，并且换个人先叫
    game = ddz.new_game("pass", "match", seats)
    for pid in ("1", "2", "3"):
        expect(ddz.bid(game, pid, 0) is None, "不叫应该成功")
    expect(game.redeals == 1, "三家都不叫应该重发一次")
    expect(game.phase == "bidding", "重发后回到叫分阶段")
    expect(len(game.players["1"].hand) == ddz.HAND_SIZE, "重发后应该重新拿到 17 张")
    expect(game.bid_turn == "2", "重发后换下一个人先叫")
    ddz.assert_conserved(game)
    print("叫分通过：轮次、叫高分、叫到 3 分、三家不叫重发都对。")


def check_play_rules() -> None:
    """出牌合法性：不是你的回合、牌不在手里、压不过，都要被拒绝。"""
    seats = [("1", "甲", False), ("2", "乙", False), ("3", "丙", False)]
    game = ddz.new_game("play", "match", seats)
    ddz.bid(game, "1", 3)  # 甲当地主，先出牌

    expect(ddz.play(game, "2", ["S3"]) == "还没轮到你", "没轮到的人不能出牌")
    expect(len(game.players["1"].hand) == 20, "被拒绝的出牌不该改手牌")

    first = game.players["1"].hand[0]
    expect(ddz.play(game, "1", [first]) is None, "地主应该能出牌")
    expect(game.players["1"].hand.count(first) == 0, "出掉的牌应该离开手牌")
    expect(game.turn == "2", "出牌后应该轮到下一家")

    expect(ddz.pass_turn(game, "2") is None, "压不过可以不出")
    expect(ddz.pass_turn(game, "3") is None, "第二家也可以不出")
    expect(game.top is None, "两家都不出之后应该开新一轮")
    expect(game.turn == "1", "新一轮应该由上一手出牌的人先出")

    expect(ddz.pass_turn(game, "1") == "这一轮你先出牌，不能不出", "先出牌的人不能不出")
    expect(ddz.play(game, "1", ["NOPE"]) == "有牌不在你的手里", "瞎写的牌要被拒绝")
    expect(ddz.play(game, "1", []) == "请先选牌", "空手出牌要被拒绝")
    both = game.players["1"].hand[:2]
    expect(ddz.play(game, "1", both + [both[0]]) == "同一张牌不能出两次", "同一张牌不能出两次")
    ddz.assert_conserved(game)
    print("出牌规则通过：轮次、手牌、不出、新一轮都判对了。")


def drive_bot(game: ddz.Game) -> None:
    """自检里自己驱动机器人，顺便检查机器人提出的每一步都是合法的。"""
    pid = ddz.current_actor(game)
    player = game.players[pid]
    if game.phase == "bidding":
        problem = ddz.bid(game, pid, ddz._bot_bid(game, player))
    elif game.top is None:
        problem = ddz.play(game, pid, ddz._lead_choice(game, pid))
    else:
        cards = ddz._follow_choice(game, pid)
        problem = ddz.pass_turn(game, pid) if not cards else ddz.play(game, pid, cards)
    expect(problem is None, f"{player.name} 走了非法的一步：{problem}")


def check_bot_plays_are_legal(hand: list[str], target: ddz.Combo | None) -> None:
    """机器人（和「提示」）列出来的每一手，都必须真的能打、真的能压。"""
    for parsed, cards in ddz.find_plays(hand, target):
        expect(all(card in hand for card in cards), "找出来的牌必须都在手里")
        again = ddz.parse_combo(cards)
        expect(again is not None, f"{cards} 应该是合法牌型")
        expect(
            (again.kind, again.main, again.size) == (parsed.kind, parsed.main, parsed.size),
            "找牌时说的牌型和实际对不上",
        )
        expect(ddz.combo_beats(again, target), f"{cards} 压不过 {target}")


def check_hint(hand: list[str], target: ddz.Combo | None) -> None:
    for option in ddz.hint_options(hand, target):
        expect(bool(option["cards"]), "提示不该给出空牌")
        expect(all(card in hand for card in option["cards"]), "提示的牌必须在手里")


def check_find_plays(rounds: int = 400) -> None:
    """拿随机手牌试「找牌」和「提示」：列出来的每一手都必须是真能打的牌。"""
    random.seed(99)
    deck = ddz.all_cards()
    for _ in range(rounds):
        hand = random.sample(deck, random.randint(1, 20))
        target = None
        if random.random() < 0.6:
            pool = ddz.find_plays(hand)
            if pool:
                target = random.choice(pool)[0]
        check_bot_plays_are_legal(hand, target)
        check_hint(hand, target)
    print(f"找牌通过：{rounds} 组随机手牌，找出来的每一手都能打、也都压得住。")


def check_plan_hand() -> None:
    """机器人把一手牌拆成几手时，不能丢牌，拆出来的每一手都得是合法牌型。"""
    random.seed(7)
    deck = ddz.all_cards()
    attached = 0
    for _ in range(1000):
        hand = random.sample(deck, random.randint(1, 20))
        plan = ddz.plan_hand(hand)
        expect(sorted(card for group in plan for card in group) == sorted(hand), f"拆牌丢牌了: {hand}")
        for group in plan:
            parsed = ddz.parse_combo(group)
            expect(parsed is not None, f"拆出了不合法的一手: {group}")
            if parsed.kind in ("triplet_single", "triplet_pair"):
                attached += 1
    expect(attached > 0, "三张带牌的拆法没有生效")
    print(f"拆牌通过：1000 手随机牌不丢不重，三张带牌 {attached} 组。")


def _tactic_game(landlord: str = "lord", mode: str = "match") -> ddz.Game:
    """直接摆一个出牌阶段的残局，只看机器人这一步怎么选。"""
    seats = [("lord", "地主", True), ("farmer1", "农民甲", True), ("farmer2", "农民乙", True)]
    game = ddz.new_game("tactic", mode, seats, shuffle=False)
    game.phase = "playing"
    game.landlord = landlord
    game.top = None
    game.top_pid = None
    game.passes = 0
    game.turn = ""
    for player in game.players.values():
        player.hand = []
        player.played = []
        player.last_play = []
        player.passed = False
        player.played_count = 0
    return game


def check_bot_tactics() -> None:
    """机器人配合、防守和拆牌的几条牌理。"""
    # 队友坐在下家且只剩一张：农民从整手牌里递最小的单牌。
    game = _tactic_game(landlord="lord")
    game.players["farmer1"].hand = ["S3", "H3", "S5", "H9", "S9", "D9", "CK"]
    game.players["farmer2"].hand = ["C4"]
    game.players["lord"].hand = ["S2", "H2", "D2", "C2", "BJ", "RJ"]
    expect(ddz._lead_choice(game, "farmer1") == ["S3"], "下家队友只剩一张，应该递最小的单牌")

    # 对手只剩一张：有对子就不出单，避免把最后一张送走；只能出单时出最大的。
    game = _tactic_game(landlord="farmer2")
    game.players["farmer2"].hand = ["S3", "H4", "S9", "H9", "C2"]
    game.players["lord"].hand = ["C5"]
    game.players["farmer1"].hand = ["SK", "HK", "DK", "CK", "S2", "H2"]
    choice = ddz._lead_choice(game, "farmer2")
    expect(set(choice) == {"S9", "H9"} and len(choice) == 2, "对手剩一张时应该先出对子")
    game.players["farmer2"].hand = ["S3", "H6", "S10", "CA"]
    expect(ddz._lead_choice(game, "farmer2") == ["CA"], "对手剩一张而自己只有单牌时，应该出最大的单张")

    # 对手只剩两张：优先出三张以上的牌，对面两张管不上。
    game = _tactic_game(landlord="farmer2")
    game.players["farmer2"].hand = ["S3", "H4", "S6", "H6", "S9", "H9", "D9", "C10"]
    game.players["lord"].hand = ["C5", "S7"]
    game.players["farmer1"].hand = ["SK", "HK", "DK", "CK"]
    choice = ddz._lead_choice(game, "farmer2")
    expect(ddz.parse_combo(choice).size >= 3, f"对手剩两张时应该先出多张牌，实际 {choice}")

    # 炸弹只用来拦快走完的真正对手：农民不替手牌少的队友着急，地主则要防两个农民。
    game = _tactic_game(landlord="lord")
    game.top = ddz.parse_combo(["SK"])
    game.top_pid = "lord"
    game.players["lord"].hand = ["SA", "HA", "DA", "CA", "S2", "H2", "D2", "C2", "SJ", "HJ"]
    game.players["farmer1"].hand = ["S3", "H3", "D3", "C3", "S4", "S5"]
    game.players["farmer2"].hand = ["C7"]
    expect(ddz._follow_choice(game, "farmer1") is None, "地主牌还多，农民不该因为队友只剩一张就扔炸弹")
    game.players["lord"].hand = ["S2", "H2"]
    expect(ddz._follow_choice(game, "farmer1") == ["S3", "H3", "D3", "C3"], "地主只剩两张，农民应该用炸弹拦住")
    game = _tactic_game(landlord="lord")
    game.top = ddz.parse_combo(["SK"])
    game.top_pid = "farmer1"
    game.players["lord"].hand = ["S3", "H3", "D3", "C3", "S4", "S5"]
    game.players["farmer1"].hand = ["C7"]
    game.players["farmer2"].hand = ["SJ", "HJ", "DJ", "CJ", "S2", "H2"]
    expect(ddz._follow_choice(game, "lord") == ["S3", "H3", "D3", "C3"], "农民只剩一张，地主应该炸")

    # 跟单张不拆对子：宁可出高一点的单牌。
    game = _tactic_game(landlord="lord")
    game.top = ddz.parse_combo(["S4"])
    game.top_pid = "farmer1"
    game.players["lord"].hand = ["S8", "H8", "SJ", "S3"]
    game.players["farmer1"].hand = ["C5", "D5", "S6", "H6"]
    game.players["farmer2"].hand = ["SK", "HK", "DK", "CK"]
    expect(ddz._follow_choice(game, "lord") == ["SJ"], "用单张 J 跟牌，不要把 88 对子拆了")
    print("牌理通过：给队友递牌、防对手走完、地主农民炸弹判断、跟牌不拆对子都对。")


def check_pass_view() -> None:
    """不出之后，view 里不该还挂着这个人上一轮出的牌；top 要带牌型方便网页即时预览。"""
    game = ddz.new_game("view", "solo", [("me", "我", True), ("a", "甲", False), ("b", "乙", False)])
    expect(ddz.bid(game, "me", 3) is None, "叫 3 分应该成功")
    card = game.players["me"].hand[-1]
    expect(ddz.play(game, "me", [card]) is None, "地主先出一张应该成功")
    expect(ddz.pass_turn(game, "a") is None, "农民可以不出")
    expect(game.players["a"].last_play == [] and game.players["a"].passed, "不出之后 last_play 应该清空")
    view = ddz.view_for(game, "me")
    rival = next(item for item in view["others"] if item["name"] == "甲")
    expect(rival["last_play"] == [] and rival["passed"], "不出的人不该还显示旧牌")
    top = view["top"]
    expect(top["kind"] == "single" and top["main"] == ddz.point_of(card) and top["size"] == 1, "top 应该带牌型信息")
    print("视图通过：不出的人不挂旧牌，桌面牌带牌型信息。")


def check_self_play(rounds: int = 30) -> None:
    """三家都是机器人，整局自己走完。检查每局都能结束、牌不丢、分数收支平衡。"""
    random.seed(2026)
    bombs_used = 0
    springs = 0
    for index in range(rounds):
        seats = [("bot1", "甲", True), ("bot2", "乙", True), ("bot3", "丙", True)]
        game = ddz.new_game(f"self{index}", "match", seats)
        steps = 0
        while game.phase != "finished" and steps < 600:
            steps += 1
            pid = ddz.current_actor(game)
            player = game.players[pid]

            # 抽着验一下「找牌」和「提示」，全验太慢。
            if steps % 5 == 0:
                check_bot_plays_are_legal(player.hand, game.top)
                check_hint(player.hand, game.top)

            drive_bot(game)
            ddz.assert_conserved(game)

        expect(game.phase == "finished", f"第 {index} 局没能结束")
        expect(steps < 600, f"第 {index} 局步数太多")
        expect(game.winner_side in ("landlord", "farmers"), "获胜方只能是地主或农民")

        total = sum(ddz.score_for(game, pid) for pid in game.order)
        expect(total == 0, f"第 {index} 局三家分数加起来应该是 0，实际是 {total}")
        bombs_used += game.bombs
        springs += 1 if game.spring else 0

    print(
        f"机器人自走通过：{rounds} 局全部分出胜负，"
        f"共出现 {bombs_used} 个炸弹，{springs} 次春天，三家分数收支平衡。"
    )


def show_one_game() -> None:
    """打印一局的开头，方便肉眼看看日志像不像样。"""
    random.seed(3)
    seats = [("1", "甲", False), ("2", "乙", True), ("3", "丙", True)]
    game = ddz.new_game("show", "solo", seats)
    expect(ddz.bid(game, "1", 2) is None, "甲叫 2 分应该成功")
    ddz.run_bots(game)
    expect(game.landlord is not None, "叫分结束后应该有人当地主")
    expect(game.phase in ("playing", "finished"), "叫分结束后应该进入出牌阶段")
    expect(game.players[game.landlord].hand, "地主手里应该有牌")
    print("一局的开头长这样：")
    for line in game.log[:8]:
        print("  " + line)


def check_counter() -> None:
    """记牌器：自己手里的加打出去的，剩下的就是还没露面的牌。"""
    deck_size = len(ddz.all_cards())
    seats = [("1", "甲", False), ("2", "乙", False), ("3", "丙", False)]
    game = ddz.new_game("counter", "match", seats)

    left = lambda pid: sum(row["left"] for row in ddz.remaining_cards(game, pid))
    expect(left("1") == deck_size - ddz.HAND_SIZE, "开局没露面的牌应该是 54 - 17")
    expect(len(ddz.remaining_cards(game, "1")) == len(ddz.DDZ_RANKS) + 2, "记牌器要列出 13 个点数加两张王")

    expect(ddz.bid(game, "1", 3) is None, "甲叫 3 分应该成功")
    expect(left("1") == deck_size - ddz.HAND_SIZE - ddz.BOTTOM_SIZE, "底牌进了地主手里，记牌器要少 3 张")
    expect(left("2") == deck_size - ddz.HAND_SIZE, "农民看不到地主的底牌，记牌器不该扣")

    before = left("2")
    card = game.players["1"].hand[0]
    expect(ddz.play(game, "1", [card]) is None, "地主应该能出牌")
    expect(left("2") == before - 1, "别人打出来的牌要从记牌器上扣掉")

    # 自己打出去的牌本来就在自己手里，记牌器不该重复扣，剩余张数应该不变。
    mine = sum(row["left"] for row in ddz.remaining_cards(game, "1"))
    expect(mine == deck_size - ddz.HAND_SIZE - ddz.BOTTOM_SIZE, "自己出的牌不该重复扣")
    print("记牌器通过：地主、农民、出牌后的剩余张数都对。")


def main() -> None:
    check_patterns()
    check_beats()
    check_deal()
    check_bidding()
    check_play_rules()
    check_counter()
    check_find_plays()
    check_plan_hand()
    check_bot_tactics()
    check_pass_view()
    check_self_play()
    show_one_game()
    print("斗地主引擎自检通过。")


if __name__ == "__main__":
    main()
