import {
  addressFor,
  decodeIndex,
  excerptFor,
  excerptText,
  filtersFor,
  hasFilters,
  hasQuery,
  isApplied,
  liftFilters,
  NO_FILTERS,
  parseQuery,
  passesFilters,
  search,
  statusFor,
} from "./search-core.js";

/** @typedef {import("./search-core.js").Post & { row: HTMLLIElement }} ListedPost */
/** @typedef {import("./search-core.js").Line} Line */
/** @typedef {import("./search-core.js").Filters} Filters */

/**
 * @typedef {object} MenuEntry
 * @property {HTMLAnchorElement} link
 * @property {"tag" | "year"} kind
 * @property {string} value
 * @property {string} id
 * @property {HTMLElement | null} count
 * @property {string} built
 */

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const create = (tag, properties) => Object.assign(document.createElement(tag), properties);

const box = $(".search-box");
const input = $(".search-input", box);
const keyHint = $(".search-key", box);
const searchCount = $(".search-count", box);
const frameLegend = $(".search-frame .legend");
const menus = $$(".filter-menu");
const tagLabel = $(".filter-tag b");
const yearLabel = $(".filter-year b");
const postsCount = $(".posts-count");
const statusLine = $(".posts-card [role=status]");
const list = $(".posts-card ol");
const rows = $$(".post-row", list);
const noMatch = create("p", { className: "no-match", hidden: true, textContent: "No post matches." });

/** @type {ListedPost[]} */
const rowPosts = rows.map((row) => {
  const link = $("a", row);
  return {
    s: decodeURIComponent(link.getAttribute("href").slice(1, -1)),
    t: link.textContent,
    d: row.dataset.year,
    g: row.dataset.tag.split(" ").filter(Boolean),
    l: [],
    row,
  };
});

/** @type {MenuEntry[]} */
const entries = $$(".filter-popover a").map((link) => {
  const id = decodeURIComponent(link.hash.slice(1));
  const kind = link.closest(".filter-year") ? "year" : "tag";
  let value = id;
  if (link.matches(".all")) value = "";
  else if (kind === "year") value = id.slice(1);
  const count = $(".count", link);
  return { link, kind, value, id, count, built: count?.textContent ?? "" };
});

// navigator.userAgentData is Chromium-only; fall back to navigator.platform: https://developer.mozilla.org/en-US/docs/Web/API/Navigator/userAgentData
const onApple = /mac|iphone|ipad/i.test(navigator.userAgentData?.platform || navigator.platform || navigator.userAgent);

const PAUSE_MS = 300;

const openingQuery = new URLSearchParams(location.search).get("q");

const state = {
  /** @type {Filters} */
  filters: NO_FILTERS,
  /** @type {ListedPost[] | null} */
  index: null,
  /** @type {"unsent" | "pending" | "answered"} */
  request: "unsent",
  /** @type {"ArrowDown" | "Enter" | null} */
  pendingKey: null,
  pauseTimer: 0,
  statusText: "",
  statusWaits: false,
  shownBefore: false,
};

const markShown = () => {
  const before = state.shownBefore;
  state.shownBefore = true;
  return before;
};

const requestSent = () => {
  state.request = "pending";
};

/** @param {ListedPost[]} index */
const indexLoaded = (index) => {
  state.index = index;
  state.request = "answered";
};

const requestFailed = (serverAnsweredBadly) => {
  state.request = serverAnsweredBadly ? "answered" : "unsent";
};

/** @param {Filters} filters */
const setFilters = (filters) => {
  state.filters = filters;
};

const holdKey = (key) => {
  state.pendingKey = key;
};

const dropKey = () => {
  state.pendingKey = null;
};

const cancelPause = () => {
  clearTimeout(state.pauseTimer);
  state.pauseTimer = 0;
};

const announce = () => {
  state.statusWaits = false;
  statusLine.textContent = state.statusText;
};

const setStatus = (text) => {
  state.statusText = text;
  if (!state.statusWaits) announce();
};

const holdStatus = (typed) => {
  state.statusWaits = typed;
};

const writeAddress = () => {
  try {
    history.replaceState(null, "", location.pathname + addressFor(input.value, state.filters));
  } catch {
    // WebKit throws SecurityError above 100 replaceState calls per 10s: https://developer.mozilla.org/en-US/docs/Web/API/History/replaceState
  }
};

const endPause = () => {
  cancelPause();
  writeAddress();
  if (state.statusWaits) announce();
};

const restartPause = () => {
  clearTimeout(state.pauseTimer);
  state.pauseTimer = setTimeout(endPause, PAUSE_MS);
};

const setAriaState = (element, name, on) => {
  if (on) element.setAttribute(name, "true");
  else element.removeAttribute(name);
};

const renderMenus = () => {
  for (const entry of entries) setAriaState(entry.link, "aria-current", isApplied(entry, state.filters));
  tagLabel.textContent = state.filters.tags.join(", ");
  yearLabel.textContent = state.filters.year;
};

const markWords = (text, marker) =>
  marker ? text.split(marker).map((part, i) => (i % 2 ? create("mark", { textContent: part }) : part)) : [text];

