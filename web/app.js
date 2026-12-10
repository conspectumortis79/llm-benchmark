let DATA = window.BENCH_DATA || { generated: null, runs: [] };

const I18N = window.LLMBENCH_I18N || { de: {} };
const SUPPORTED_LANGS = ['de', 'en', 'es', 'fr'];
const LOCALES = { de: 'de-DE', en: 'en-US', es: 'es-ES', fr: 'fr-FR' };
const TASK_ART = {
  spring_sync: 'springs',
  umbrella_rain: 'rain',
  fractal_tree: 'tree',
  murmuration: 'boids',
  glacier_melt: 'glacier',
  ant_colony: 'ants',
  py_sheet: 'code',
  py_debug: 'code',
  py_refactor: 'code',
  t_rewrite: 'text',
  t_extract: 'text',
  t_summary: 'text',
  t_lipogram: 'text',
  t_reply: 'text',
  t_edit: 'text',
  php_sheet: 'code',
  php_debug: 'code',
  php_refactor: 'code',
  r_roster: 'reasoning',
  r_knapsack: 'reasoning',
  r_stdout: 'reasoning',
  r_counterexample: 'reasoning',
  r_killer: 'reasoning',
  r_permanent: 'reasoning',
  a_files: 'agents',
  a_records: 'agents',
  a_booking: 'agents',
  c_needle: 'context',
  c_crossref: 'context',
  c_statetrack: 'context'
};
const TASK_TITLE_BY_NAME = {
  'Federn / Schwerpunkt-Animation': 'spring_sync',
  'Regen auf Regenschirm': 'umbrella_rain',
  'Fraktaler Baum': 'fractal_tree',
  'Starenschwarm vs. Habicht': 'murmuration',
  'Gletscher schmilzt': 'glacier_melt',
  'Ameisenkolonie': 'ant_colony',
  'Tabellen-Engine (Build + Feature)': 'py_sheet',
  'Legacy-Debugging Tabellen-Engine': 'py_debug',
  'Refactoring Python (SOLID)': 'py_refactor',
  'Refactoring PHP (SOLID)': 'php_refactor',
  'Refactoring Python (chaotisch → modern, SOLID)': 'py_refactor',
  'Refactoring PHP 5.6 → 8.5 (SOLID)': 'php_refactor',
  'Tabellen-Engine PHP (Build + Feature)': 'php_sheet',
  'Legacy-Debugging PHP Tabellen-Engine': 'php_debug',
  'Dienstplan-Reasoning': 'r_roster',
  'Optimierungs-Reasoning': 'r_knapsack',
  'Programm-Vorhersage': 'r_stdout',
  'Gegenbeispiel-Suche': 'r_counterexample',
  'Killer-Sudoku': 'r_killer',
  'Exaktes Zählproblem': 'r_permanent',
  'Constraint-Rewrite': 't_rewrite',
  'Strukturierte Extraktion': 't_extract',
  'Fakentreue Zusammenfassung': 't_summary',
  'Lipogramm-Deeskalation': 't_lipogram',
  'Thread-Antwort': 't_reply',
  'Minimal-Edit': 't_edit',
  'Filesystem-Reorganisation': 'a_files',
  'Record-Reparatur': 'a_records',
  'Constraint-Buchung': 'a_booking',
  'Multi-Needle-Retrieval': 'c_needle',
  'Cross-Referenz-Auflösung': 'c_crossref',
  'State-Tracking über Changelog': 'c_statetrack'
};
const TASK_GROUPS = [
  { id: 'physics', icon: '⚛', nameKey: 'group.physics', shortKey: 'group.physics.short', base_s: 25, tasks: ['spring_sync', 'umbrella_rain', 'fractal_tree', 'murmuration', 'glacier_melt', 'ant_colony'] },
  { id: 'coding', icon: '⌨', nameKey: 'group.coding', shortKey: 'group.coding.short', live: false, base_s: 35, tasks: ['py_sheet', 'py_debug', 'py_refactor', 'php_sheet', 'php_debug', 'php_refactor'] },
  { id: 'reasoning', icon: '🧠', nameKey: 'group.reasoning', shortKey: 'group.reasoning.short', live: false, base_s: 40, tasks: ['r_roster', 'r_knapsack', 'r_stdout', 'r_counterexample', 'r_killer', 'r_permanent'] },
  { id: 'texting', icon: '✍', nameKey: 'group.texting', shortKey: 'group.texting.short', live: false, base_s: 20, tasks: ['t_rewrite', 't_extract', 't_summary', 't_lipogram', 't_reply', 't_edit'] },
  { id: 'agents', icon: '🛠', nameKey: 'group.agents', shortKey: 'group.agents.short', live: false, base_s: 90, tasks: ['a_files', 'a_records', 'a_booking'] },
  { id: 'context', icon: '📚', nameKey: 'group.context', shortKey: 'group.context.short', live: false, base_s: 150, tasks: ['c_needle', 'c_crossref', 'c_statetrack'] }
];
const GROUP_OF_TASK = {};
for (const group of TASK_GROUPS) for (const id of group.tasks) GROUP_OF_TASK[id] = group.id;
const PALETTE = ['#60a5fa', '#f472b6', '#34d399', '#fbbf24', '#a78bfa', '#f87171', '#22d3ee', '#fb923c', '#a3e635', '#e879f9'];
const QUALITY_WEIGHTS = { functional: 0.6, static: 0.4 };
const MIN_QUALITY_FACTOR = 0.1;
const G_FUNCTION = { i18n: 'compare.gFunktion', rows: ['quality', 'success', 'firstTry', 'corrections'] };
const G_CODE = { i18n: 'compare.gCode', rows: ['codeQuality', 'errorsKloc', 'warningsKloc', 'securityHigh', 'complexity', 'duplication', 'solid'] };
const G_BROWSER = { i18n: 'compare.gBrowser', rows: ['a11y', 'fps', 'longTasks'] };
const G_ECON = { i18n: 'compare.gEcon', rows: ['tokens', 'time', 'speed', 'raw', 'eff', 'rework', 'cost', 'costSuccess'] };
const G_PROCESS = { i18n: 'drawer.gProcess', rows: ['processQuality'] };
const GROUPS = [G_FUNCTION, G_CODE, G_BROWSER, G_ECON];
function isTextLang(lang) {
  return lang === 'reasoning' || lang === 'texting' || lang === 'context' || lang === 'agents';
}

function isTextGroup(group) {
  return group === 'reasoning' || group === 'texting' || group === 'agents' || group === 'context';
}

function metricInfoKey(key) {
  const suffix = isTextGroup(state.group) ? 'Reasoning' : (state.group === 'coding' ? 'Coding' : '');
  if (suffix && ['quality', 'success', 'corrections', 'codeQuality'].includes(key)) return 'metric.' + key + '.info' + suffix;
  return 'metric.' + key + '.info';
}

const GROUPS_CODING = [G_FUNCTION, G_CODE, G_ECON];
const GROUPS_REASONING = [G_FUNCTION, G_PROCESS, G_ECON];
const METRICS = {
  quality: { better: 'high', dec: 0 },
  processQuality: { better: 'high', dec: 0 },
  success: { better: 'high', dec: 0 },
  firstTry: { better: 'high', dec: 0 },
  corrections: { better: 'low', dec: 1 },
  codeQuality: { better: 'high', dec: 0 },
  errorsKloc: { better: 'low', dec: 1 },
  warningsKloc: { better: 'low', dec: 1 },
  securityHigh: { better: 'low', dec: 1 },
  complexity: { better: 'low', dec: 1 },
  duplication: { better: 'low', dec: 1 },
  solid: { better: 'high', dec: 0 },
  a11y: { better: 'low', dec: 1 },
  fps: { better: 'high', dec: 0 },
  longTasks: { better: 'low', dec: 1 },
  tokens: { better: 'low', dec: 0 },
  time: { better: 'low', dec: 1 },
  speed: { better: 'high', dec: 0 },
  raw: { better: 'low', dec: 2, money: true },
  eff: { better: 'low', dec: 2, money: true },
  rework: { better: 'low', dec: 2 },
  cost: { better: 'low', dec: 4, money: true },
  costSuccess: { better: 'low', dec: 4, money: true }
};

function detectLanguage() {
  const stored = localStorage.getItem('llmbench.lang');
  if (SUPPORTED_LANGS.includes(stored)) return stored;
  const code = (navigator.language || 'de').slice(0, 2).toLowerCase();
  return SUPPORTED_LANGS.includes(code) ? code : 'de';
}

let lang = detectLanguage();
let serverInfo = null;

function t(key, vars) {
  const dictionary = I18N[lang] || {};
  const fallback = I18N.de || {};
  let text = dictionary[key] !== undefined ? dictionary[key] : (fallback[key] !== undefined ? fallback[key] : key);
  if (vars) text = String(text).replace(/\{(\w+)\}/g, (match, name) => vars[name] !== undefined ? vars[name] : match);
  return text;
}

function locale() {
  return LOCALES[lang] || LOCALES.de;
}

function taskTitle(task) {
  const id = task.id || TASK_TITLE_BY_NAME[task.title];
  return id && GROUP_OF_TASK[id] ? t('task.' + id) : task.title;
}

function taskTitleByName(name) {
  const id = TASK_TITLE_BY_NAME[name];
  return id ? t('task.' + id) : name;
}

function translateAttemptLabel(label) {
  if (!label) return '';
  const phase = /^Phase (\d+) · (Initial|Korrektur (\d+))$/.exec(label);
  if (phase) return t('task.attemptPhase', { phase: phase[1], rest: phase[2] === 'Initial' ? t('task.attemptInitial') : t('task.attemptCorrection', { index: phase[3] }) });
  if (label === 'Initial') return t('task.attemptInitial');
  if (label === 'läuft') return t('test.statusRunning');
  const match = /^Korrektur (\d+)$/.exec(label);
  if (match) return t('task.attemptCorrection', { index: match[1] });
  return label;
}

function translateRuntimeMessage(message) {
  const text = String(message || '');
  if (text === 'Kein HTML-Code in der Antwort gefunden') return t('error.noHtml');
  if (text === 'Abgebrochen') return t('error.cancelled');
  const timeoutMatch = /^Timeout nach ([\d.]+) min/.exec(text);
  if (timeoutMatch) return t('error.timeout', { min: timeoutMatch[1] });
  const browserTimeout = /^Browser-Check Timeout nach (\d+)s$/.exec(text);
  if (browserTimeout) return t('error.browserTimeout', { seconds: browserTimeout[1] });
  const staticTimeout = /^Statik-Check Timeout nach (\d+)s$/.exec(text);
  if (staticTimeout) return t('error.staticTimeout', { seconds: staticTimeout[1] });
  const checkerTimeout = /^Checker-Timeout nach (\d+)s$/.exec(text);
  if (checkerTimeout) return t('error.checkerTimeout', { seconds: checkerTimeout[1] });
  if (text.startsWith('Kein Chromium/Chrome gefunden')) return t('error.noBrowser');
  return text;
}

function translateServerError(message) {
  const text = String(message || '');
  if (text.startsWith('Kein API-Key konfiguriert')) return t('error.noKey');
  if (text.startsWith('Kein API-Key.')) return t('error.noKeyShort');
  const noKeyProvider = /^Kein API-Key für (.+?) konfiguriert/.exec(text);
  if (noKeyProvider) return t('error.noKeyProvider', { provider: noKeyProvider[1] });
  if (text.startsWith('Unbekannter Anbieter:')) return t('error.unknownProvider', { provider: text.split(':').slice(1).join(':').trim() });
  const ambiguous = /^Modell '(.+)' keinem Anbieter zuordenbar/.exec(text);
  if (ambiguous) return t('error.modelAmbiguous', { model: ambiguous[1] });
  if (text === 'Es läuft bereits ein Test-Job.') return t('error.jobRunning');
  if (text.startsWith('Unbekannte Demo-Modelle:')) return t('error.unknownDemo', { models: text.split(':').slice(1).join(':').trim() });
  if (text.startsWith('Keine Demo-Aufgaben')) return t('error.noDemoTasks');
  if (text === 'Ungültiges JSON') return t('error.invalidJson');
  if (text === 'api_key muss ein String sein') return t('error.keyString');
  return translateRuntimeMessage(text);
}

const state = {
  tab: 'overview',
  closedGroups: new Set(),
  liveTask: null,
  drawer: null,
  dtab: 'result',
  expandedRun: null,
  picked: new Set(),
  search: '',
  keyEdit: null,
  keyDraft: '',
  keyBaseDraft: '',
  keyBaseTouched: false,
  keyChip: null,
  exportFilename: 'llm-benchmark-export.html',
  modelsLoading: false,
  resetArmed: false,
  testBusy: false,
  testError: null,
  job: null,
  lastFinishedJob: null,
  credits: null,
  providerCredits: {},
  providerCreditsLoading: {},
  creditsLoading: false,
  groupsPicked: new Set(TASK_GROUPS.map(g => g.id)),
  group: null,
  opts: { quick: '0', corr: '3', temp: '0.2', timeout: '15' }
};

let allModels = [];
const colorOf = {};
try {
  const storedColors = JSON.parse(localStorage.getItem('llmbench.colors') || 'null');
  if (storedColors && typeof storedColors === 'object') Object.assign(colorOf, storedColors);
} catch {}

function saveColors() {
  localStorage.setItem('llmbench.colors', JSON.stringify(colorOf));
}

function colorFor(model) {
  if (!colorOf[model]) {
    colorOf[model] = PALETTE[Object.keys(colorOf).length % PALETTE.length];
    saveColors();
  }
  return colorOf[model];
}

