const assert = require('node:assert/strict');
const { searchNodes, isSearchShortcut } = require('../runtime/workspace/tools/reader_passage.js');
const catalog = require('../runtime/workspace/tools/outcome_catalog_assets.js');
const nodes = [
  { i: 'x', k: 's', t: '星空', c: '夜晚', d: '2026-01-01' },
  { i: '星', k: 's', t: '夜晚', c: '星空', d: '2026-02-01' },
  { i: '星空', k: 's', t: '沒有', c: '匹配', d: '2026-03-01' },
];
assert.deepEqual(searchNodes(nodes, '星空').s.map(n => n.i), ['x', '星']);
const catalogRows = nodes.map(n => ({ title: n.t, summary: n.c }));
for (const q of ['星空', '夜晚', '不存在']) {
  const state = catalog.parseState('?q=' + encodeURIComponent(q), 20);
  assert.equal(searchNodes(nodes, q).s.length, catalog.selectItems(catalogRows, 'knowledge', state).length);
}
assert.equal(isSearchShortcut({ key: '/', isComposing: true }, { tagName: 'BODY' }), false);
assert.equal(isSearchShortcut({ key: '/', keyCode: 229 }, { tagName: 'BODY' }), false);
assert.equal(isSearchShortcut({ key: '/' }, { tagName: 'INPUT' }), false);
assert.equal(isSearchShortcut({ key: '/' }, { tagName: 'DIV', isContentEditable: true }), false);
assert.equal(isSearchShortcut({ key: '/' }, { tagName: 'BODY' }), true);
console.log('reader passage checks passed');
