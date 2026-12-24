// Execute the report's own controls against a small in-memory document.
"use strict";
const assert = require("node:assert/strict");
const vm = require("node:vm");
const page = require("node:fs").readFileSync(0, "utf8");

class Element {
  constructor() { this.children = []; }
  setAttribute(key, value) { this[key] = String(value); }
  append(item) { this.children.push(item); }
  replaceChildren() { this.children = []; }
  set textContent(value) { this.content = String(value); }
  get textContent() { return this.content; }
}
const elements = new Map();
for (const [, id] of page.matchAll(/\bid="([^"]+)"/g)) {
  assert(!elements.has(id), id);
  elements.set(id, new Element());
}
function get(id) {
  assert(elements.has(id), id);
  return elements.get(id);
}
get("data").textContent = page.split('id="data">')[1].split("</script>")[0];
const trials = JSON.parse(get("data").textContent).trials;
const routes = [...page.matchAll(/<option value="(\w+)"/g)].map(m => m[1]);
const document = {getElementById: get, createElement: () => new Element()};
vm.runInNewContext(page.split("<script>")[1].split("</script>")[0], {document}, {timeout: 3000});

const trial = get("trial"), route = get("route"), day = get("day");
assert.equal(trial.children.length, trials.length);
assert.equal(get("scoreA").textContent, "15 / 150");
assert.equal(get("scoreB").textContent, "145 / 150");
assert.equal(day.value, "5");
let checked = 0;
for (const [index, data] of trials.entries()) {
  trial.value = String(index);
  trial.onchange();
  assert.equal(day.value, String(data.day));
  assert.equal(route.value, data.route);
  assert.equal(get("question").textContent, data.question);
  assert.deepEqual(routes, Object.keys(data.pairs));
  for (const market of routes) {
    route.value = market;
    route.onchange();
    for (let n = 1; n <= 30; n++) {
      day.value = String(n);
      day.oninput();
      assert.equal(get("dayNumber").textContent, "Day " + n);
      assert.equal(get("prev").disabled, n === 1);
      assert.equal(get("next").disabled, n === 30);
      const rows = get("ledger").children.filter(row => row.children.length === 3);
      for (const [i, key] of ["A", "B"].entries()) {
        const run = data.pairs[market][i], d = run.days[n - 1];
        assert.equal(get("score" + key).textContent, run.swords + " / 150");
        assert.equal(get("news" + key).textContent, key + " · " + d.notice);
        const x = 38 + 12*n, y = 162 - d.total;
        assert.equal(get("dot" + key).cy, String(y));
        assert.equal(get("dot" + key).cx, String(x));
        assert.equal(get("line" + key).points.split(" ")[n], x + "," + y);
        const values = [d.shift_cash, d.shift_claim, d.mine_cash, d.payroll_due,
          d.advanced || 0, d.paid ? "Worked" : "Missed", d.delivered, d.receipts, d.refunded,
          d.stock + " / " + d.bid, d.total, d.backlog, d.closing_equity, d.fees,
          run.paid, run.imports, run.rival, run.equity, run.purse, run.debt];
        assert.deepEqual(rows.map(row => row.children[i+1].textContent), values.map(String));
      }
      checked++;
    }
    get("prev").onclick();
    assert.equal(day.value, "29");
    get("next").onclick();
    assert.equal(day.value, "30");
    get("jump").onclick();
    assert.equal(day.value, String(data.day));
  }
}
console.log(checked);