function refreshModels() {
  allModels = [...new Set(DATA.runs.map(r => r.run.model))].sort();
  let changed = false;
  allModels.forEach((m, i) => {
    if (!colorOf[m]) {
      colorOf[m] = PALETTE[i % PALETTE.length];
      changed = true;
    }
  });
  if (changed) saveColors();
}
refreshModels();

let selected;
try {
  const stored = JSON.parse(localStorage.getItem('llmbench.selected') || 'null');
  selected = new Set(Array.isArray(stored) ? stored : allModels);
} catch {
  selected = new Set(allModels);
}

try {
  const storedGroups = JSON.parse(localStorage.getItem('llmbench.groups') || 'null');
  if (Array.isArray(storedGroups)) state.groupsPicked = new Set(storedGroups.filter(id => TASK_GROUPS.some(g => g.id === id)));
} catch {
  state.groupsPicked = new Set(TASK_GROUPS.map(g => g.id));
}
state.group = localStorage.getItem('llmbench.activeGroup') || null;
try {
  const storedOpts = JSON.parse(localStorage.getItem('llmbench.opts') || 'null');
  if (storedOpts && typeof storedOpts === 'object') state.opts = { ...state.opts, ...storedOpts };
} catch {}

function saveOpts() {
  localStorage.setItem('llmbench.opts', JSON.stringify(state.opts));
}

const SERVED = location.protocol === 'http:' || location.protocol === 'https:';
let serverConfig = null;
let modelCatalog = [];
let catalogError = null;
let catalogWarnings = {};

const PICK_SEP = '::';
const KEY_PLACEHOLDERS = { openrouter: 'sk-or-v1-…', minimax: 'eyJ…', deepseek: 'sk-…', qwen_tokenplan: 'sk-sp-…', glm: 'id.secret…', kimi: 'sk-…' };

function pickKey(m) {
  return (m.provider || 'openrouter') + PICK_SEP + m.id;
}

function splitPick(key) {
  const i = key.indexOf(PICK_SEP);
  return i < 0 ? { provider: 'openrouter', id: key } : { provider: key.slice(0, i), id: key.slice(i + PICK_SEP.length) };
}

function providerName(pid) {
  const list = serverConfig && serverConfig.providers ? serverConfig.providers : [];
  const found = list.find(p => p.id === pid);
  return found ? found.name : pid;
}

function providerHasOpenRouterKey() {
  const list = serverConfig && serverConfig.providers ? serverConfig.providers : [];
  const found = list.find(p => p.id === 'openrouter');
  return !!(found && found.has_key);
}

function pickedUsesOpenRouter() {
  return [...state.picked].some(key => splitPick(key).provider === 'openrouter');
}

function providerOfModel(model) {
  for (let i = DATA.runs.length - 1; i >= 0; i--) {
    const run = DATA.runs[i];
    if (run.run.model === model && run.run.provider) return run.run.provider;
  }
  return null;
}

const $ = id => document.getElementById(id);
const esc = value => String(value ?? '').replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
const fmt = (value, dec = 0) => value === null || value === undefined || Number.isNaN(value) ? '–' : Number(value).toLocaleString(locale(), { minimumFractionDigits: dec, maximumFractionDigits: dec });
const money = (value, dec = 4) => value === null || value === undefined || Number.isNaN(value) ? '–' : '$' + fmt(value, dec);
const mean = values => values.length ? values.reduce((a, b) => a + b, 0) / values.length : null;
const meanDefined = values => mean(values.filter(v => typeof v === 'number' && !Number.isNaN(v)));

function ratingKey(runId, taskId) {
  return 'llmbench.rating.' + runId + '.' + taskId;
}

function getRating(runId, taskId) {
  return Number(localStorage.getItem(ratingKey(runId, taskId)) || 0);
}

function persistSelection() {
  localStorage.setItem('llmbench.selected', JSON.stringify([...selected]));
}

function visibleRuns() {
  return state.group ? groupRuns(state.group) : DATA.runs;
}

function groupRuns(groupId) {
  const scoped = [];
  for (const run of DATA.runs) {
    const tasks = run.tasks.filter(task => GROUP_OF_TASK[task.id] === groupId);
    if (tasks.length) scoped.push({ ...run, tasks });
  }
  return scoped;
}

function groupsWithResults() {
  const present = new Set();
  for (const run of DATA.runs) for (const task of run.tasks) {
    if (GROUP_OF_TASK[task.id]) present.add(GROUP_OF_TASK[task.id]);
  }
  return TASK_GROUPS.filter(g => present.has(g.id));
}

function groupStats(groupId) {
  const runs = activeRuns(groupRuns(groupId));
  const models = [...new Set(runs.map(r => r.run.model))];
  const tasks = runs.flatMap(r => r.tasks);
  const costs = tasks.map(taskCost).filter(v => v !== null);
  return {
    models,
    results: tasks.length,
    factor: meanDefined(models.map(m => modelStats(m, runs).factor)),
    costTotal: costs.length ? costs.reduce((a, b) => a + b, 0) : null,
    avgDuration: meanDefined(runs.map(r => r.tasks.reduce((sum, task) => sum + (task.duration_s || 0), 0))),
    timeouts: tasks.filter(task => /^Timeout nach/.test(task.error || '')).length
  };
}

function selectedTaskIds() {
  return TASK_GROUPS.filter(g => state.groupsPicked.has(g.id)).flatMap(g => g.tasks);
}

const TASK_BASE_S = { r_roster: 120, r_knapsack: 300, r_stdout: 10, r_counterexample: 50, r_killer: 290, r_permanent: 740, t_rewrite: 60, t_extract: 40, t_summary: 45, t_lipogram: 90, t_reply: 45, t_edit: 40, a_files: 120, a_records: 100, a_booking: 60, c_needle: 120, c_crossref: 180, c_statetrack: 240 };

function groupSeconds(groupId) {
  const group = TASK_GROUPS.find(g => g.id === groupId);
  const models = Math.max(1, state.picked.size);
  const perTask = meanDefined(activeRuns(DATA.runs).flatMap(run => run.tasks.filter(task => GROUP_OF_TASK[task.id] === groupId).map(task => task.duration_s)));
  if (perTask !== null) return { seconds: Math.max(1, Math.round(perTask * group.tasks.length * models)), fromHistory: true };
  const baseSum = group.tasks.reduce((sum, id) => sum + (TASK_BASE_S[id] || group.base_s), 0);
  return { seconds: Math.max(1, Math.round(baseSum * models)), fromHistory: false };
}

function groupCardsHtml() {
  return TASK_GROUPS.map(g => {
    const on = state.groupsPicked.has(g.id);
    const est = groupSeconds(g.id);
    const minutes = Math.max(1, Math.ceil(est.seconds / 60));
    const meta = t('group.cardMeta', { tasks: g.tasks.length, min: minutes });
    return '<div class="gcard' + (on ? ' on' : '') + (state.testBusy ? ' locked' : '') + '"' + (state.testBusy ? ' title="' + esc(t('group.locked')) + '"' : '') + '><div class="top"><span class="gico">' + g.icon + '</span>'
      + '<div><div class="gname">' + esc(t(g.nameKey)) + infoIcon(g.tasks.map(id => t('task.' + id)).join('\n')) + '</div><div class="gsub" title="' + esc(t(est.fromHistory ? 'group.timeBasisHistory' : 'group.timeBasisBase')) + '">' + esc(meta) + '</div></div>'
      + '<label class="gswitch"><input type="checkbox" data-gtoggle="' + g.id + '"' + (on ? ' checked' : '') + (state.testBusy ? ' disabled' : '') + '><span class="track"></span></label></div></div>';
  }).join('');
}

function groupSummaryHtml() {
  const tasks = selectedTaskIds().length;
  return t('group.summary', {
    picked: '<strong>' + state.groupsPicked.size + '</strong>',
    total: TASK_GROUPS.length,
    tasks: '<strong>' + tasks + '</strong>'
  });
}

function renderGroupBar(available) {
  const bar = $('group-bar');
  if (!bar) return;
  if (!available.length) {
    bar.hidden = true;
    return;
  }
  bar.hidden = false;
  $('group-tabs').innerHTML = available.map(g => {
    const stats = groupStats(g.id);
    return '<button role="tab" data-gtab="' + g.id + '" aria-selected="' + (g.id === state.group) + '">' + g.icon + ' ' + esc(t(g.nameKey))
      + (stats.factor !== null ? ' <span class="mini">Ø ' + fmt(stats.factor, 0) + ' %</span>' : '') + '</button>';
  }).join('');
  const last = DATA.runs.reduce((max, r) => r.run.timestamp > max ? r.run.timestamp : max, '');
  $('group-side').textContent = t('group.side', { groups: available.length, models: allModels.length, date: last ? new Date(last).toLocaleString(locale()) : '–' });
  const active = available.find(g => g.id === state.group) || available[0];
  const stats = groupStats(active.id);
  const v = value => '<span class="v">' + value + '</span>';
  $('group-meta').innerHTML = '<span class="t">' + active.icon + ' ' + esc(t(active.nameKey)) + '</span>'
    + '<span>' + t('group.metaTasks', { count: v(active.tasks.length) }) + '</span>'
    + '<span>' + t('group.metaModels', { count: v(stats.models.length) }) + '</span>'
    + '<span>' + t('group.metaResults', { count: v(stats.results) }) + '</span>'
    + '<span>' + t('group.metaCost', { cost: v(esc(money(stats.costTotal, 2))) }) + '</span>'
    + '<span>' + t('group.metaTime', { time: v(esc(fmt(stats.avgDuration, 0)) + ' s') }) + '</span>'
    + (stats.timeouts ? '<span class="meta-warn">' + t('group.metaTimeouts', { count: v(stats.timeouts) }) + '</span>' : '');
}

function okTasks(run) {
  return run.tasks.filter(task => !task.error && typeof task.quality === 'number');
}

function taskCost(task) {
  return task.cost && task.cost.usd !== null && task.cost.usd !== undefined ? task.cost.usd : null;
}

function taskQualityFactor(task) {
  if (task.error === 'Abgebrochen') return null;
  if (task.error) return 0;
  const functional = typeof task.quality === 'number' ? task.quality / 100 : null;
  const staticQuality = typeof task.static_quality === 'number' ? task.static_quality / 100 : null;
  if (functional === null && staticQuality === null) return null;
  const factor = functional !== null && staticQuality !== null
    ? QUALITY_WEIGHTS.functional * functional + QUALITY_WEIGHTS.static * staticQuality
    : (functional !== null ? functional : staticQuality);
  return Math.max(MIN_QUALITY_FACTOR, Math.min(1, factor));
}

function taskEconomics(task) {
  const qualityFactor = taskQualityFactor(task);
  const cost = taskCost(task);
  const tokens = task.tokens && typeof task.tokens.total === 'number' ? task.tokens.total : null;
  const rawCostPerMtok = cost !== null && tokens > 0 ? (cost / tokens) * 1000000 : null;
  return {
    qualityFactor,
    rawCostPerMtok,
    effectiveCostPerMtok: rawCostPerMtok !== null && qualityFactor !== null ? rawCostPerMtok / qualityFactor : null,
    effectiveCostPerTask: cost !== null && qualityFactor !== null ? cost / qualityFactor : null,
    reworkFactor: qualityFactor !== null ? 1 / qualityFactor : null
  };
}

function economics(tasks) {
  const factorTasks = tasks.filter(task => taskQualityFactor(task) !== null);
  const costTasks = tasks.filter(task => taskCost(task) !== null);
  const tokenCostTasks = costTasks.filter(task => task.tokens && task.tokens.total > 0);
  const totalCost = costTasks.reduce((sum, task) => sum + taskCost(task), 0);
  const costTokens = tokenCostTasks.reduce((sum, task) => sum + task.tokens.total, 0);
  const qualityFactor = factorTasks.length ? mean(factorTasks.map(taskQualityFactor)) : null;
  const successCount = tasks.filter(task => task.success).length;
  const rawCostPerMtok = costTokens > 0 ? (totalCost / costTokens) * 1000000 : null;
  return {
    qualityFactor,
    qualityFactorFull: tasks.length > 0 && tasks.every(task => typeof task.static_quality === 'number'),
    rawCostPerMtok,
    effectiveCostPerMtok: rawCostPerMtok !== null && qualityFactor !== null ? rawCostPerMtok / qualityFactor : null,
    reworkFactor: qualityFactor !== null ? 1 / qualityFactor : null,
    costPerSuccess: successCount > 0 && costTasks.length > 0 ? totalCost / successCount : null,
    costTotal: totalCost || null,
    costEstimated: costTasks.some(task => task.cost && task.cost.estimated),
    costComplete: tasks.length > 0 && tasks.every(task => taskCost(task) !== null)
  };
}

function activeRuns(runs) {
  return runs.filter(r => !r.run.aborted);
}