/**
 * @param {string} path
 * @param {Line} line
 * @param {RegExp} marker
 */
const excerptLink = (path, [text, anchor], marker) => {
  const link = create("a", { className: "excerpt", href: anchor ? `${path}#${anchor}` : path });
  const branch = create("span", { className: "excerpt-branch", textContent: "└" });
  branch.setAttribute("aria-hidden", "true");
  link.append(branch, ...markWords(excerptText(text, marker), marker));
  return link;
};

/**
 * @param {{ post: ListedPost, excerpt: Line | undefined }[]} matches
 * @param {RegExp | null} marker
 * @param {boolean} searching
 */
const renderRows = (matches, marker, searching) => {
  const matchByRow = new Map(matches.map((match) => [match.post.row, match]));
  for (const row of rows) {
    const match = matchByRow.get(row);
    const title = $("a", row);
    row.hidden = searching && !match;
    title.replaceChildren(...markWords(title.textContent, marker));
    $(".excerpt", row)?.remove();
    if (match?.excerpt) row.append(excerptLink(title.getAttribute("href"), match.excerpt, marker));
  }
  // Moving a focused node blurs it under the HTML focus fixup rule: https://html.spec.whatwg.org/multipage/interaction.html#focus-fixup-rule
  const focused = document.activeElement;
  list.append(...(searching ? matches.map((match) => match.post.row) : rows));
  if (list.contains(focused)) focused.focus();
};

const renderCounts = (shown, searching) => {
  const total = rows.length;
  noMatch.hidden = shown > 0;
  searchCount.textContent = searching ? `${shown}/${total}` : "";
  postsCount.textContent = searching ? `${shown} of ${total}` : `${total}`;
  setStatus(statusFor(shown, searching));
};

/** @param {{ post: ListedPost }[]} found */
const renderChoiceCounts = (found) => {
  const withAnyTag = found.filter(({ post }) => passesFilters(post, { ...state.filters, tags: [] }));
  const withAnyYear = found.filter(({ post }) => passesFilters(post, { ...state.filters, year: "" }));
  for (const { link, kind, value, count } of entries) {
    if (!value) continue;
    const shown =
      kind === "year"
        ? withAnyYear.filter((match) => match.post.d.startsWith(value)).length
        : withAnyTag.filter((match) => match.post.g.includes(value)).length;
    count.textContent = `${shown}`;
    setAriaState(link, "aria-disabled", shown === 0 && !link.hasAttribute("aria-current"));
  }
};

const postsFor = (query) => state.index ?? (query.words.length > 0 ? null : rowPosts);

const render = () => {
  renderMenus();
  const query = parseQuery(input.value);
  const posts = postsFor(query);
  if (!posts) return;
  const searching = hasQuery(query) || hasFilters(state.filters);
  const found = search(posts, query);
  const matches = found
    .filter(({ post }) => passesFilters(post, state.filters))
    .map(({ post }) => ({ post, excerpt: excerptFor(post, query.words) }));
  renderRows(matches, query.marker, searching);
  renderCounts(searching ? matches.length : rows.length, searching);
  renderChoiceCounts(found);
};

class IndexUnavailable extends Error {}

/** @returns {Promise<ListedPost[]>} */
const fetchIndex = async () => {
  const response = await fetch("/search.json");
  if (!response.ok) throw new IndexUnavailable();
  let posts;
  try {
    posts = await response.json();
  } catch (error) {
    // WebKit rejects response.json() with a DOMException named SyntaxError: https://developer.mozilla.org/en-US/docs/Web/API/Response/json
    throw error.name === "SyntaxError" ? new IndexUnavailable() : error;
  }
  return decodeIndex(posts, new Map(rowPosts.map(({ s, row }) => [s, row])));
};

/** @param {boolean} serverAnsweredBadly */
const disableSearch = (serverAnsweredBadly) => {
  if (box.hidden) return;
  box.hidden = true;
  frameLegend.textContent = "Filter";
  renderRows([], null, false);
  renderCounts(rows.length, false);
  for (const { link, count, built } of entries) {
    link.removeAttribute("aria-current");
    link.removeAttribute("aria-disabled");
    if (count) count.textContent = built;
  }
  tagLabel.textContent = "";
  yearLabel.textContent = "";
  if (!serverAnsweredBadly) return;
  cancelPause();
  const { tags, year } = state.filters;
  const fragment = tags[0] || (year && `y${year}`) || ($(".posts-card :target") ? "all" : "");
  try {
    history.replaceState(null, "", location.pathname);
  } catch {
    // WebKit throws SecurityError above 100 replaceState calls per 10s: https://developer.mozilla.org/en-US/docs/Web/API/History/replaceState
  }
  if (fragment) location.hash = fragment;
};

const currentFragment = () => {
  const fragment = location.hash.slice(1);
  try {
    return decodeURIComponent(fragment);
  } catch {
    return fragment;
  }
};

const applyFragment = () => {
  const fragment = currentFragment();
  const entry = entries.find((e) => e.id === fragment);
  if (entry) setFilters(filtersFor(entry));
  return entry !== undefined;
};

