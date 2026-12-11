// Run with: node --test tests/*.test.js
const test = require("node:test");
const assert = require("node:assert");
const { sortTopics, pickHero, verdict, CAT_ORDER } = require("../site/logic.js");

const T = (key, category, sort, yes, no, split = 0) => ({ key, category, sort, lean_yes: yes, lean_no: no, split, weighed_in: yes + no + split });

test("questions are grouped by category, in the site's category order, keeping their own order inside a group", () => {
  const out = sortTopics([T("meditation", "Mind & Habits", 9, 9, 1), T("drinking", "Health", 0, 4, 4), T("college", "Money & Career", 5, 4, 2),
    T("sleep", "Health", 10, 7, 2), T("fasting", "Fitness & Diet", 3, 4, 2), T("marriage", "Dating & Relationships", 20, 8, 1)]);
  assert.deepStrictEqual(out.map(t => t.key), ["drinking", "sleep", "fasting", "marriage", "college", "meditation"]);
  assert.deepStrictEqual([...new Set(out.map(t => t.category))], CAT_ORDER);
});

test("a category the site doesn't know yet goes last instead of breaking the order", () => {
  const out = sortTopics([T("x", "Travel", 1, 3, 3), T("drinking", "Health", 0, 4, 4)]);
  assert.deepStrictEqual(out.map(t => t.key), ["drinking", "x"]);
});

test("sorting doesn't change the list it was given", () => {
  const input = [T("b", "Mind & Habits", 1, 1, 1), T("a", "Health", 0, 1, 1)];
  sortTopics(input);
  assert.strictEqual(input[0].key, "b");
});

test("the header shows a spread of results, not five 50/50 splits", () => {
  const topics = [T("hours", "Money & Career", 1, 5, 5), T("business", "Money & Career", 2, 3, 3), T("social", "Mind & Habits", 3, 3, 3),
    T("drinking", "Health", 4, 4, 4), T("news", "Mind & Habits", 5, 0, 9), T("meditation", "Mind & Habits", 6, 9, 1),
    T("passion", "Money & Career", 7, 2, 6), T("death", "Mind & Habits", 8, 8, 0), T("sleep", "Health", 9, 7, 2), T("plants", "Fitness & Diet", 10, 1, 4)];
  const picked = pickHero(topics);
  assert.strictEqual(picked.length, 5);
  assert.strictEqual(new Set(picked).size, 5, "no question twice");
  const pct = picked.map(t => Math.round(100 * t.lean_yes / t.weighed_in));
  assert.strictEqual(pct.filter(p => p === 50).length, 1, `only one even split, got ${pct}`);
  assert.ok(pct.some(p => p <= 10), `a clear no, got ${pct}`);
  assert.ok(pct.some(p => p >= 90), `a clear yes, got ${pct}`);
});

test("the header copes with very few questions, or none", () => {
  assert.deepStrictEqual(pickHero([]), []);
  assert.strictEqual(pickHero([T("a", "Health", 0, 2, 2), T("b", "Health", 1, 3, 0)]).length, 2);
  assert.deepStrictEqual(pickHero([T("empty", "Health", 0, 0, 0)]), []);
});

test("'majority' is only claimed when more than half of those who weighed in are on that side", () => {
  assert.deepStrictEqual(verdict(T("drinking", "Health", 0, 4, 3, 1)), ["Leans yes", "yes"]);       // 4 of 8 is not a majority
  assert.deepStrictEqual(verdict(T("a", "Health", 0, 5, 3, 1)), ["Majority says yes", "yes"]);
  assert.deepStrictEqual(verdict(T("b", "Health", 0, 2, 3, 2)), ["Leans no", "no"]);
  assert.deepStrictEqual(verdict(T("c", "Health", 0, 2, 6)), ["Majority says no", "no"]);
});

test("unanimous and split verdicts", () => {
  assert.deepStrictEqual(verdict(T("a", "Health", 0, 5, 0)), ["Unanimous yes", "yes"]);
  assert.deepStrictEqual(verdict(T("b", "Health", 0, 0, 9)), ["Unanimous no", "no"]);
  assert.deepStrictEqual(verdict(T("c", "Health", 0, 5, 5)), ["Split decision", "tie"]);
  assert.deepStrictEqual(verdict(T("d", "Health", 0, 4, 0, 1)), ["Majority says yes", "yes"]);       // one on the fence: not unanimous
  assert.deepStrictEqual(verdict(T("e", "Health", 0, 0, 0)), ["Split decision", "tie"]);             // nobody yet
});