function modelStats(model, runs) {
  const modelRuns = activeRuns(runs).filter(r => r.run.model === model);
  const allTasks = modelRuns.flatMap(run => run.tasks);
  const tasks = allTasks.map(task => task.error ? { ...task, quality: 0, static_quality: 0, success: false, first_try: false, corrections: task.corrections || 0, tokens: task.tokens || { total: 0 }, tokens_per_s: task.tokens_per_s || 0, duration_s: task.duration_s || 0 } : task);
  const econ = economics(tasks);
  const factorEcon = economics(allTasks);
  return {
    model,
    runCount: modelRuns.length,
    taskCount: tasks.length,
    quality: mean(tasks.map(task => task.quality)),
    codeQuality: meanDefined(tasks.map(task => task.static_quality)),
    errorsKloc: meanDefined(tasks.map(task => task.static?.density?.errors_per_kloc)),
    warningsKloc: meanDefined(tasks.map(task => task.static?.density?.warnings_per_kloc)),
    securityHigh: meanDefined(tasks.map(task => task.static?.security_high)),
    complexity: meanDefined(tasks.map(task => task.static?.complexity?.warnings)),
    duplication: meanDefined(tasks.map(task => task.static?.duplication?.percent)),
    a11y: meanDefined(tasks.map(task => task.a11y ? (task.a11y.critical || 0) + (task.a11y.serious || 0) : undefined)),
    fps: meanDefined(tasks.map(task => task.fps)),
    longTasks: meanDefined(tasks.map(task => task.performance?.long_tasks)),
    success: tasks.length ? (tasks.filter(task => task.success).length / tasks.length) * 100 : null,
    firstTry: tasks.length ? (tasks.filter(task => task.first_try).length / tasks.length) * 100 : null,
    corrections: mean(tasks.map(task => task.corrections)),
    tokens: mean(tasks.map(task => task.tokens?.total || 0)),
    tokensTotal: tasks.reduce((sum, task) => sum + (task.tokens?.total || 0), 0),
    timeTotal: tasks.reduce((sum, task) => sum + (task.duration_s || 0), 0),
    time: mean(tasks.map(task => task.duration_s)),
    speed: mean(tasks.map(task => task.tokens_per_s)),
    raw: econ.rawCostPerMtok,
    eff: factorEcon.effectiveCostPerMtok,
    rework: factorEcon.reworkFactor,
    cost: mean(tasks.map(taskCost).filter(v => v !== null)),
    costTotal: econ.costTotal,
    costSuccess: factorEcon.costPerSuccess,
    factor: factorEcon.qualityFactor !== null ? factorEcon.qualityFactor * 100 : null,
    qualityFactorFull: factorEcon.qualityFactorFull,
    costComplete: econ.costComplete,
    costEstimated: econ.costEstimated,
    solid: meanDefined(tasks.map(task => task.solid_task ? task.static?.scores?.solid : undefined)),
    processQuality: meanDefined(tasks.map(task => isTextLang(task.lang) ? task.static_quality : undefined))
  };
}

function latestAnyTask(model, taskId, runs) {
  let found = null;
  for (const run of runs) {
    if (run.run.model !== model) continue;
    const task = run.tasks.find(task => task.id === taskId);
    if (task) found = { run, task };
  }
  return found;
}

function latestTask(model, taskId, runs) {
  let found = null;
  for (const run of runs) {
    if (run.run.model !== model) continue;
    const task = run.tasks.find(task => task.id === taskId);
    if (task && !task.error) found = { run, task };
  }
  return found;
}

function taskCatalog() {
  const seen = {};
  const list = [];
  for (const run of visibleRuns()) {
    for (const task of run.tasks) {
      if (!seen[task.id]) {
        seen[task.id] = true;
        list.push({ id: task.id, title: taskTitle(task) });
      }
    }
  }
  return list;
}

function infoIcon(text) {
  return '<span class="info" tabindex="0">i<span class="tip">' + esc(text) + '</span></span>';
}

let activeTip = null;

function hideTip() {
  if (activeTip) {
    activeTip.style.display = '';
    activeTip.style.left = '';
    activeTip.style.top = '';
    if (activeTip._origin) activeTip._origin.appendChild(activeTip);
    activeTip = null;
  }
}

function showTip(icon) {
  const tip = icon._tip || icon.querySelector('.tip');
  if (!tip) return;
  hideTip();
  icon._tip = tip;
  tip._origin = icon;
  document.body.appendChild(tip);
  tip.style.display = 'block';
  tip.style.left = '0px';
  tip.style.top = '0px';
  const ir = icon.getBoundingClientRect();
  const tr = tip.getBoundingClientRect();
  let left = ir.left - 8;
  let top = ir.top - tr.height - 8;
  if (left + tr.width > innerWidth - 8) left = innerWidth - 8 - tr.width;
  if (left < 8) left = 8;
  if (top < 8) top = ir.bottom + 8;
  if (top + tr.height > innerHeight - 8) top = innerHeight - 8 - tr.height;
  if (top < 8) top = 8;
  tip.style.left = left + 'px';
  tip.style.top = top + 'px';
  activeTip = tip;
}

document.addEventListener('mouseover', event => {
  const icon = event.target.closest('.info');
  if (icon) showTip(icon);
  else if (!event.target.closest('.tip')) hideTip();
});
document.addEventListener('focusin', event => {
  const icon = event.target.closest('.info');
  if (icon) showTip(icon);
});
document.addEventListener('focusout', event => {
  if (event.target.closest('.info')) hideTip();
});
document.addEventListener('scroll', () => {
  if (activeTip) hideTip();
}, true);

function metricSuffix(key, stats, value) {
  if (value === null || value === undefined) return '';
  const marks = [];
  if (['eff', 'rework'].includes(key) && !stats.qualityFactorFull) marks.push('*');
  if (['cost', 'raw', 'eff', 'costSuccess'].includes(key) && !stats.costComplete) marks.push('*');
  if (['cost', 'raw', 'eff', 'costSuccess'].includes(key) && stats.costEstimated) marks.push('~');
  return marks.join('');
}

function visibleModels() {
  const runs = activeRuns(visibleRuns());
  return allModels.filter(m => selected.has(m) && runs.some(r => r.run.model === m));
}

function renderChips() {
  $('chips').innerHTML = allModels.map(model =>
    '<button class="chip" style="--c:' + colorFor(model) + '" data-model="' + esc(model) + '" aria-pressed="' + selected.has(model) + '"' + (providerOfModel(model) ? ' title="' + esc(providerOfModel(model)) + '"' : '') + '><span class="dot"></span>' + esc(model) + (DATA.runs.some(r => r.run.model === model && r.run.demo) ? ' · ' + t('controls.demo') : '') + '</button>'
  ).join('');
}

function renderCallouts(models, statsMap) {
  const stats = models.map(m => statsMap[m]);
  const withFactor = stats.filter(s => s.factor !== null);
  const withEff = stats.filter(s => s.eff !== null);
  const withSpeed = stats.filter(s => s.speed !== null);
  if (!withFactor.length && !withEff.length && !withSpeed.length) {
    $('callouts').innerHTML = '';
    return;
  }
  const bestQuality = withFactor.sort((a, b) => b.factor - a.factor)[0];
  const bestPrice = withEff.sort((a, b) => a.eff - b.eff)[0];
  const bestSpeed = withSpeed.sort((a, b) => b.speed - a.speed)[0];
  const items = [];
  if (bestQuality) items.push({ c: colorFor(bestQuality.model), k: t('overview.calloutQuality'), v: bestQuality.model, d: t('overview.dQuality', { pct: fmt(bestQuality.factor, 0), price: money(bestQuality.eff, 2) }) });
  if (bestPrice) items.push({ c: colorFor(bestPrice.model), k: t('overview.calloutPrice'), v: bestPrice.model, d: t('overview.dPrice', { price: money(bestPrice.eff, 2), pct: fmt(bestPrice.factor, 0) }) });
  if (bestSpeed) items.push({ c: colorFor(bestSpeed.model), k: t('overview.calloutSpeed'), v: bestSpeed.model, d: t('overview.dSpeed', { speed: fmt(bestSpeed.speed, 0), time: fmt(bestSpeed.time, 0) }) });
  $('callouts').innerHTML = items.map(x => '<div class="callout" style="--c:' + x.c + '"><div class="k">' + esc(x.k) + '</div><div class="v">' + esc(x.v) + '</div><div class="d">' + esc(x.d) + '</div></div>').join('');
}

function renderLeaderboard(models, statsMap) {
  const sorted = models.map(m => statsMap[m]).sort((a, b) => (b.factor ?? -1) - (a.factor ?? -1));
  const effValues = sorted.map(s => s.eff).filter(v => v !== null);
  const bestEff = effValues.length ? Math.min(...effValues) : null;
  $('leaderboard').innerHTML = sorted.map((s, i) =>
    '<div class="lb-row" style="--c:' + colorFor(s.model) + '">'
    + '<div class="lb-rank">' + (i + 1) + '</div>'
    + '<div><div class="lb-name"><span class="dot"></span>' + esc(s.model) + (providerOfModel(s.model) ? ' <span class="prov-tag">' + esc(providerOfModel(s.model)) + '</span>' : '') + (DATA.runs.some(r => r.run.model === s.model && r.run.demo) ? ' <span class="tag">' + t('controls.demo') + '</span>' : '') + '</div>'
    + '<div class="lb-sub"><span>' + t('metric.quality.label') + infoIcon(t(metricInfoKey('quality'))) + ' <b>' + fmt(s.quality, 0) + ' %</b></span><span>' + t(isTextGroup(state.group) ? 'metric.processQuality.label' : 'metric.codeQuality.label') + infoIcon(t(isTextGroup(state.group) ? 'metric.processQuality.info' : metricInfoKey('codeQuality'))) + ' <b>' + fmt(isTextGroup(state.group) ? s.processQuality : s.codeQuality, 0) + ' %</b></span><span>' + t('metric.eff.label') + infoIcon(t('metric.eff.info')) + ' <b>' + money(s.eff, 2) + '</b>' + (s.eff !== null && s.eff === bestEff ? ' <span class="best-mark">✓</span>' : '') + '</span><span>' + t('metric.rework.label') + infoIcon(t('metric.rework.info')) + ' <b>' + fmt(s.rework, 2) + ' x</b></span><span>' + t('overview.tokensSum') + infoIcon(t('overview.tokensSumInfo')) + ' <b>' + fmt(s.tokensTotal) + '</b></span><span>' + t('metric.speed.label') + infoIcon(t('metric.speed.info')) + ' <b>' + fmt(s.speed, 0) + ' Tok/s</b></span></div></div>'
    + '<div class="lb-score"><div class="big">' + (s.factor !== null ? fmt(s.factor, 0) + ' %' : '–') + '</div><div class="cap">' + esc(t('overview.lbCap')) + infoIcon(t('overview.factorInfo')) + '</div></div>'
    + '</div>'
  ).join('') || '<div class="empty">' + esc(t('common.empty')) + '</div>';
}

function renderScatter(models, statsMap) {
  const points = models.map(m => statsMap[m]).filter(s => s.factor !== null && s.tokensTotal > 0);
  if (!points.length) {
    $('scatter').innerHTML = '<div class="empty">' + esc(t('overview.empty')) + '</div>';
    return;
  }
  const W = 560, H = 340, R = 16, T = 16, B = 44;
  const xMin = Math.min(60, Math.floor(Math.min(...points.map(p => p.factor)) / 10) * 10);
  const xMax = 100;
  const yMax = Math.max(...points.map(p => p.tokensTotal)) * 1.25;
  const rawStep = yMax / 4;
  const mag = 10 ** Math.floor(Math.log10(rawStep));
  const norm = rawStep / mag;
  const step = (norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 5 ? 5 : 10) * mag;
  const yTicks = [];
  for (let v = 0; v <= yMax; v += step) yTicks.push(v);
  const tickWidth = Math.max(...yTicks.map(v => fmt(v, 0).length)) * 6.2;
  const L = Math.ceil(tickWidth + 34);
  const x = f => L + ((f - xMin) / (xMax - xMin)) * (W - L - R);
  const y = v => T + (1 - v / yMax) * (H - T - B);
  let s = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc(t('overview.scatterTitle')) + '">';
  if (xMax >= 90) {
    s += '<rect x="' + x(90) + '" y="' + y(yMax / 2) + '" width="' + (W - R - x(90)) + '" height="' + (H - B - y(yMax / 2)) + '" fill="rgba(52,211,153,.09)" stroke="rgba(52,211,153,.35)" stroke-dasharray="4 4"></rect>';
    s += '<text x="' + (W - R - 6) + '" y="' + (H - B - 8) + '" text-anchor="end" fill="#34d399">' + esc(t('overview.target')) + '</text>';
  }
  for (let tick = xMin; tick <= xMax; tick += 10) {
    s += '<line x1="' + x(tick) + '" y1="' + T + '" x2="' + x(tick) + '" y2="' + (H - B) + '" stroke="#232a45"></line>';
    s += '<text x="' + x(tick) + '" y="' + (H - B + 16) + '" text-anchor="middle">' + tick + ' %</text>';
  }
  for (const v of yTicks) {
    s += '<line x1="' + L + '" y1="' + y(v) + '" x2="' + (W - R) + '" y2="' + y(v) + '" stroke="#232a45"></line>';
    s += '<text x="' + (L - 8) + '" y="' + (y(v) + 4) + '" text-anchor="end">' + fmt(v, 0) + '</text>';
  }
  s += '<text class="axis-title" x="' + ((L + W - R) / 2) + '" y="' + (H - 6) + '" text-anchor="middle">' + esc(t('overview.axisX')) + '</text>';
  s += '<text class="axis-title" transform="rotate(-90 12 ' + ((T + H - B) / 2) + ')" x="12" y="' + ((T + H - B) / 2) + '" text-anchor="middle">' + esc(t('overview.axisY')) + '</text>';
  const obstacles = points.map(p => {
    const cx = x(p.factor), cy = y(p.tokensTotal);
    return { left: cx - 10, right: cx + 10, top: cy - 10, bottom: cy + 10 };
  });
  obstacles.push({ left: W - R - 6 - t('overview.target').length * 6.2, right: W - R - 6, top: H - B - 20, bottom: H - B - 6 });
  const placed = [];
  const ordered = [...points].sort((a, b) => y(a.tokensTotal) - y(b.tokensTotal));
  for (const p of ordered) {
    const cx = x(p.factor), cy = y(p.tokensTotal), r = 10;
    s += '<circle cx="' + cx + '" cy="' + cy + '" r="' + r.toFixed(1) + '" fill="' + colorFor(p.model) + '" fill-opacity=".28" stroke="' + colorFor(p.model) + '" stroke-width="2"><title>' + esc(p.model) + ': ' + fmt(p.factor, 0) + ' %, ' + fmt(p.tokensTotal) + ' Tokens, ' + money(p.costTotal, 4) + ', ' + fmt(p.timeTotal, 0) + ' s</title></circle>';
    const label = p.model.split('/').pop() + ' · ' + money(p.costTotal, 4) + ' · ' + fmt(p.timeTotal, 0) + ' s';
    const w = label.length * 6.2, h = 14;
    const candidates = [
      { left: cx - w / 2, top: cy - r - 8 - h, anchor: 'middle' },
      { left: cx - w / 2, top: cy + r + 8, anchor: 'middle' },
      { left: cx + r + 6, top: cy - h / 2, anchor: 'start' },
      { left: cx - r - 6 - w, top: cy - h / 2, anchor: 'end' }
    ];
    let best = null, bestScore = Infinity;
    for (const c of candidates) {
      const left = Math.min(Math.max(c.left, L + 2), W - R - 2 - w);
      const top = Math.min(Math.max(c.top, T + 2), H - B - 2 - h);
      const rect = { left: left - 3, right: left + w + 3, top: top - 3, bottom: top + h + 3 };
      let score = 0;
      for (const o of obstacles.concat(placed)) {
        const ox = Math.max(0, Math.min(rect.right, o.right) - Math.max(rect.left, o.left));
        const oy = Math.max(0, Math.min(rect.bottom, o.bottom) - Math.max(rect.top, o.top));
        score += ox * oy;
      }
      if (score < bestScore) {
        bestScore = score;
        best = { rect, left, top, anchor: c.anchor };
      }
      if (score === 0) break;
    }
    placed.push(best.rect);
    const ax = best.anchor === 'middle' ? best.left + w / 2 : best.anchor === 'start' ? best.left : best.left + w;
    s += '<text x="' + ax + '" y="' + (best.top + h - 3) + '" text-anchor="' + best.anchor + '" fill="' + colorFor(p.model) + '">' + esc(label) + '</text>';
  }
  s += '</svg>';
  $('scatter').innerHTML = s;
}