const showSearch = () => {
  const again = markShown();
  applyFragment();
  if (openingQuery && !again) {
    const lifted = liftFilters(openingQuery, state.filters, entries);
    input.value = lifted.text.trimEnd();
    setFilters(lifted.filters);
  }
  for (const menu of menus) {
    if (menu.contains(document.activeElement)) $("summary", menu).focus();
    menu.open = false;
  }
  box.hidden = false;
  frameLegend.textContent = "Search";
  holdStatus(false);
  render();
  if (again) {
    cancelPause();
    writeAddress();
  }
};

const firstResult = () => $(".post-row:not([hidden]) a", list);

const actOnPendingKey = () => {
  const first = firstResult();
  if (first && state.pendingKey === "Enter") first.click();
  else if (first && state.pendingKey === "ArrowDown") first.focus();
  dropKey();
};

const loadIndex = async () => {
  if (state.request !== "unsent") return;
  requestSent();
  try {
    indexLoaded(await fetchIndex());
  } catch (error) {
    const serverAnsweredBadly = error instanceof IndexUnavailable;
    requestFailed(serverAnsweredBadly);
    dropKey();
    if (serverAnsweredBadly || !postsFor(parseQuery(input.value))) disableSearch(serverAnsweredBadly);
    return;
  }
  if (box.hidden) showSearch();
  else render();
  actOnPendingKey();
};

const update = ({ typed = false } = {}) => {
  dropKey();
  holdStatus(typed);
  render();
  if (!postsFor(parseQuery(input.value))) loadIndex();
  restartPause();
};

const isSearchShortcut = (event) =>
  (onApple ? event.metaKey : event.ctrlKey) &&
  !event.shiftKey &&
  !event.altKey &&
  (/^k$/i.test(event.key) || (event.code === "KeyK" && !/^[a-z]$/i.test(event.key)));

const onEscape = (event) => {
  const openMenu = menus.find((menu) => menu.open);
  if (openMenu) {
    openMenu.open = false;
    if (openMenu.contains(event.target)) $("summary", openMenu).focus();
  } else if (event.target.closest(".search-frame") && !box.hidden) {
    if (input.value) input.value = "";
    else setFilters(NO_FILTERS);
    update();
  } else {
    return;
  }
  event.preventDefault();
};

const onBoxKey = (event) => {
  // Safari can fire keydown with keyCode 229 when isComposing is false during IME composition: https://developer.mozilla.org/en-US/docs/Web/API/Element/keydown_event#ignoring_keydown_during_ime_composition
  const enter = event.key === "Enter" && !event.isComposing && event.keyCode !== 229;
  if (event.key !== "ArrowDown" && !enter) return;
  const listed = postsFor(parseQuery(input.value)) !== null;
  if (event.key === "ArrowDown" && (firstResult() || !listed)) event.preventDefault();
  holdKey(event.key);
  if (listed) actOnPendingKey();
};

list.after(noMatch);
if (onApple) {
  keyHint.textContent = "⌘K";
  input.setAttribute("aria-keyshortcuts", "Meta+K");
}

input.addEventListener("focus", loadIndex);
input.addEventListener("input", () => {
  const lifted = liftFilters(input.value, state.filters, entries);
  if (lifted.text !== input.value) input.value = lifted.text;
  setFilters(lifted.filters);
  update({ typed: true });
});

addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    onEscape(event);
  } else if (isSearchShortcut(event)) {
    if (box.hidden) return;
    event.preventDefault();
    input.focus();
  } else if (event.target === input) {
    onBoxKey(event);
  }
});

addEventListener("click", (event) => {
  const link = event.target.closest(".filters a");
  for (const menu of menus) {
    if (!menu.contains(event.target)) menu.open = false;
  }
  if (link && box.hidden) {
    cancelPause();
    loadIndex();
    return;
  }
  if (!link) return;
  event.preventDefault();
  if (link.hasAttribute("aria-disabled")) return;
  const filter = link.closest(".filter");
  const value = entries.find((entry) => entry.link === link)?.value ?? "";
  if (filter.matches(".filter-year")) setFilters({ ...state.filters, year: value });
  else setFilters({ ...state.filters, tags: value ? [value] : [] });
  $("details", filter).open = false;
  $("summary", filter).focus();
  update();
});

// WebKit focuses an ancestor rather than the clicked link: https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a#clicking_and_focus
addEventListener("focusin", ({ target }) => {
  if (box.hidden) return;
  for (const menu of menus) {
    if (menu.open && !menu.contains(target) && !target.contains(menu)) menu.open = false;
  }
});

addEventListener("hashchange", () => {
  if (!box.hidden && applyFragment()) update();
});

addEventListener("pagehide", () => {
  if (state.pauseTimer) endPause();
  // WebKit resets autocomplete="off" inputs to defaultValue on bfcache restore: https://github.com/WebKit/WebKit/blob/main/Source/WebCore/html/HTMLInputElement.cpp
  input.defaultValue = input.value;
});

addEventListener("pageshow", () => {
  if (box.hidden) loadIndex();
});

applyFragment();
if (openingQuery && parseQuery(openingQuery).words.length > 0) loadIndex();
else showSearch();
