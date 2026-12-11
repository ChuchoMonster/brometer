/* Brometer's ordering rules, kept apart from the page so they can be tested (tests/logic.test.js). */
(function (root) {
  const CAT_ORDER = ["Health", "Fitness & Diet", "Dating & Relationships", "Money & Career", "Mind & Habits"];
  const catRank = c => { const i = CAT_ORDER.indexOf(c); return i < 0 ? CAT_ORDER.length : i; };

  /* Every list of questions on the site is grouped by category, in this order. Unknown categories go last. */
  function sortTopics(topics) {
    return [...topics].sort((a, b) => catRank(a.category) - catRank(b.category) || a.category.localeCompare(b.category) || a.sort - b.sort);
  }

  const share = t => t.weighed_in ? t.lean_yes / t.weighed_in : 0;

  /* The rotating header: a spread of results, not five near-ties. One question nearest each target share of "yes"
     (a clear no first, then a strong yes, an even split, a leaning no, a unanimous yes), favouring questions more people have
     weighed in on and avoiding two from the same category. */
  const HERO_TARGETS = [0, 0.85, 0.5, 0.3, 1];
  function pickHero(topics) {
    const picked = [];
    for (const target of HERO_TARGETS) {
      const cost = t => Math.abs(share(t) - target) - 0.02 * t.weighed_in + (picked.some(p => p.category === t.category) ? 0.1 : 0);
      const pool = topics.filter(t => t.weighed_in && !picked.includes(t));
      if (!pool.length) break;
      picked.push(pool.reduce((best, t) => cost(t) < cost(best) ? t : best));
    }
    return picked;
  }

  const api = { CAT_ORDER, sortTopics, pickHero };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else Object.assign(root, api);
})(typeof globalThis !== "undefined" ? globalThis : this);