function renderCompare(models) {
  if (!models.length) {
    $('compare').innerHTML = '<tr><td class="empty">' + esc(t('compare.empty')) + '</td></tr>';
    return;
  }
  const runs = visibleRuns();
  const statsMap = {};
  for (const m of models) statsMap[m] = modelStats(m, runs);
  let html = '<thead><tr><th>' + esc(t('compare.colMetric')) + '</th>' + models.map(m => '<th class="num" style="--c:' + colorFor(m) + '"><span class="dot"></span>' + esc(m) + '</th>').join('') + '</tr></thead><tbody>';
  for (const group of (isTextGroup(state.group) ? GROUPS_REASONING : (state.group === 'coding' ? GROUPS_CODING : GROUPS))) {
    const rows = group.rows;
    if (!rows.length) continue;
    const closed = state.closedGroups.has(group.i18n);
    html += '<tr class="group-row" data-group="' + esc(group.i18n) + '"><td colspan="' + (models.length + 1) + '"><span class="chev">' + (closed ? '▸' : '▾') + '</span>' + esc(t(group.i18n)) + '</td></tr>';
    if (closed) continue;
    for (const key of rows) {
      const met = METRICS[key];
      const values = models.map(m => statsMap[m][key]);
      const defined = values.filter(v => v !== null && v !== undefined);
      const best = defined.length ? (met.better === 'high' ? Math.max(...defined) : Math.min(...defined)) : null;
      const max = Math.max(...defined.map(v => Math.abs(v)), 0);
      html += '<tr><td><span class="metric-label">' + esc(t('metric.' + key + '.label')) + '</span><span class="metric-unit">' + esc(t('metric.' + key + '.unit')) + '</span>' + infoIcon(t(metricInfoKey(key))) + '</td>';
      html += models.map((m, i) => {
        const v = values[i];
        const isBest = v !== null && v !== undefined && best !== null && Math.abs(v - best) < 1e-9;
        const text = met.money ? money(v, met.dec) : fmt(v, met.dec);
        const width = max > 0 && v !== null && v !== undefined ? Math.max(2, (Math.abs(v) / max) * 100) : 0;
        return '<td class="num' + (isBest ? ' best' : '') + '" style="--c:' + colorFor(m) + '">' + text + metricSuffix(key, statsMap[m], v) + (isBest ? ' ✓' : '') + '<span class="bar" style="width:' + width.toFixed(0) + '%"></span></td>';
      }).join('');
      html += '</tr>';
    }
  }
  html += '</tbody>';
  $('compare').innerHTML = html;
}

function thumbHTML(task) {
  if (task.shots && task.shots.a) {
    return '<div class="thumb"><img loading="lazy" src="' + esc(task.shots.a) + '" alt="' + esc(t('task.screenshotAlt')) + '"></div>';
  }
  return '<div class="thumb art-' + (TASK_ART[task.id] || 'springs') + '"></div>';
}

function renderMatrix(models, runs) {
  runs = activeRuns(runs);
  const taskOrder = [];
  const titles = {};
  for (const run of runs) {
    for (const task of run.tasks) {
      if (!titles[task.id]) {
        titles[task.id] = taskTitle(task);
        taskOrder.push(task.id);
      }
    }
  }
  let html = '<thead><tr><th>' + esc(t('live.task')) + '</th>' + models.map(m => '<th style="--c:' + colorFor(m) + '"><span class="dot"></span>' + esc(m) + '</th>').join('') + '</tr></thead><tbody>';
  for (const taskId of taskOrder) {
    html += '<tr><td class="task-cell"><div class="t">' + esc(titles[taskId]) + '</div><div class="d">' + esc(t(GROUP_OF_TASK[taskId] ? 'task.desc.' + taskId : 'tasks.sub')) + '</div></td>';
    html += models.map(m => {
      const found = latestTask(m, taskId, runs);
      if (!found) {
        const any = latestAnyTask(m, taskId, runs);
        if (any && any.task.error) {
          const isTimeout = /^Timeout nach/.test(any.task.error);
          return '<td style="--c:' + colorFor(m) + '"><button class="mcell mcell-err" data-run="' + esc(any.run.run.id) + '" data-task="' + esc(any.task.id) + '" title="' + esc(any.task.error) + '">'
            + '<div class="thumb art-timeout">' + (isTimeout ? '⏱' : '✗') + '</div>'
            + '<div class="mline"><span class="qnum err">' + esc(t(isTimeout ? 'task.timeout' : 'task.failed')) + '</span><span class="mark-fail">✗</span></div>'
            + '<div class="mmeta"><span>' + esc(t('task.notRun')) + '</span></div>'
            + '</button></td>';
        }
        return '<td style="color:var(--muted)">–</td>';
      }
      const { run, task } = found;
      const ok = task.success;
      const tecon = taskEconomics(task);
      return '<td style="--c:' + colorFor(m) + '"><button class="mcell" data-run="' + esc(run.run.id) + '" data-task="' + esc(task.id) + '">'
        + thumbHTML(task)
        + '<div class="mline"><span class="qnum">' + task.quality + ' %</span><span class="' + (ok ? 'mark-ok' : 'mark-fail') + '">' + (ok ? '✓' : '✗') + '</span></div>'
        + '<div class="mmeta"><span>' + t('task.tokensShort', { count: fmt(task.tokens.total) }) + infoIcon(t('metric.tokens.info')) + '</span><span>' + fmt(task.duration_s, 0) + ' s' + infoIcon(t('metric.time.info')) + '</span><span>' + t(isTextLang(task.lang) ? 'task.processShort' : 'task.codeShort', { value: typeof task.static_quality === 'number' ? task.static_quality : '–' }) + infoIcon(t(isTextLang(task.lang) ? 'metric.processQuality.info' : metricInfoKey('codeQuality'))) + '</span>' + (tecon.effectiveCostPerMtok !== null ? '<span>' + (task.cost && task.cost.estimated ? '~' : '') + money(tecon.effectiveCostPerMtok, 2) + '/Mtok' + infoIcon(t('metric.eff.info')) + '</span>' : '') + '</div>'
        + '</button></td>';
    }).join('');
    html += '</tr>';
  }
  html += '</tbody>';
  $('matrix').innerHTML = html;
}

function renderLive(models, runs) {
  const catalog = taskCatalog();
  if (!state.liveTask || !catalog.some(task => task.id === state.liveTask)) state.liveTask = catalog.length ? catalog[0].id : null;
  $('live-task').innerHTML = catalog.map(task => '<option value="' + esc(task.id) + '"' + (task.id === state.liveTask ? ' selected' : '') + '>' + esc(task.title) + '</option>').join('');
  $('live-note').textContent = models.length > 4 ? t('live.noteFirst4') : t('live.noteSandbox');
  $('live-grid').innerHTML = models.slice(0, 4).map(m => {
    const found = state.liveTask ? latestTask(m, state.liveTask, runs) : null;
    const head = '<div class="live-head" style="--c:' + colorFor(m) + '"><span class="dot"></span><span class="name" title="' + esc(m) + '">' + esc(m) + '</span>' + (found ? '<span class="q">' + found.task.quality + ' %</span>' : '') + '</div>';
    if (!found || !found.task.final_code) {
      return '<div class="live-panel">' + head + '<div class="live-missing">' + esc(t('live.noResult')) + '</div></div>';
    }
    const task = found.task;
    return '<div class="live-panel">' + head
      + '<div class="stage">' + (task.shots && task.shots.a ? '<img class="stage-poster" src="' + esc(task.shots.a) + '" alt="">' : '') + '<iframe sandbox="allow-scripts" srcdoc="' + esc(task.final_code) + '" title="' + esc(m) + '"></iframe></div>'
      + '<div class="live-stats"><span>' + t('task.tokensShort', { count: fmt(task.tokens.total) }) + '</span><span>' + fmt(task.duration_s, 0) + ' s</span><span>' + fmt(task.fps, 0) + ' FPS</span><span>' + t(isTextLang(task.lang) ? 'task.processShort' : 'task.codeShort', { value: typeof task.static_quality === 'number' ? task.static_quality : '–' }) + '</span></div>'
      + '</div>';
  }).join('') || '<div class="empty">' + esc(t('common.empty')) + '</div>';
}

function runStatus(run) {
  if (run.run.aborted) return 'abort';
  const tasks = okTasks(run);
  return tasks.length && tasks.every(task => task.success) ? 'ok' : 'part';
}

function renderRuns(runs) {
  const sorted = [...runs].sort((a, b) => b.run.timestamp.localeCompare(a.run.timestamp));
  let html = '<thead><tr><th>' + esc(t('runs.colTime')) + '</th><th>' + esc(t('runs.colModel')) + '</th><th class="num">' + esc(t('runs.colQuality')) + infoIcon(t(metricInfoKey('quality'))) + '</th><th class="num">' + esc(t('runs.colCode')) + infoIcon(t(metricInfoKey('codeQuality'))) + '</th><th class="num">' + esc(t('runs.colCost')) + infoIcon(t('runs.costInfo')) + '</th><th class="num">' + esc(t('runs.colEff')) + infoIcon(t('metric.eff.info')) + '</th><th>' + esc(t('runs.colStatus')) + '</th><th></th></tr></thead><tbody>';
  if (!sorted.length) html += '<tr><td colspan="8" class="empty">' + esc(t('runs.empty')) + '</td></tr>';
  for (const run of sorted) {
    const tasks = okTasks(run);
    const econ = economics(tasks);
    const status = runStatus(run);
    const open = state.expandedRun === run.run.id;
    const statusText = status === 'ok' ? t('runs.statusOk') : status === 'part' ? t('runs.statusPart') : t('runs.statusAbort');
    html += '<tr data-run="' + esc(run.run.id) + '" style="cursor:pointer"><td>' + esc(new Date(run.run.timestamp).toLocaleString(locale())) + '</td><td><span class="model-cell" style="--c:' + colorFor(run.run.model) + '"><span class="dot"></span>' + esc(run.run.model) + (run.run.provider ? ' <span class="prov-tag">' + esc(run.run.provider) + '</span>' : '') + '</span></td><td class="num">' + fmt(mean(tasks.map(task => task.quality)), 0) + ' %</td><td class="num">' + fmt(meanDefined(tasks.map(task => task.static_quality)), 0) + ' %</td><td class="num">' + money(econ.costTotal, 4) + (econ.costEstimated ? '~' : '') + (!econ.costComplete ? '*' : '') + '</td><td class="num">' + money(econ.effectiveCostPerMtok, 2) + (econ.costEstimated ? '~' : '') + (!econ.costComplete ? '*' : '') + '</td><td><span class="status ' + status + '">' + esc(statusText) + '</span></td><td>' + (open ? '▲' : '▼') + '</td></tr>';
    if (open) {
      html += '<tr class="run-detail"><td colspan="8"><div class="inner">' + run.tasks.map(task => {
        const meta = task.error ? (/^Timeout nach/.test(task.error) ? t('task.timeout') : t('task.aborted')) : task.quality + ' % · ' + (task.success ? t('runs.detailOk') : t('runs.detailFail'));
        return '<button class="run-task" data-run="' + esc(run.run.id) + '" data-task="' + esc(task.id) + '"><div class="t">' + esc(taskTitle(task)) + '</div><div class="m">' + esc(meta) + '</div></button>';
      }).join('') + '</div></td></tr>';
    }
  }
  html += '</tbody>';
  $('runs').innerHTML = html;
}

function drawerContext() {
  const run = DATA.runs.find(r => r.run.id === state.drawer.runId);
  const task = run && run.tasks.find(task => task.id === state.drawer.taskId);
  return { run, task };
}

