/**
 * @typedef {object} IndexPost
 * @property {string} s slug
 * @property {string} t title
 * @property {string} d date (YYYY-MM-DD)
 * @property {string[]} g tag slugs
 * @property {Section[]} l sections
 */

/** @typedef {[anchor: string, kinds: string, ...texts: string[]]} Section */

/** @typedef {[text: string, anchor: string, kind: 0 | 1 | 2]} Line */

/** @typedef {Omit<IndexPost, "l"> & { l: Line[] }} Post */

/** @typedef {{ tags: string[], year: string }} Filters */

/** @typedef {{ kind: "tag" | "year", value: string }} Choice */

/**
 * @typedef {object} Query
 * @property {RegExp[]} words
 * @property {RegExp | null} marker
 * @property {string[]} tagPrefixes
 * @property {string[]} years
 */

const TITLE_SCORE = 40;
const TAG_SCORE = 30;
const LINE_SCORES = [10, 20, 5];
const MOST_LINES = 5;

/** @type {Filters} */
export const NO_FILTERS = { tags: [], year: "" };

const escapeRegExp = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

const atWordStart = (pattern) => new RegExp(`(?<![\\p{L}\\p{N}])${pattern}`, "iu");

/**
 * @param {string} text
 * @returns {Query}
 */
export const parseQuery = (text) => {
  const words = [];
  const tagPrefixes = [];
  const years = [];
  for (const token of text.toLowerCase().match(/"[^"]*"?|\S+/g) ?? []) {
    if (token.startsWith('"')) {
      const phrase = token.replaceAll('"', "");
      if (phrase) words.push(phrase);
    } else if (token.startsWith("#")) {
      if (token.length > 1) tagPrefixes.push(token.slice(1));
    } else if (/^(19|20)\d\d$/.test(token)) {
      years.push(token);
    } else if (token.length > 1) {
      words.push(token);
    }
  }
  return {
    words: words.map((word) => atWordStart(escapeRegExp(word))),
    marker: words.length > 0 ? atWordStart(`(${words.map(escapeRegExp).join("|")})`) : null,
    tagPrefixes,
    years,
  };
};

/** @param {Query} query */
export const hasQuery = ({ words, tagPrefixes, years }) =>
  words.length > 0 || tagPrefixes.length > 0 || years.length > 0;

/** @param {Filters} filters */
export const hasFilters = ({ tags, year }) => tags.length > 0 || year !== "";

/**
 * @param {Post} post
 * @param {Query} query
 */
export const passesQuery = (post, { tagPrefixes, years }) =>
  (years.length === 0 || years.includes(post.d.slice(0, 4))) &&
  tagPrefixes.every((prefix) => post.g.some((tag) => tag.startsWith(prefix)));

/**
 * @param {Post} post
 * @param {Filters} filters
 */
export const passesFilters = (post, { tags, year }) =>
  (!year || year === post.d.slice(0, 4)) && tags.every((tag) => post.g.includes(tag));

/**
 * @param {Post} post
 * @param {RegExp[]} words
 */
export const scoreOf = (post, words) => {
  let score = 0;
  for (const word of words) {
    let weight = 0;
    if (word.test(post.t)) weight = TITLE_SCORE;
    else if (post.g.some((tag) => word.test(tag))) weight = TAG_SCORE;
    let lines = 0;
    for (const [text, _anchor, kind] of post.l) {
      if (!word.test(text)) continue;
      lines++;
      weight = Math.max(weight, LINE_SCORES[kind]);
    }
    if (weight === 0) return null;
    score += weight + Math.min(lines, MOST_LINES);
  }
  return score;
};

/**
 * @param {Line[]} lines
 * @param {RegExp[]} words
 */
export const bestLine = (lines, words) => {
  let best;
  let bestRank = 0;
  for (const line of lines) {
    const found = words.filter((word) => word.test(line[0])).length;
    if (found === 0) continue;
    const rank = found * 50 + LINE_SCORES[line[2]];
    if (rank > bestRank) {
      best = line;
      bestRank = rank;
    }
  }
  return best;
};

/**
 * @template {Post} P
 * @param {P[]} posts
 * @param {Query} query
 * @returns {{ post: P, score: number }[]}
 */
export const search = (posts, query) => {
  const found = [];
  for (const post of posts) {
    if (!passesQuery(post, query)) continue;
    const score = scoreOf(post, query.words);
    if (score !== null) found.push({ post, score });
  }
  return found.sort((a, b) => b.score - a.score);
};

/**
 * @param {Post} post
 * @param {RegExp[]} words
 */
export const excerptFor = (post, words) =>
  words.every((word) => word.test(post.t)) ? undefined : bestLine(post.l, words);

/**
 * @param {string} text
 * @param {RegExp} marker
 */
export const excerptText = (text, marker) => {
  const line = text.trimStart();
  const first = line.search(marker);
  return first > 30 ? `…${line.slice(first - 20)}` : line;
};

/**
 * @param {Choice} choice
 * @param {Filters} filters
 */
export const isApplied = ({ kind, value }, { tags, year }) => {
  if (kind === "year") return value ? year === value : !year;
  return value ? tags.includes(value) : tags.length === 0;
};

/**
 * @param {Choice} choice
 * @returns {Filters}
 */
export const filtersFor = ({ kind, value }) => {
  if (!value) return NO_FILTERS;
  if (kind === "year") return { ...NO_FILTERS, year: value };
  return { ...NO_FILTERS, tags: [value] };
};

const TYPED_IN_FULL = /(^|\s)(#?)(\S+)(?=\s)/g;

/**
 * @param {string} text
 * @param {Filters} filters
 * @param {Choice[]} choices
 * @returns {{ text: string, filters: Filters }}
 */
export const liftFilters = (text, filters, choices) => {
  let { tags, year } = filters;
  const rest = text.replace(TYPED_IN_FULL, (token, _space, hash, word) => {
    const kind = hash ? "tag" : "year";
    const value = word.toLowerCase();
    if (!choices.some((c) => c.kind === kind && c.value === value)) return token;
    if (kind === "year") year = value;
    else if (!tags.includes(value)) tags = [...tags, value];
    return "";
  });
  return { text: rest.trimStart(), filters: { tags, year } };
};

/**
 * @param {string} words
 * @param {Filters} filters
 */
export const addressFor = (words, { tags, year }) => {
  const text = words.trim();
  if (tags.length === 1 && !year && !text) return `#${tags[0]}`;
  const q = [...tags.map((tag) => `#${tag}`), year]
    .filter(Boolean)
    .map((filter) => `${filter} `)
    .join("");
  return q || text ? `?${new URLSearchParams({ q: q + text })}` : "";
};

/**
 * @param {number} shown
 * @param {boolean} searching
 */
export const statusFor = (shown, searching) => {
  if (!searching) return "";
  return shown === 1 ? "1 post matches" : `${shown} posts match`;
};

/**
 * @template R
 * @param {IndexPost[]} posts
 * @param {Map<string, R>} rows
 * @returns {(Post & { row: R })[]}
 */
export const decodeIndex = (posts, rows) =>
  posts.flatMap(({ l, ...post }) => {
    const row = rows.get(post.s);
    if (!row) return [];
    /** @type {Line[]} */
    const lines = l.flatMap(([anchor, kinds, ...texts]) => texts.map((text, i) => [text, anchor, Number(kinds[i])]));
    return [{ ...post, l: lines, row }];
  });
