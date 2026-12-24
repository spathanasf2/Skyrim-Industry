// Optional command-line test. Run the compiled report script against a tiny DOM stub.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

class Element {
  constructor() {
    this.children = [];
    this.dataset = {};
    this.value = "";
  }
  append(...children) { this.children.push(...children); }
  get firstElementChild() { return this.children[0]; }
  replaceChildren() { this.children = []; }
  setAttribute(name, value) { this[name] = value; }
}

const page = fs.readFileSync(0, "utf8");
const elements = new Map();
for (const [, id] of page.matchAll(/\bid="([a-zA-Z]+)"/g)) {
  assert(!elements.has(id), "duplicate id " + id);
  elements.set(id, new Element());
}
function get(id) {
  assert(elements.has(id), "unknown id " + id);
  return elements.get(id);
}
const raw = page.split('type="application/json">')[1].split("</script>")[0];
get("data").textContent = raw;
const data = JSON.parse(raw);
const script = page.split("<script>")[1].split("</script>")[0];
const document = {getElementById: get, createElement: () => new Element()};
vm.runInNewContext(script, {document}, {timeout: 3000});
function checkOpening() {
  assert.equal(get("scenario").value, "two");
  assert.equal(get("response").value, "none");
  assert.equal(get("day").textContent, "Day 3 of 30");
  assert.equal(get("total").textContent, "145 of 150");
  assert.equal(get("backlog").textContent, "5 swords");
}
checkOpening();
assert.equal(get("road").children.length, 6);
const scenario = get("scenario"), response = get("response");
const bars = get("bars").children;
assert.equal(bars.length, 30);
let views = 0;
for (const [key, choices] of Object.entries(data.months)) {
  scenario.value = key;
  scenario.onchange();
  assert.deepEqual(response.children.map(child => child.value), Object.keys(choices));
  for (const [reply, rows] of Object.entries(choices)) {
    response.value = reply;
    response.onchange();
    for (const row of rows) {
      const button = bars[row.day - 1];
      button.onclick();
      assert.equal(button["aria-pressed"], "true");
      assert.equal(bars.filter(b => b["aria-pressed"] === "true").length, 1);
      assert.equal(button.firstElementChild.dataset.made, String(row.made));
      assert.equal(get("cash").textContent, row.shift_cash.toLocaleString("en-US"));
      assert.equal(get("iron").textContent, row.stock);
      assert.equal(get("sold").textContent, row.sold);
      assert.equal(get("journal").children.length, (row.journal || [null]).length);
      assert.equal(get("prev").disabled, row.day === 1);
      assert.equal(get("next").disabled, row.day === 30);
      assert(!get("story").textContent.includes("undefined"));
      assert(get("effect").textContent.includes(row.cash_before_payroll.toLocaleString("en-US")));
      if (key === "two" && reply === "iron3") assert(get("effect").textContent.includes("5 more swords"));
      if (key === "two" && reply === "late" && row.day === 3) {
        assert(get("headline").textContent.includes("misses payroll"));
      }
      views++;
    }
  }
}
get("prev").onclick();
assert.equal(get("day").textContent, "Day 29 of 30");
get("next").onclick();
assert.equal(get("day").textContent, "Day 30 of 30");
get("reset").onclick();
checkOpening();
console.log(views + " views");