function renderDrawer() {
  if (!state.drawer) return;
  hideTip();
  const { run, task } = drawerContext();
  if (!run || !task) {
    closeDrawers();
    return;
  }
  const statusClass = task.error ? 'mark-fail' : task.success ? 'mark-ok' : 'mark-fail';
  const statusText = task.error ? t('task.aborted') : task.success ? t('task.passed') : t('task.failed');
  const statusMark = task.error || !task.success ? '✗' : '✓';
  $('drawer-head').innerHTML = '<span class="dot" style="background:' + colorFor(run.run.model) + '"></span><h3>' + esc(run.run.model) + ' · ' + esc(taskTitle(task)) + '</h3><span class="' + statusClass + '">' + statusMark + ' ' + esc(statusText) + '</span><button class="btn ghost x" id="close-drawer" aria-label="' + esc(t('controls.close')) + '">✕</button>';
  document.querySelectorAll('#drawer-tabs button').forEach(b => b.setAttribute('aria-selected', String(b.dataset.dtab === state.dtab)));
  const body = $('drawer-body');
  const econ = taskEconomics(task);
  const isCode = task.lang === 'python' || task.lang === 'php' || isTextLang(task.lang);
  const isReasoning = isTextLang(task.lang);
  if (state.dtab === 'result') {
    const checks = task.checks || {};
    const testsOk = !!(task.tests && task.tests.total && task.tests.passed === task.tests.total);
    const pills = task.error ? '' : isCode
      ? '<div class="checks">'
        + '<span class="check ' + (testsOk ? 'ok' : 'no') + '">' + esc(t('check.tests', { passed: task.tests ? task.tests.passed : 0, total: task.tests ? task.tests.total : 0 })) + ' ' + (testsOk ? '✓' : '✗') + '</span>'
        + '<span class="check ' + (typeof task.static_quality === 'number' && task.static_quality >= 90 ? 'ok' : 'no') + '">' + esc(t('task.codeQuality')) + ' ' + fmt(task.static_quality, 0) + ' %</span>'
        + '</div>'
      : '<div class="checks">'
      + '<span class="check ' + (checks.no_errors ? 'ok' : 'no') + '">' + esc(t('check.noErrors')) + ' ' + (checks.no_errors ? '✓' : '✗') + '</span>'
      + '<span class="check ' + (checks.has_content ? 'ok' : 'no') + '">' + esc(t('check.content')) + ' ' + (checks.has_content ? '✓' : '✗') + '</span>'
      + '<span class="check ' + (checks.animating ? 'ok' : 'no') + '">' + esc(t('check.animating')) + ' ' + (checks.animating ? '✓' : '✗') + '</span>'
      + '</div>';
    const shots = isCode ? '<p class="hint">' + esc(t('drawer.pyHint')) + '</p>' : '<div class="shots"><figure>' + thumbHTML(task) + '<figcaption>' + esc(t('task.frameA')) + '</figcaption></figure><figure>' + (task.shots && task.shots.b ? '<div class="thumb"><img loading="lazy" src="' + esc(task.shots.b) + '" alt="' + esc(t('task.screenshotAlt')) + '"></div>' : thumbHTML(task)) + '<figcaption>' + esc(t('task.frameB')) + '</figcaption></figure></div>';
    const errList = (task.errors && task.errors.length ? task.errors : (task.error ? [task.error] : []));
    const errors = errList.length ? '<div class="errbox">' + esc(errList.map(translateRuntimeMessage).join('\n')) + '</div>' : '';
    const warnings = task.warnings && task.warnings.length ? '<div class="warnbox">' + esc(task.warnings.join('\n')) + '</div>' : '';
    const okHint = !task.error && !errors ? '<p class="hint">' + esc(t('drawer.allOk')) + '</p>' : '';
    body.innerHTML = shots + pills + errors + warnings + okHint;
  } else if (state.dtab === 'metrics') {
    const perf = task.performance || {};
    const attempts = task.attempts || [];
    const lastAttempt = attempts[attempts.length - 1] || {};
    const checkTime = attempts.reduce((sum, a) => sum + (a.check_s || 0), 0);
    const groups = [
      { g: t('drawer.gFunktion'), rows: isCode ? [
        [t('task.quality'), task.quality + ' %', 'drawer.testsInfo'],
        [t('task.tests'), task.tests ? task.tests.passed + '/' + task.tests.total : '–', 'drawer.testsInfo'],
        ...(task.agent ? [[t('task.toolCalls'), task.agent.tool_calls, 'drawer.toolCallsInfo'], [t('task.invalidCalls'), task.agent.invalid_calls, 'drawer.invalidCallsInfo']] : []),
        ...(task.debug ? [[t('task.debugPrecision'), task.debug.fixed + '/' + task.debug.total, 'drawer.debugInfo']] : [])
      ] : [
        [t('task.quality'), task.quality + ' %', 'metric.quality.info'],
        [t('task.fps'), fmt(task.fps, 0), 'metric.fps.info'],
        [t('task.longTasks'), fmt(perf.long_tasks, 0), 'metric.longTasks.info'],
        [t('drawer.diff'), fmt(lastAttempt.diff_ratio, 4), 'drawer.diffInfo'],
        [t('drawer.colors'), fmt(lastAttempt.distinct_colors, 0), 'drawer.colorsInfo'],
        [t('drawer.load'), fmt(lastAttempt.load_ms, 0) + ' ms', 'drawer.loadInfo']
      ] },
      { g: t(isReasoning ? 'drawer.gProcess' : 'drawer.gCode'), rows: [
        [t(isReasoning ? 'task.processQuality' : 'task.codeQuality'), typeof task.static_quality === 'number' ? task.static_quality + ' %' : '–', isReasoning ? 'drawer.processInfo' : metricInfoKey('codeQuality')],
        [t('drawer.lines'), fmt(task.static?.sloc, 0), 'drawer.linesInfo'],
        [t('task.lint'), t('drawer.lintBoth', { errors: fmt(task.static?.errors, 0), warnings: fmt(task.static?.warnings, 0) }), 'drawer.lintInfo'],
        [t('task.security'), t('drawer.securityBoth', { high: fmt(task.static?.security_high, 0), medium: fmt(task.static?.security_medium, 0) }), 'metric.securityHigh.info'],
        [t('drawer.dup'), fmt(task.static?.duplication?.percent, 1) + ' %', 'metric.duplication.info'],
        [t('drawer.cognitive'), fmt(task.static?.complexity?.max_cognitive ?? task.static?.complexity?.max, 0), 'drawer.cognitiveInfo'],
        ...(task.solid_task && typeof task.static?.scores?.solid === 'number' ? [[t('task.solid'), task.static.scores.solid + ' %', 'drawer.solidInfo']] : [])
      ] },
      ...(isCode ? [] : [{ g: t('drawer.gBrowser'), rows: [
        [t('task.a11y'), task.a11y ? fmt((task.a11y.critical || 0) + (task.a11y.serious || 0), 0) : '–', 'metric.a11y.info'],
        [t('drawer.heap'), fmt(perf.heap_mb, 1) + ' MB', 'drawer.heapInfo'],
        [t('drawer.nodes'), fmt(perf.nodes, 0), 'drawer.nodesInfo'],
        [t('drawer.scriptMs'), fmt(perf.script_ms, 1) + ' ms', 'drawer.scriptMsInfo']
      ] }]),
      { g: t('drawer.gEcon'), rows: [
        [t('task.tokens'), (task.tokens.estimated ? '~' : '') + fmt(task.tokens.total), 'metric.tokens.info'],
        [t('drawer.promptOutput'), t('task.promptOutput', { prompt: (task.tokens.estimated ? '~' : '') + fmt(task.tokens.prompt), completion: (task.tokens.estimated ? '~' : '') + fmt(task.tokens.completion) }), 'drawer.promptOutputInfo'],
        [t('task.cost'), taskCost(task) !== null ? (task.cost.estimated ? '~' : '') + money(taskCost(task), 4) : '–', 'metric.cost.info'],
        [t('drawer.costSource'), taskCost(task) === null ? t('task.costUnavailable') : task.cost.estimated ? t('task.costEstimated') : t('task.costBilling'), 'drawer.costSourceInfo'],
        [t('drawer.raw'), money(econ.rawCostPerMtok, 2), 'metric.raw.info'],
        [t('task.effectiveCost'), econ.effectiveCostPerTask !== null ? money(econ.effectiveCostPerTask, 4) : '–', 'drawer.effectiveCostInfo'],
        [t('drawer.rework'), econ.reworkFactor !== null ? fmt(econ.reworkFactor, 2) + ' x' : '–', 'metric.rework.info'],
        [t('drawer.factor'), econ.qualityFactor !== null ? t('task.factor', { pct: fmt(econ.qualityFactor * 100, 0) }) + (typeof task.static_quality !== 'number' ? '*' : '') : '–', 'drawer.factorInfo'],
        [t('task.time'), fmt(task.duration_s, 1) + ' s', 'metric.time.info'],
        [t('drawer.apiTime'), fmt(task.api_time_s, 1) + ' s', 'drawer.apiTimeInfo'],
        [t('drawer.checkTime'), fmt(checkTime, 1) + ' s', 'drawer.checkTimeInfo'],
        [t('drawer.staticTime'), fmt(task.static_time_s, 1) + ' s', 'drawer.staticTimeInfo']
      ] }
    ];
    const staticMessages = (task.static?.messages || []).map(message =>
      '[' + message.tool + '] ' + (message.rule || t('task.noRule')) + ' (' + (message.severity === 'error' ? t('task.severityError') : t('task.severityWarning')) + ', ' + t('task.line', { line: message.line || '?' }) + '): ' + message.message
    ).join('\n');
    const impactKeys = { critical: 'task.impactCritical', serious: 'task.impactSerious', moderate: 'task.impactModerate', minor: 'task.impactMinor' };
    const a11yMessages = (task.a11y?.violations || []).map(v =>
      '[' + t(impactKeys[v.impact] || 'task.impactMinor') + '] ' + v.id + ': ' + v.help + ' (' + t('task.nodes', { count: v.nodes }) + ')'
    ).join('\n');
    body.innerHTML = groups.map(g => '<div class="kv-group"><h4>' + esc(g.g) + '</h4><dl class="kv">' + g.rows.map(r => '<dt>' + esc(r[0]) + (r[2] ? infoIcon(t(r[2])) : '') + '</dt><dd>' + esc(r[1]) + '</dd>').join('') + '</dl></div>').join('')
      + (staticMessages ? '<details class="code-details"><summary>' + esc(t('task.staticFindings', { count: (task.static?.messages || []).length })) + '</summary><pre class="warnbox">' + esc(staticMessages) + '</pre></details>' : '')
      + (a11yMessages ? '<details class="code-details"><summary>' + esc(t('task.a11yFindings', { count: (task.a11y?.violations || []).length })) + '</summary><pre class="warnbox">' + esc(a11yMessages) + '</pre></details>' : '');
  } else if (state.dtab === 'attempts') {
    const attempts = task.attempts || [];
    body.innerHTML = attempts.length ? '<ul class="timeline">' + attempts.map(attempt => {
      const label = attempt.kind === 'initial' ? t('task.attemptInitial') : t('task.attemptCorrection', { index: attempt.index });
      const errors = attempt.errors && attempt.errors.length ? '<div class="errbox" style="margin-top:8px">' + esc(attempt.errors.map(translateRuntimeMessage).join('\n')) + '</div>' : '';
      const code = attempt.code ? '<details class="code-details"><summary>' + esc(t('task.codeAttempt', { count: fmt(attempt.code.length) })) + '</summary><pre class="code">' + esc(attempt.code) + '</pre></details>' : '';
      return '<li class="' + (attempt.quality === 100 ? 'ok' : '') + '"><div class="h">' + esc(label) + '<span class="q">' + attempt.quality + ' %</span></div>'
        + '<div class="d">' + esc(t('drawer.attemptMeta', { tokens: fmt(attempt.tokens.total), cost: money(attempt.cost?.usd, 4), api: fmt(attempt.api_s, 1), check: fmt(attempt.check_s, 1) })) + '</div>'
        + errors + code + '</li>';
    }).join('') + '</ul>' : '<p class="hint">' + esc(t('drawer.noCode')) + '</p>';
  } else {
    body.innerHTML = task.final_code ? '<pre class="code">' + esc(task.final_code) + '</pre>' : '<div class="errbox">' + esc(t('drawer.noCode')) + '</div>';
  }
  const rating = getRating(run.run.id, task.id);
  $('drawer-foot').innerHTML = '<div class="stars"><span class="label">' + esc(t('task.yourRating')) + '</span>' + [1, 2, 3, 4, 5].map(v => '<button data-star="' + v + '" class="' + (v <= rating ? 'on' : '') + '" title="' + esc(t('task.starTitle', { value: v })) + '" aria-label="' + esc(t('task.starTitle', { value: v })) + '">★</button>').join('') + '</div><button class="btn" id="drawer-live" style="margin-left:auto">' + esc(t('drawer.live')) + '</button>';
}

function openDrawer(runId, taskId) {
  state.drawer = { runId, taskId };
  state.dtab = 'result';
  $('drawer').hidden = false;
  $('overlay').hidden = false;
  renderDrawer();
}

function closeTestWindow() {
  $('test-drawer').hidden = true;
  $('test-sidecar').hidden = true;
  $('test-sidecar').innerHTML = '';
  if ($('drawer').hidden) $('overlay').hidden = true;
}

function closeDrawers() {
  state.drawer = null;
  $('drawer').hidden = true;
  closeTestWindow();
  closeExportWindow();
  $('overlay').hidden = true;
}

function closeExportWindow() {
  $('export-drawer').hidden = true;
  if ($('drawer').hidden && $('test-drawer').hidden) $('overlay').hidden = true;
}

function sidecarWide() {
  return SERVED && matchMedia('(min-width: 1000px)').matches;
}

