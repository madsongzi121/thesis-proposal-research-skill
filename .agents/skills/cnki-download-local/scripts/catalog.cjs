'use strict';
const clean = v => String(v ?? '').replace(/\s+/gu, ' ').trim();
const terms = (topic, keywords = []) => [...new Set([topic, ...keywords].map(clean).filter(Boolean))];
const stable = /^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/u;
function recordId(row) {
  const db = clean(row.database).toUpperCase();
  const file = clean(row.filename).toUpperCase();
  return stable.test(db) && stable.test(file) ? `${db}:${file}` : null;
}
function cnkiDetail(url) {
  try {
    const u = new URL(url);
    if (u.protocol === 'https:' && ['kns.cnki.net', 'www.cnki.com.cn', 'cdmd.cnki.com.cn'].includes(u.hostname) && !u.username && !u.password && !u.port) return u.href;
  } catch {}
  return '';
}
function mergePage(entries, rows, keyword, page) {
  for (const row of rows) {
    const title = clean(row.title);
    if (!title) continue;
    const id = recordId(row);
    const author = clean(row.author);
    const source = clean(row.source);
    const date = clean(row.date);
    const detailUrl = cnkiDetail(row.detailUrl);
    const key = id || (detailUrl ? 'url:' + detailUrl : JSON.stringify([title, author, source, date]));
    let entry = entries.find(item => item.key === key);
    if (!entry) {
      entry = {key, id, title, author, source, date, type: clean(row.type), detailUrl, matchedBy: [], locations: []};
      entries.push(entry);
    }
    if (!entry.matchedBy.includes(keyword)) entry.matchedBy.push(keyword);
    if (!entry.locations.some(loc => loc.keyword === keyword && loc.page === page)) entry.locations.push({keyword, page});
  }
}
function dateNumber(date) {
  const m = clean(date).match(/^(\d{4})(?:[-/.年](\d{1,2})(?:[-/.月](\d{1,2}))?)?/u);
  return m ? +m[1]*10000 + +(m[2] || 0)*100 + +(m[3] || 0) : 0;
}
function ordered(entries, from, to) {
  return entries.filter(row => {
    const year = Math.floor(dateNumber(row.date)/10000);
    return (!from || year >= from) && (!to || (year > 0 && year <= to));
  }).sort((a, b) => dateNumber(b.date) - dateNumber(a.date));
}
function select(entries, ids) {
  if (!Array.isArray(entries) || !ids.length) throw new Error('请用 --id 指定题录中的知网文献编号。');
  return [...new Set(ids.map(id => clean(id).toUpperCase()))].map(id => {
    const matches = entries.filter(row => row.id === id);
    if (matches.length !== 1 || !/^[A-Z0-9][A-Z0-9_.-]{0,127}:[A-Z0-9][A-Z0-9_.-]{0,127}$/u.test(id)) throw new Error(`题录中没有可唯一确认的文献编号：${id}`);
    return matches[0];
  });
}
module.exports = {terms, recordId, cnkiDetail, mergePage, ordered, select};
