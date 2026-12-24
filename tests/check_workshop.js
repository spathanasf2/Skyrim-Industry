// Check the local report's real script and options without launching a browser.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const page = fs.readFileSync(0, "utf8");
const elements = new Map();
const controls = [];
class Element {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.dataset = {};
    this.children = [];
    this.checked = false;
    this.controls = [];
  }
  append(...items) { this.children.push(...items); }
  replaceChildren() { this.children = []; }
  setAttribute(key, value) { this[key] = value; }
  querySelectorAll() { return this.controls; }
  set selectedIndex(index) { this.value = this.choices[index]; }
}
function get(id) {
  assert(elements.has(id), id);
  return elements.get(id);
}
let panel;
for (const match of page.matchAll(/<(\w+)[^>]*\bid="([^"]+)"[^>]*>/g)) {
  const [markup, tag, id] = match;
  const item = new Element(tag);
  assert(!elements.has(id), id);
  elements.set(id, item);
  if (id.endsWith("Options")) panel = item;
  if (tag === "select" || tag === "input") {
    panel.controls.push(item);
    controls.push(item);
    if (tag === "select") {
      const block = page.slice(match.index).split("</select>")[0];
      item.choices = [...block.matchAll(/option value="([^"]+)"/g)].map(m => m[1]);
      item.selectedIndex = 0;
    } else {
      item.type = markup.match(/type="(\w+)"/)[1];
      item.defaultValue = item.value = (markup.match(/value="(\d+)"/) || [])[1];
      item.max = Number((markup.match(/max="(\d+)"/) || [])[1]);
    }
  }
}
const document = {getElementById:get, createElement:tag=>new Element(tag), querySelectorAll:()=>controls};
const raw = page.split('id="data">')[1].split("</script>")[0];
get("data").textContent = raw;
const data = JSON.parse(raw);
vm.runInNewContext(page.split("<script>")[1].split("</script>")[0], {document}, {timeout:2000});
let total = 0;
function check(id, display) {
  get(id).onclick();
  assert(!get(id + "Options").hidden);
  assert.equal(get(id)["aria-pressed"], "true");
  const inputs = get(id + "Options").controls;
  const defaults = inputs.map(c=>[c.value,c.checked]);
  function walk(i) {
    if (i === inputs.length) {
      inputs[0].oninput();
      for (const key of ["question","outcome","explain","tip","v0","v1","v2"]) {
        assert(!/undefined|NaN/.test(String(get(key).textContent)),key);
      }
      assert.equal(get("v2").textContent, display());
      assert(get("chart").children.length >= 3);
      total++;
      return;
    }
    const input = inputs[i];
    const choices = input.choices || (input.type === "checkbox" ? [false,true] :
      Array.from({length:input.max+1}, (_,n)=>String(n)));
    for (const value of choices) {
      if (input.type === "checkbox") input.checked = value;
      else input.value = value;
      walk(i+1);
    }
  }
  walk(0);
  get("reset").onclick();
  assert.deepEqual(inputs.map(c=>[c.value,c.checked]), defaults);
}
const v = id => get(id).value;
const c = id => get(id).checked ? "1" : "0";
const signed = n => n > 0 ? "+"+n : String(n);
check("owner",()=>data.owner[v("recovery")][v("loan")].equity);
check("transfer",()=>data.transfer[v("bank")][v("stolen")].seller);
check("trade",()=>signed(data.trades[v("mode")].change));
check("freight",()=>signed(data.freight[c("owned")+c("escort")+v("policy")][v("attack")].change));
check("timber",()=>data.timber[c("expand")+c("war")][v("logs")].swords);
console.log(total);