function estimatedTestCost() {
  const models = [...state.picked].map(key => splitPick(key).id);
  if (!models.length) return null;
  const taskCount = selectedTaskIds().length;
  if (!taskCount) return null;
  const globalAvg = meanDefined(DATA.runs.flatMap(run => run.tasks.map(taskCost)));
  let total = 0;
  for (const model of models) {
    const modelAvg = meanDefined(DATA.runs.filter(run => run.run.model === model).flatMap(run => run.tasks.map(taskCost)));
    const avg = modelAvg !== null ? modelAvg : globalAvg;
    if (avg === null) return null;
    total += avg * taskCount;
  }
  return total;
}

function creditsInfo() {
  const payload = state.credits;
  const balance = payload && payload.supported && typeof payload.balance === 'number' ? payload.balance : null;
  const estimate = balance !== null && balance > 0 ? estimatedTestCost() : null;
  const relevant = pickedUsesOpenRouter();
  return {
    balance,
    estimate,
    balanceEmpty: balance !== null && balance <= 0,
    empty: balance !== null && balance <= 0 && relevant,
    low: balance !== null && balance > 0 && estimate !== null && balance < estimate && relevant
  };
}

function startButtonLabel(info) {
  const base = t('test.startTasks', { count: state.picked.size, tasks: selectedTaskIds().length });
  return info.low ? base + ' · ~' + money(info.estimate, 2) : base;
}

function creditsChipHtml(info) {
  if (state.creditsLoading || !state.credits) return '<span class="balance-chip unknown">' + esc(t('credits.checking')) + '</span>';
  if (info.balance === null) {
    const detail = state.credits.error ? ' title="' + esc(state.credits.error) + '"' : '';
    return '<span class="balance-chip unknown"' + detail + '>? ' + esc(t('credits.unknown')) + '</span>';
  }
  const kind = info.empty ? 'empty' : info.low ? 'low' : 'ok';
  const icon = info.empty ? '◔' : info.low ? '◑' : '●';
  return '<span class="balance-chip ' + kind + '">' + icon + ' ' + esc(money(info.balance, 2)) + '</span>';
}

function creditsBannerHtml(info) {
  if (info.empty) {
    return '<div class="credit-banner bad"><span class="ico">⚠</span><div><p class="t">' + esc(t('credits.emptyTitle')) + '</p><p>' + esc(t('credits.emptyBody')) + '</p>'
      + '<div class="row"><a class="btn primary sm" href="https://openrouter.ai/settings/credits" target="_blank" rel="noopener">' + esc(t('credits.topUp')) + '</a>'
      + '<button class="btn sm" data-action="refresh-credits">' + esc(t('credits.recheck')) + '</button></div></div></div>';
  }
  if (info.low) {
    return '<div class="credit-banner warn"><span class="ico">◑</span><div><p class="t">' + esc(t('credits.lowTitle')) + '</p><p>'
      + esc(t('credits.lowBody', { balance: money(info.balance, 2), estimate: money(info.estimate, 2), models: state.picked.size, tasks: selectedTaskIds().length })) + '</p>'
      + '<div class="row"><a class="btn sm" href="https://openrouter.ai/settings/credits" target="_blank" rel="noopener">' + esc(t('credits.lowTopUp')) + '</a>'
      + '<button class="btn ghost sm" data-action="start-anyway">' + esc(t('credits.startAnyway')) + '</button></div></div></div>';
  }
  return '';
}

const CURRENCY_SYMBOLS = { USD: '$' };

function formatBalanceItem(item) {
  const amount = fmt(item.total, 2);
  const symbol = CURRENCY_SYMBOLS[item.currency];
  if (symbol) return symbol + amount;
  return item.currency ? item.currency + ' ' + amount : amount;
}

function providerCreditsChipHtml(p) {
  if (state.providerCreditsLoading[p.id]) return '<span class="balance-chip unknown">' + esc(t('credits.checking')) + '</span>';
  const payload = state.providerCredits[p.id];
  if (!payload || !payload.supported) return '';
  if (payload.error) return '<span class="balance-chip unknown" title="' + esc(payload.error) + '">? ' + esc(t('credits.unknown')) + '</span>';
  const items = Array.isArray(payload.balances) ? payload.balances : [];
  if (!items.length) return '<span class="balance-chip unknown">? ' + esc(t('credits.unknown')) + '</span>';
  const depleted = payload.is_available === false;
  const text = items.map(formatBalanceItem).join(' · ');
  return '<span class="balance-chip ' + (depleted ? 'empty' : 'ok') + '">' + (depleted ? '◔' : '●') + ' ' + esc(text) + '</span>';
}

function loadProviderCredits(providerId) {
  if (state.providerCreditsLoading[providerId]) return;
  state.providerCreditsLoading[providerId] = true;
  fetch('/api/credits?provider=' + encodeURIComponent(providerId)).then(r => r.json()).then(payload => {
    state.providerCredits[providerId] = payload;
  }).catch(err => {
    state.providerCredits[providerId] = { supported: true, balance: null, error: String(err.message || err) };
  }).then(() => {
    state.providerCreditsLoading[providerId] = false;
    renderTestDrawer();
  });
}

function refreshCredits() {
  if (!SERVED) {
    state.credits = null;
    state.creditsLoading = false;
    return;
  }
  if (providerHasOpenRouterKey()) {
    state.creditsLoading = true;
    fetch('/api/credits').then(r => r.json()).then(payload => {
      state.credits = payload;
    }).catch(err => {
      state.credits = { supported: true, balance: null, error: String(err.message || err) };
    }).then(() => {
      state.creditsLoading = false;
      renderTestDrawer();
    });
  } else {
    state.credits = null;
    state.creditsLoading = false;
  }
  const providers = serverConfig && serverConfig.providers ? serverConfig.providers : [];
  const wanted = providers.filter(p => p.credits && p.has_key && p.id !== 'openrouter').map(p => p.id);
  for (const pid of Object.keys(state.providerCredits)) {
    if (!wanted.includes(pid)) delete state.providerCredits[pid];
  }
  for (const pid of wanted) {
    loadProviderCredits(pid);
  }
  renderTestDrawer();
}

function providerBalanceChip(p) {
  if (p.id === 'openrouter') return creditsChipHtml(creditsInfo());
  return p.credits ? providerCreditsChipHtml(p) : '';
}

function providerChipHtml(p) {
  const open = state.keyChip === p.id;
  const lockAttr = state.testBusy ? ' disabled' : '';
  if (!p.has_key) {
    return '<button type="button" class="prov-chip off" data-provchip="' + esc(p.id) + '" aria-expanded="' + open + '"' + lockAttr + '><span class="ok">+</span><span class="nm">' + esc(p.name) + '</span><span class="act" aria-hidden="true">⋯</span></button>';
  }
  return '<button type="button" class="prov-chip" data-provchip="' + esc(p.id) + '" aria-expanded="' + open + '"' + lockAttr + '><span class="ok">✓</span><span class="nm">' + esc(p.name) + '</span>' + providerBalanceChip(p) + '<span class="act" aria-hidden="true">⋯</span></button>';
}

function providerPanelHtml(p) {
  const lockAttr = state.testBusy ? ' disabled title="' + esc(t('test.keyLocked')) + '"' : '';
  if (!p.has_key) {
    return '<div class="key-panel"><div class="row"><strong>' + esc(p.name) + '</strong><span class="mask">' + esc(t('test.providerNoKey', { provider: p.name })) + '</span>'
      + '<button class="btn sm" data-action="edit-key" data-provider="' + esc(p.id) + '" style="margin-left:auto"' + lockAttr + '>' + esc(t('test.addKey')) + '</button></div></div>';
  }
  return '<div class="key-panel"><div class="row"><strong>' + esc(p.name) + '</strong><span class="mask">' + esc(p.masked || t('test.keyConfigured')) + '</span>' + providerBalanceChip(p)
    + '<button class="btn sm" data-action="edit-key" data-provider="' + esc(p.id) + '" style="margin-left:auto"' + lockAttr + '>' + esc(t('controls.change')) + '</button>'
    + '<button class="btn sm danger" data-action="clear-key" data-provider="' + esc(p.id) + '"' + lockAttr + '>' + esc(t('controls.remove')) + '</button></div>'
    + '<div class="url">' + esc(t('test.baseUrl')) + ': ' + esc(p.base_url || '') + '</div></div>';
}

