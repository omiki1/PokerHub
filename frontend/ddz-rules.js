// 斗地主牌型的「即时预览」。
//
// 只用来在选牌时立刻告诉玩家：这几张是什么牌型、压不压得住上家。
// 真正的判定仍然在服务器 backend/doudizhu.py，这里算错也绝不会让非法牌生效。
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.DDZRules = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  // 和服务器一致：3 最小，2 比 A 大，小王、大王最大。
  const POINT = { J: 11, Q: 12, K: 13, A: 14, "2": 15, BJ: 16, RJ: 17 };
  const SUITS = "SHDC";
  const RANKS = ["3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A", "2"];

  function pointOf(card) {
    if (typeof card !== "string") return NaN;
    if (card === "BJ") return 16;
    if (card === "RJ") return 17;
    if (!SUITS.includes(card[0])) return NaN;
    const rank = card.slice(1);
    return Object.prototype.hasOwnProperty.call(POINT, rank) ? POINT[rank] : Number(rank);
  }

  function isRealCard(card) {
    if (card === "BJ" || card === "RJ") return true;
    if (typeof card !== "string" || !SUITS.includes(card[0])) return false;
    return RANKS.includes(card.slice(1));
  }

  // 把升序点数切成几段连续的数字。顺子、连对、飞机都靠它。
  function runs(points) {
    const sorted = [...new Set(points)].sort((a, b) => a - b);
    const result = [];
    let current = [];
    for (const point of sorted) {
      if (current.length && point === current[current.length - 1] + 1) current.push(point);
      else {
        if (current.length) result.push(current);
        current = [point];
      }
    }
    if (current.length) result.push(current);
    return result;
  }

  function rankWith(counts, size) {
    for (const [point, count] of counts) if (count === size) return point;
    return 0;
  }

  // 找 length 段连续的三张。2 和王不能进飞机，卡在 A（14）以内。
  function tripletRun(counts, length) {
    const ranks = [...counts.entries()]
      .filter(([point, count]) => count >= 3 && point <= 14)
      .map(([point]) => point);
    for (const run of runs(ranks)) if (run.length >= length) return run.slice(0, length);
    return null;
  }

  function leftover(counts, triplets) {
    const rest = new Map(counts);
    for (const point of triplets) {
      const left = rest.get(point) - 3;
      if (left <= 0) rest.delete(point);
      else rest.set(point, left);
    }
    return rest;
  }

  function sortedValues(counts) {
    return [...counts.values()].sort((a, b) => a - b);
  }

  function sameValues(counts, wanted) {
    const values = sortedValues(counts);
    return values.length === wanted.length && values.every((value, index) => value === wanted[index]);
  }

  function combo(kind, main, size, label) {
    return { kind, main, size, label };
  }

  // 和服务器 parse_combo 同样的判断顺序。
  function parseCombo(cards) {
    if (!Array.isArray(cards) || !cards.length) return null;
    if (cards.some((card) => !isRealCard(card))) return null;
    if (new Set(cards).size !== cards.length) return null;

    const points = cards.map(pointOf).sort((a, b) => a - b);
    const counts = new Map();
    for (const point of points) counts.set(point, (counts.get(point) || 0) + 1);
    const size = cards.length;

    if (size === 2 && points[0] === 16 && points[1] === 17) return combo("rocket", 17, 2, "王炸");
    if (size === 4 && counts.size === 1) return combo("bomb", points[0], 4, "炸弹");
    if (size === 1) return combo("single", points[0], 1, "单张");
    if (size === 2 && counts.size === 1) return combo("pair", points[0], 2, "对子");
    if (size === 3 && counts.size === 1) return combo("triplet", points[0], 3, "三张");
    if (size === 4 && sameValues(counts, [1, 3])) {
      return combo("triplet_single", rankWith(counts, 3), 4, "三带一");
    }
    if (size === 5 && sameValues(counts, [2, 3])) {
      return combo("triplet_pair", rankWith(counts, 3), 5, "三带二");
    }
    if (size === 6) {
      const values = sortedValues(counts);
      const fourWithTwo =
        (values.length === 3 && values[0] === 1 && values[1] === 1 && values[2] === 4) ||
        (values.length === 2 && values[0] === 2 && values[1] === 4);
      if (fourWithTwo) return combo("four_two", rankWith(counts, 4), 6, "四带二");
    }
    if (size === 8 && sameValues(counts, [2, 2, 4])) {
      return combo("four_two_pair", rankWith(counts, 4), 8, "四带两对");
    }

    // 顺子：五张起，点数各不同且连续，不能带 2 和王。
    if (size >= 5 && counts.size === size && Math.max(...points) <= 14) {
      if (runs(points).length === 1) {
        return combo("straight", Math.max(...points), size, `${size} 张顺子`);
      }
    }

    // 连对：三对起。
    if (size >= 6 && size % 2 === 0 && [...counts.values()].every((count) => count === 2)) {
      if (Math.max(...points) <= 14 && runs(points).length === 1) {
        return combo("pair_straight", Math.max(...points), size, `${size / 2} 连对`);
      }
    }

    // 飞机：两段起，纯三张。
    if (size % 3 === 0 && [...counts.values()].every((count) => count === 3)) {
      const length = size / 3;
      if (length >= 2 && Math.max(...points) <= 14 && runs(points).length === 1) {
        return combo("plane", Math.max(...points), size, `${length} 连飞机`);
      }
    }

    if (size % 5 === 0) {
      const length = size / 5;
      if (length >= 2) {
        const triplets = tripletRun(counts, length);
        if (triplets) {
          const wings = leftover(counts, triplets);
          const disjoint = !triplets.some((point) => wings.has(point));
          if (
            wings.size === length &&
            [...wings.values()].every((count) => count === 2) &&
            disjoint
          ) {
            return combo("plane_pair", Math.max(...triplets), size, `${length} 连飞机带对`);
          }
        }
      }
    }

    if (size % 4 === 0) {
      const length = size / 4;
      if (length >= 2) {
        const triplets = tripletRun(counts, length);
        if (triplets) {
          const wings = leftover(counts, triplets);
          const disjoint = !triplets.some((point) => wings.has(point));
          if (wings.size === length && disjoint) {
            return combo("plane_single", Math.max(...triplets), size, `${length} 连飞机带单`);
          }
        }
      }
    }
    return null;
  }

  // 和服务器 combo_beats 一致。target 为空表示先手。
  function comboBeats(comboValue, target) {
    if (!comboValue) return false;
    if (!target) return true;
    if (comboValue.kind === "rocket") return target.kind !== "rocket";
    if (target.kind === "rocket") return false;
    if (comboValue.kind === "bomb" && target.kind !== "bomb") return true;
    if (comboValue.kind !== "bomb" && target.kind === "bomb") return false;
    if (comboValue.kind !== target.kind || comboValue.size !== target.size) return false;
    return comboValue.main > target.main;
  }

  return { pointOf, parseCombo, comboBeats };
});