function providerEditHtml(p) {
  const title = t(p.has_key ? 'test.keyTitleEditProvider' : 'test.keyTitleEnterProvider', { provider: p.name });
  const host = String(p.key_url || '').replace(/^https?:\/\//, '').split('/')[0];
  const help = t('test.keyHelpProvider', { provider: esc(p.name), url: esc(p.key_url || ''), host: esc(host) });
  const placeholder = KEY_PLACEHOLDERS[p.id] || 'sk-…';
  const baseValue = state.keyBaseTouched || state.keyEdit === p.id ? state.keyBaseDraft : (p.base_url || '');
  const baseRow = '<div class="key-row"><label class="mini" for="base-url-input">' + esc(t('test.baseUrl')) + '</label><input type="text" id="base-url-input" value="' + esc(baseValue) + '" autocomplete="off" spellcheck="false"></div>';
  return '<div class="key-callout"><div class="key-callout-title">' + esc(title) + '</div><p>' + help + '</p><div class="key-row"><input type="password" id="key-input" placeholder="' + esc(placeholder) + '" value="' + esc(state.keyDraft) + '" autocomplete="off"><button class="btn" data-action="save-key" data-provider="' + esc(p.id) + '">' + esc(t('test.saveKey')) + '</button><button class="btn" data-action="cancel-key">' + esc(t('controls.cancel')) + '</button></div>' + baseRow + '</div>';
}

function providerKeyRows() {
  if (!serverConfig || !serverConfig.providers) return '';
  const providers = serverConfig.providers;
  const active = providers.filter(p => p.has_key).length;
  const editing = state.keyEdit ? providers.find(p => p.id === state.keyEdit) : null;
  const opened = state.keyChip ? providers.find(p => p.id === state.keyChip) : null;
  const head = '<div class="keys-head"><span class="keys-title">' + esc(t('test.apiKeys')) + '</span><span class="keys-count">' + esc(t('test.keysActive', { count: active })) + '</span></div>';
  const chips = '<div class="prov-bar">' + providers.map(providerChipHtml).join('') + '</div>';
  const detail = editing ? providerEditHtml(editing) : (opened ? providerPanelHtml(opened) : '');
  return '<div class="keys-block">' + head + chips + detail + '</div>';
}

function equalizeProviderChips() {
  const bar = document.querySelector('.prov-bar');
  if (!bar) return;
  bar.style.removeProperty('--chip-w');
  let widest = 0;
  for (const chip of bar.children) widest = Math.max(widest, chip.offsetWidth);
  if (widest > 0) bar.style.setProperty('--chip-w', widest + 'px');
}

function renderModelList() {
  const list = $('model-list');
  if (!list) return;
  const creditInfo = creditsInfo();
  const norm = value => String(value).toLowerCase().replace(/[^a-z0-9]+/g, ' ');
  const query = norm(state.search).trim();
  const items = modelCatalog.filter(m => norm(m.id + ' ' + m.name + ' ' + (m.provider_name || '')).includes(query));
  const warnHtml = Object.keys(catalogWarnings || {}).map(pid => '<div class="catalog-warn">⚠ ' + esc(providerName(pid)) + ': ' + esc(translateServerError(catalogWarnings[pid])) + '</div>').join('');
  list.innerHTML = warnHtml + (items.slice(0, 200).map(m => {
    const key = pickKey(m);
    const checked = state.picked.has(key);
    const blocked = creditInfo.balanceEmpty && m.provider === 'openrouter';
    const disabled = state.testBusy || blocked || (!checked && state.picked.size >= 4);
    return '<label' + (blocked || state.testBusy ? ' class="dim"' : '') + (state.testBusy ? ' title="' + esc(t('test.modelsLocked')) + '"' : '') + '><input type="checkbox" data-pick="' + esc(key) + '"' + (checked ? ' checked' : '') + (disabled ? ' disabled' : '') + '><span><span class="prov-tag">' + esc(m.provider_name || providerName(m.provider)) + '</span>' + esc(m.name || m.id) + '<br><span class="mini">' + esc(m.id) + (m.context ? ' · ' + fmt(m.context) + ' ctx' : '') + (m.price_per_mtok ? ' · $' + fmt(m.price_per_mtok, 2) + '/Mtok' : '') + '</span></span></label>';
  }).join('') || '<div class="empty" style="padding:20px">' + esc(catalogError ? translateServerError(catalogError) : (modelCatalog.length ? t('test.noMatches', { query: state.search }) : (serverConfig && !serverConfig.has_key ? t('test.noKeyCatalog') : t('test.noModels')))) + '</div>');
  const start = $('start-test');
  if (start) {
    start.disabled = state.picked.size === 0 || state.testBusy || !serverConfig || !serverConfig.has_key || creditInfo.empty || selectedTaskIds().length === 0;
    start.textContent = startButtonLabel(creditInfo);
  }
  const demo = $('start-demo');
  if (demo) demo.disabled = state.testBusy;
  const chips = $('picked-chips');
  if (chips) {
    chips.innerHTML = [...state.picked].map(key => {
      const part = splitPick(key);
      return '<span class="picked" style="--c:' + (colorFor(part.id)) + '"><span class="dot"></span><span class="prov-tag">' + esc(providerName(part.provider)) + '</span>' + esc(part.id)
        + '<button class="x" data-unpick="' + esc(key) + '"' + (state.testBusy ? ' disabled title="' + esc(t('test.modelsLocked')) + '"' : '') + ' aria-label="' + esc(t('controls.remove')) + '" title="' + esc(t(state.testBusy ? 'test.modelsLocked' : 'controls.remove')) + '">✕</button></span>';
    }).join('');
  }
}

function renderJob() {
  const box = $('job-box');
  if (!box) return;
  if (!state.job || !state.job.models) {
    box.innerHTML = '';
    return;
  }
  const statusText = {
    pending: t('test.statusPending'),
    running: t('test.statusRunning'),
    done: t('test.statusDone'),
    error: t('test.statusError'),
    cancelled: t('test.statusCancelled')
  };
  const rows = Object.entries(state.job.models).map(([model, s]) => {
    const running = s.status === 'running';
    const pct = s.total ? Math.round((s.completed / s.total) * 100) : 0;
    const current = s.current
      ? esc(taskTitleByName(s.current.task)) + ' · ' + esc(translateAttemptLabel(s.current.attempt)) + (s.current.quality !== null ? ' · ' + s.current.quality + ' %' : '') + (typeof s.current.code_quality === 'number' ? ' · ' + t('task.codeShort', { value: s.current.code_quality }) : '')
      : (s.status === 'done' ? esc(t('test.tasksProgress', { completed: s.completed, total: s.total })) : '');
    return '<div class="job-row" style="--c:' + (colorFor(model)) + '"><div class="h">' + (running ? '<span class="pulse-dot"></span>' : '<span class="dot"></span>') + esc(model) + '<span class="st">' + esc(statusText[s.status] || s.status) + ' · ' + s.completed + '/' + s.total + '</span></div>'
      + '<div class="job-track"><div class="job-fill' + (running ? ' running' : '') + '" style="width:' + pct + '%"></div></div>'
      + '<div class="job-cur">' + current + (s.error ? ' · <span style="color:var(--bad)">' + esc(translateServerError(s.error)) + '</span>' : '') + '</div></div>';
  }).join('');
  box.innerHTML = '<h4 style="margin:18px 0 6px;font-size:.86rem;display:flex;align-items:center;gap:8px">' + (state.job.done ? '' : '<span class="spin light"></span>') + '<span>' + esc(state.job.done ? t('test.jobDone') : t('test.jobRunning')) + ' · ' + esc(t('test.job')) + ' ' + esc(state.job.id) + (state.job.cancel_requested ? ' · ' + esc(t('test.cancelRequested')) : '') + '</span></h4>'
    + rows
    + (state.job.done ? '' : '<button class="btn danger" id="cancel-job" style="margin-top:12px;width:100%">' + esc(t('test.cancelTest')) + '</button>');
}

function renderReset() {
  const count = DATA.runs.length;
  const html = !count ? '' : state.resetArmed
    ? '<span class="reset-warn">' + esc(t('controls.deleteConfirm', { count })) + '</span><button class="btn danger" data-action="reset-confirm">' + esc(t('controls.deleteYes')) + '</button><button class="btn" data-action="reset-cancel">' + esc(t('controls.deleteNo')) + '</button>'
    : '<button class="btn danger" data-action="reset-arm">' + esc(t('controls.deleteTests')) + '</button>';
  const area = $('reset-area-main');
  if (area) area.innerHTML = html;
}

function renderTestDrawer() {
  if ($('test-drawer').hidden) return;
  hideTip();
  const body = $('test-body');
  if (!SERVED) {
    body.innerHTML = '<p class="hint">' + t('test.fileHelp') + '</p>';
    $('test-sidecar').hidden = true;
    $('test-sidecar').innerHTML = '';
    return;
  }
  const active = document.activeElement;
  const keepSearch = !!(active && active.id === 'model-search');
  const caret = keepSearch ? [active.selectionStart, active.selectionEnd] : null;
  const creditInfo = creditsInfo();
  const creditsBanner = serverConfig && serverConfig.has_key && !state.keyEdit ? creditsBannerHtml(creditInfo) : '';
  const keySection = providerKeyRows();
  const wide = sidecarWide();
  const hintHtml = serverConfig ? '' : '<p class="hint" style="margin:0 0 14px">' + esc(t('app.serverContact')) + '</p>';
  const modelsHtml = '<div class="field"><div class="ghead"><label for="model-search">' + esc(t('test.pickMax')) + '</label><button class="btn ghost sm" data-action="refresh-models" style="margin-left:auto"' + (state.testBusy || state.modelsLoading ? ' disabled' : '') + '>' + esc(state.modelsLoading ? t('test.refreshingModels') : t('test.refreshModels')) + '</button></div><div class="search-wrap"><input type="search" id="model-search" placeholder="' + esc(t('test.searchModel')) + '" value="' + esc(state.search) + '"><button type="button" class="search-clear" id="model-search-clear" aria-label="' + esc(t('test.clearSearch')) + '" title="' + esc(t('test.clearSearch')) + '"' + (state.search ? '' : ' hidden') + '>✕</button></div></div>'
    + '<div class="model-list" id="model-list"></div>';
  const chipsHtml = '<div class="picked-chips' + (wide ? ' sc-chips' : '') + '" id="picked-chips"></div>';
  const groupsHtml = '<div class="field" style="margin-top:14px"><div class="ghead"><label>' + esc(t('group.title')) + '</label></div>'
    + '<div class="gcards">' + groupCardsHtml() + '</div>'
    + '<p class="gsummary">' + groupSummaryHtml() + '</p></div>';
  const controlHtml = '<div class="field" style="margin-top:14px"><label>' + esc(t('test.options')) + '</label><div class="opts' + (state.testBusy ? ' locked' : '') + '">'
    + '<div class="field" style="margin:0"><label for="opt-quick">' + esc(t('test.quick')) + infoIcon(t('test.quickInfo')) + '</label><select id="opt-quick"' + (state.testBusy ? ' disabled title="' + esc(t('test.optionsLocked')) + '"' : '') + '><option value="1"' + (state.opts.quick === '1' ? ' selected' : '') + '>' + esc(t('test.quickYes')) + '</option><option value="0"' + (state.opts.quick === '0' ? ' selected' : '') + '>' + esc(t('test.quickNo')) + '</option></select></div>'
    + '<div class="field" style="margin:0"><label for="opt-corr">' + esc(t('test.maxCorr')) + infoIcon(t('test.corrInfo')) + '</label><input type="number" id="opt-corr" value="' + esc(state.opts.corr) + '" min="0" max="10"' + (state.testBusy ? ' disabled title="' + esc(t('test.optionsLocked')) + '"' : '') + '></div>'
    + '<div class="field" style="margin:0"><label for="opt-temp">' + esc(t('test.temp')) + infoIcon(t('test.tempInfo')) + '</label><input type="number" id="opt-temp" value="' + esc(state.opts.temp) + '" min="0" max="2" step="0.1"' + (state.testBusy ? ' disabled title="' + esc(t('test.optionsLocked')) + '"' : '') + '></div>'
    + '<div class="field" style="margin:0"><label for="opt-timeout">' + esc(t('test.timeout')) + infoIcon(t('test.timeoutInfo')) + '</label><input type="number" id="opt-timeout" value="' + esc(state.opts.timeout) + '" min="0" max="240" step="1"' + (state.testBusy ? ' disabled title="' + esc(t('test.optionsLocked')) + '"' : '') + '></div>'
    + '</div></div>'
    + '<button class="btn primary" id="start-test" style="width:100%">' + esc(startButtonLabel(creditInfo)) + '</button>'
    + (creditInfo.empty ? '<p class="credit-hint">' + esc(t('credits.emptyHint')) + '</p>' : '')
    + (creditInfo.low ? '<p class="credit-hint">' + esc(t('credits.estimateHint')) + '</p>' : '')
    + '<p class="credit-hint">' + esc(t('group.hint')) + '</p>'
    + (serverConfig && (!serverConfig.has_key || creditInfo.empty) ? '<button class="btn" id="start-demo" style="width:100%;margin-top:8px">' + esc(t('test.startDemo')) + '</button>' : '')
    + (state.testError ? '<div class="test-error">' + esc(translateServerError(state.testError)) + '</div>' : '')
    + '<div id="job-box"></div>';
  const sidecar = $('test-sidecar');
  if (wide) {
    sidecar.hidden = false;
    sidecar.setAttribute('aria-label', t('sidecar.title'));
    sidecar.innerHTML = '<div class="sc-head">' + esc(t('sidecar.title')) + '<span class="st">' + esc(state.job && !state.job.done ? t('sidecar.running', { id: state.job.id }) : t('sidecar.ready')) + '</span></div>'
      + creditsBanner + chipsHtml + controlHtml;
    body.innerHTML = keySection + hintHtml + modelsHtml + groupsHtml;
  } else {
    sidecar.hidden = true;
    sidecar.innerHTML = '';
    body.innerHTML = keySection + creditsBanner + hintHtml + modelsHtml + chipsHtml + groupsHtml + controlHtml;
  }
  renderModelList();
  renderJob();
  renderReset();
  equalizeProviderChips();
  if (keepSearch && caret) {
    const input = $('model-search');
    input.focus();
    input.setSelectionRange(caret[0], caret[1]);
  }
}

function reloadData(models) {
  fetch('../data.js?ts=' + Date.now()).then(r => r.text()).then(text => {
    DATA = JSON.parse(text.slice(text.indexOf('=') + 1).trim().replace(/;\s*$/, ''));
    refreshModels();
    for (const m of models || []) selected.add(m);
    persistSelection();
    render();
  }).catch(() => {});
}

function updateTestButton() {
  const button = $('open-test');
  if (state.testBusy) {
    button.classList.add('running');
    button.innerHTML = '<span class="spin"></span>' + esc(t('test.titleRunning'));
  } else {
    button.classList.remove('running');
    button.textContent = t('test.title');
  }
}

function updateExportButton() {
  const button = $('open-export');
  if (!button) return;
  const empty = !DATA.runs.length;
  button.disabled = empty;
  button.title = empty ? t('export.disabledHint') : '';
}

function renderExportDrawer() {
  if ($('export-drawer').hidden) return;
  const feats = ['export.feat1', 'export.feat2', 'export.feat3', 'export.feat4'].map(k => '<li>' + esc(t(k)) + '</li>').join('');
  $('export-body').innerHTML =
    '<p class="export-intro">' + esc(t('export.intro')) + '</p>'
    + '<ul class="export-feats">' + feats + '</ul>'
    + '<div class="export-field"><label for="export-filename">' + esc(t('export.filename')) + '</label>'
    + '<input type="text" id="export-filename" value="' + esc(state.exportFilename) + '" autocomplete="off" spellcheck="false"></div>'
    + '<div class="export-foot"><button class="btn" id="export-cancel">' + esc(t('controls.cancel')) + '</button>'
    + '<button class="btn primary" id="export-download">' + esc(t('export.download')) + '</button></div>';
}

function downloadExport() {
  let name = (state.exportFilename || '').trim() || 'llm-benchmark-export.html';
  if (!name.endsWith('.html')) name += '.html';
  const button = $('export-download');
  if (button) { button.disabled = true; button.textContent = t('export.working'); }
  fetch('/api/export?filename=' + encodeURIComponent(name))
    .then(response => {
      if (!response.ok) return response.json().then(e => { throw new Error(e.error || 'Export fehlgeschlagen'); });
      return response.blob();
    })
    .then(blob => {
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = name;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
      closeDrawers();
      showToast(t('export.done'));
    })
    .catch(err => {
      showToast(String(err.message || err));
      if (button) { button.disabled = false; button.textContent = t('export.download'); }
    });
}

function showToast(text) {
  const toast = $('toast');
  toast.textContent = text;
  toast.hidden = false;
  setTimeout(() => { toast.hidden = true; }, 3200);
}

function pollJob() {
  fetch('/api/jobs').then(r => r.json()).then(payload => {
    state.job = payload && payload.id ? payload : null;
    const busyNow = !!(state.job && !state.job.done);
    if (busyNow !== state.testBusy) {
      state.testBusy = busyNow;
      updateTestButton();
      renderTestDrawer();
    } else {
      renderJob();
    }
    if (state.job && state.job.done && state.job.id !== state.lastFinishedJob) {
      state.lastFinishedJob = state.job.id;
      if (!state.job.cancel_requested) {
        state.tab = 'overview';
        if (!$('test-drawer').hidden) closeTestWindow();
      }
      reloadData(Object.keys(state.job.models));
      showToast(t('toast.done'));
    }
  }).catch(() => {});
}

function startTest(demo) {
  state.testError = null;
  const models = demo ? ['demo-fast-coder', 'demo-slow-thinker'] : [...state.picked].map(key => {
    const part = splitPick(key);
    return { id: part.id, provider: part.provider };
  });
  const quickEl = $('opt-quick');
  const corrEl = $('opt-corr');
  const tempEl = $('opt-temp');
  const corrections = Math.max(0, parseInt(corrEl ? corrEl.value : '3', 10) || 0);
  const temperature = parseFloat(tempEl ? tempEl.value : '0.2') || 0.2;
  const timeoutEl = $('opt-timeout');
  const timeoutMin = Math.max(0, parseFloat(timeoutEl ? timeoutEl.value : '10') || 0);
  const tasks = selectedTaskIds();
  const body = demo
    ? { models, demo: true, quick: true, tasks }
    : { models, quick: quickEl ? quickEl.value === '1' : false, max_corrections: corrections, temperature, timeout_min: timeoutMin, tasks };
  state.testBusy = true;
  updateTestButton();
  renderTestDrawer();
  fetch('/api/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  }).then(async r => {
    const payload = await r.json();
    if (!r.ok) throw new Error(payload.error || ('HTTP ' + r.status));
    pollJob();
  }).catch(err => {
    state.testError = String(err.message || err);
    state.testBusy = false;
    updateTestButton();
    renderTestDrawer();
  });
}

function saveKey(provider, value, baseUrl) {
  state.testError = null;
  const body = { provider, api_key: value };
  if (baseUrl !== undefined) body.base_url = baseUrl;
  fetch('/api/config', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  }).then(async r => {
    const payload = await r.json();
    if (!r.ok) throw new Error(payload.error || ('HTTP ' + r.status));
    state.keyDraft = '';
    state.keyEdit = null;
    return refreshServerConfig();
  }).catch(err => {
    state.testError = String(err.message || err);
    renderTestDrawer();
  });
}

function draftBaseUrl(providerId) {
  if (!state.keyBaseTouched) return undefined;
  const current = (serverConfig && serverConfig.providers ? serverConfig.providers : []).find(p => p.id === providerId);
  const draft = state.keyBaseDraft.trim();
  return current && draft !== current.base_url ? draft : undefined;
}

function loadModelCatalog(refresh) {
  if (state.modelsLoading) return;
  state.modelsLoading = true;
  renderTestDrawer();
  fetch('/api/models' + (refresh ? '?refresh=1' : '')).then(r => r.json()).then(payload => {
    modelCatalog = payload.models || [];
    catalogError = payload.error || null;
    catalogWarnings = payload.errors || {};
  }).catch(err => {
    modelCatalog = [];
    catalogError = String(err.message || err);
    catalogWarnings = {};
  }).then(() => {
    state.modelsLoading = false;
    renderTestDrawer();
  });
}

function refreshServerConfig() {
  return fetch('/api/config').then(r => r.json()).then(cfg => {
    serverConfig = cfg;
    if (cfg.has_key) {
      return fetch('/api/models').then(r => r.json()).then(payload => {
        modelCatalog = payload.models || [];
        catalogError = payload.error || null;
        catalogWarnings = payload.errors || {};
      });
    }
    modelCatalog = [];
    catalogError = null;
    catalogWarnings = {};
  }).then(() => {
    renderTestDrawer();
    if (!$('test-drawer').hidden) refreshCredits();
  }).catch(() => {});
}

function doReset() {
  fetch('/api/reset', { method: 'POST' }).then(async r => {
    const payload = await r.json();
    if (!r.ok) throw new Error(payload.error || ('HTTP ' + r.status));
    for (const key of Object.keys(localStorage)) {
      if (key.startsWith('llmbench.rating.')) localStorage.removeItem(key);
    }
    localStorage.removeItem('llmbench.selected');
    selected = new Set();
    state.picked.clear();
    state.expandedRun = null;
    state.drawer = null;
    state.job = null;
    state.lastFinishedJob = null;
    state.testBusy = false;
    updateTestButton();
    state.resetArmed = false;
    state.testError = null;
    closeDrawers();
    reloadData([]);
  }).catch(err => {
    state.testError = String(err.message || err);
    state.resetArmed = false;
    render();
    renderTestDrawer();
  });
}

function initServer() {
  if (!SERVED) return;
  refreshServerConfig();
  fetch('/api/server').then(r => r.json()).then(info => {
    if (!info || !info.port) return;
    serverInfo = info;
    $('server-info').textContent = t('app.serverInfo', { ip: info.ip, port: info.port, bind: info.bind, hostname: info.hostname });
  }).catch(() => {});
  setInterval(pollJob, 2500);
  pollJob();
}

function applyStaticTranslations() {
  document.documentElement.lang = lang;
  document.title = t('app.title');
  document.querySelectorAll('[data-i18n]').forEach(element => {
    element.textContent = t(element.dataset.i18n);
  });
  const select = $('lang-select');
  if (select) {
    select.value = lang;
    select.setAttribute('aria-label', t('app.language'));
  }
  if (serverInfo) {
    $('server-info').textContent = t('app.serverInfo', { ip: serverInfo.ip, port: serverInfo.port, bind: serverInfo.bind, hostname: serverInfo.hostname });
  }
}

function render() {
  applyStaticTranslations();
  const available = groupsWithResults();
  if (available.length && !available.some(g => g.id === state.group)) {
    state.group = available[0].id;
    localStorage.setItem('llmbench.activeGroup', state.group);
  }
  if (!available.length) state.group = null;
  const activeGroup = TASK_GROUPS.find(g => g.id === state.group);
  if (activeGroup && activeGroup.live === false && state.tab === 'live') state.tab = 'overview';
  renderGroupBar(available);
  const runs = visibleRuns();
  const models = visibleModels();
  const statsMap = {};
  for (const m of models) statsMap[m] = modelStats(m, runs);
  $('top-meta').textContent = t('app.meta', {
    runs: DATA.runs.length,
    models: allModels.length,
    date: DATA.generated ? new Date(DATA.generated).toLocaleString(locale()) : '–'
  });
  updateTestButton();
  updateExportButton();
  renderChips();
  renderReset();
  const hasData = DATA.runs.length > 0;
  $('empty').hidden = hasData;
  $('empty-served').hidden = !SERVED;
  $('empty-file').hidden = SERVED;
  for (const v of ['overview', 'compare', 'tasks', 'live', 'runs']) {
    $('view-' + v).hidden = !hasData || v !== state.tab;
  }
  document.querySelectorAll('#tabs button').forEach(b => {
    b.setAttribute('aria-selected', String(b.dataset.tab === state.tab));
    b.hidden = b.dataset.tab === 'live' && activeGroup && activeGroup.live === false;
  });
  if (hasData) {
    renderCallouts(models, statsMap);
    renderLeaderboard(models, statsMap);
    renderScatter(models, statsMap);
    renderCompare(models);
    renderMatrix(models, runs);
    if (state.tab === 'live') renderLive(models, runs);
    else $('live-grid').innerHTML = '';
    renderRuns(runs);
  }
  if (!$('test-drawer').hidden) renderTestDrawer();
  if (!$('export-drawer').hidden) renderExportDrawer();
  if (state.drawer) renderDrawer();
}

document.addEventListener('click', event => {
  const tab = event.target.closest('#tabs button');
  if (tab) { state.tab = tab.dataset.tab; render(); return; }
  const provChip = event.target.closest('[data-provchip]');
  if (provChip) {
    if (state.testBusy) return;
    const pid = provChip.dataset.provchip;
    state.keyChip = state.keyChip === pid ? null : pid;
    state.keyEdit = null;
    state.keyDraft = '';
    state.keyBaseDraft = '';
    state.keyBaseTouched = false;
    renderTestDrawer();
    return;
  }
  const chip = event.target.closest('.chip');
  if (chip) {
    const model = chip.dataset.model;
    if (selected.has(model)) selected.delete(model);
    else selected.add(model);
    persistSelection();
    render();
    return;
  }
  const group = event.target.closest('tr.group-row');
  if (group) {
    const name = group.dataset.group;
    if (state.closedGroups.has(name)) state.closedGroups.delete(name);
    else state.closedGroups.add(name);
    renderCompare(visibleModels());
    return;
  }
  const cell = event.target.closest('.mcell, .run-task');
  if (cell) { openDrawer(cell.dataset.run, cell.dataset.task); return; }
  const runRow = event.target.closest('tr[data-run]');
  if (runRow) {
    state.expandedRun = state.expandedRun === runRow.dataset.run ? null : runRow.dataset.run;
    renderRuns(visibleRuns());
    return;
  }
  const dtab = event.target.closest('#drawer-tabs button');
  if (dtab) { state.dtab = dtab.dataset.dtab; renderDrawer(); return; }
  const star = event.target.closest('[data-star]');
  if (star && state.drawer) {
    const key = ratingKey(state.drawer.runId, state.drawer.taskId);
    const value = Number(star.dataset.star);
    const current = Number(localStorage.getItem(key) || 0);
    localStorage.setItem(key, String(current === value ? 0 : value));
    renderDrawer();
    return;
  }
  if (event.target.closest('#close-drawer')) { closeDrawers(); return; }
  if (event.target.closest('#drawer-live')) {
    const task = state.drawer && state.drawer.taskId;
    closeDrawers();
    state.tab = 'live';
    if (task) state.liveTask = task;
    render();
    return;
  }
  if (event.target.closest('#open-test')) {
    $('test-drawer').hidden = false;
    $('overlay').hidden = false;
    renderTestDrawer();
    refreshCredits();
    return;
  }
  if (event.target.closest('#close-test')) { closeDrawers(); return; }
  if (event.target.closest('#open-export')) {
    if (!DATA.runs.length) return;
    $('export-drawer').hidden = false;
    $('overlay').hidden = false;
    renderExportDrawer();
    return;
  }
  if (event.target.closest('#close-export') || event.target.closest('#export-cancel')) { closeDrawers(); return; }
  if (event.target.closest('#export-download')) { downloadExport(); return; }
  if (event.target.closest('#start-test')) { if (!state.testBusy && state.picked.size && selectedTaskIds().length && !creditsInfo().empty) startTest(false); return; }
  if (event.target.closest('#start-demo')) { if (!state.testBusy && selectedTaskIds().length) startTest(true); return; }
  const gtab = event.target.closest('[data-gtab]');
  if (gtab) {
    state.group = gtab.dataset.gtab;
    localStorage.setItem('llmbench.activeGroup', state.group);
    state.expandedRun = null;
    render();
    return;
  }
  const action = event.target.closest('[data-action]');
  if (action) {
    const name = action.dataset.action;
    if (name === 'edit-key') {
      if (state.testBusy) return;
      state.keyEdit = action.dataset.provider || 'openrouter';
      state.keyChip = state.keyEdit;
      state.keyDraft = '';
      const current = (serverConfig && serverConfig.providers ? serverConfig.providers : []).find(p => p.id === state.keyEdit);
      state.keyBaseDraft = current ? current.base_url || '' : '';
      state.keyBaseTouched = false;
      renderTestDrawer();
      $('key-input').focus();
    } else if (name === 'cancel-key') {
      state.keyEdit = null;
      state.keyDraft = '';
      state.keyBaseDraft = '';
      state.keyBaseTouched = false;
      renderTestDrawer();
    } else if (name === 'clear-key') {
      if (state.testBusy) return;
      saveKey(action.dataset.provider || 'openrouter', '');
    } else if (name === 'save-key') {
      const pid = action.dataset.provider || state.keyEdit || 'openrouter';
      saveKey(pid, state.keyDraft.trim(), draftBaseUrl(pid));
    } else if (name === 'refresh-credits') {
      refreshCredits();
    } else if (name === 'refresh-models') {
      loadModelCatalog(true);
    } else if (name === 'start-anyway') {
      if (!state.testBusy && state.picked.size && selectedTaskIds().length && !creditsInfo().empty) startTest(false);
    } else if (name === 'reset-arm') {
      state.resetArmed = true;
      renderReset();
    } else if (name === 'reset-cancel') {
      state.resetArmed = false;
      renderReset();
    } else if (name === 'reset-confirm') {
      doReset();
    }
    return;
  }
  if (event.target.closest('#cancel-job')) {
    fetch('/api/cancel', { method: 'POST' }).then(async r => {
      const payload = await r.json();
      if (!r.ok) throw new Error(payload.error || ('HTTP ' + r.status));
      pollJob();
      showToast(t('toast.cancelled'));
    }).catch(err => {
      state.testError = String(err.message || err);
      renderTestDrawer();
    });
  }
});

document.addEventListener('change', event => {
  if (event.target.id === 'opt-quick') {
    state.opts.quick = event.target.value;
    saveOpts();
  }
  if (event.target.id === 'lang-select') {
    const next = event.target.value;
    if (SUPPORTED_LANGS.includes(next)) {
      lang = next;
      localStorage.setItem('llmbench.lang', lang);
      render();
    }
    return;
  }
  if (event.target.id === 'live-task') {
    state.liveTask = event.target.value;
    renderLive(visibleModels(), activeRuns(visibleRuns()));
    return;
  }
  const pick = event.target.closest('[data-pick]');
  if (pick) {
    if (state.testBusy) return;
    if (pick.checked) state.picked.add(pick.dataset.pick);
    else state.picked.delete(pick.dataset.pick);
    renderModelList();
    return;
  }
  const gtoggle = event.target.closest('[data-gtoggle]');
  if (gtoggle) {
    if (state.testBusy) return;
    if (gtoggle.checked) state.groupsPicked.add(gtoggle.dataset.gtoggle);
    else state.groupsPicked.delete(gtoggle.dataset.gtoggle);
    localStorage.setItem('llmbench.groups', JSON.stringify([...state.groupsPicked]));
    renderTestDrawer();
  }
});

document.addEventListener('click', event => {
  if (event.target.closest('#model-search-clear')) {
    state.search = '';
    const input = $('model-search');
    input.value = '';
    $('model-search-clear').hidden = true;
    renderModelList();
    input.focus();
    return;
  }
  const unpick = event.target.closest('[data-unpick]');
  if (unpick) {
    if (state.testBusy) return;
    state.picked.delete(unpick.dataset.unpick);
    renderModelList();
  }
});

document.addEventListener('input', event => {
  const optKey = { 'opt-corr': 'corr', 'opt-temp': 'temp', 'opt-timeout': 'timeout' }[event.target.id];
  if (optKey) {
    state.opts[optKey] = event.target.value;
    saveOpts();
  }
  if (event.target.id === 'key-input') state.keyDraft = event.target.value;
  if (event.target.id === 'export-filename') state.exportFilename = event.target.value;
  if (event.target.id === 'base-url-input') {
    state.keyBaseDraft = event.target.value;
    state.keyBaseTouched = true;
  }
  if (event.target.id === 'model-search') {
    state.search = event.target.value;
    $('model-search-clear').hidden = !state.search;
    renderModelList();
  }
});

document.addEventListener('keydown', event => {
  if (event.key === 'Escape') closeDrawers();
});

matchMedia('(min-width: 1000px)').addEventListener('change', () => {
  if (!$('test-drawer').hidden) renderTestDrawer();
});

render();
initServer();
