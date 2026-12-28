import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { runInNewContext } from "node:vm";

const html = readFileSync(new URL("../app/index.html", import.meta.url), "utf8");
const json = html.match(/<script id="data" type="application\/json">([\s\S]*?)<\/script>/)[1];
const script = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].at(-1);
const data = JSON.parse(json);
const castle = data.spots.find((s) => s.osm === "way/209262408");

function openWithoutLeaflet() {
  function element() {
    return {
      children: [], dataset: {}, style: {}, events: {},
      set innerHTML(value) { this.children = []; this.html = value; },
      setAttribute() {},
      appendChild(child) { this.children.push(child); },
      addEventListener(name, handler) { this.events[name] = handler; },
      querySelectorAll() { return this.children; },
    };
  }
  const elements = new Map();
  const tabbar = element();
  const assetEvents = {};
  const document = {
    getElementById(id) {
      if (!elements.has(id)) elements.set(id, element());
      return elements.get(id);
    },
    querySelector() { return tabbar; },
    querySelectorAll() { return []; },
    createElement: element,
    createTextNode: (text) => text,
    addEventListener(name, handler) { assetEvents[name] = handler; },
    removeEventListener(name) { delete assetEvents[name]; },
  };
  document.getElementById("data").textContent = json;
  runInNewContext(script[1], { document });
  return { get: document.getElementById, assetEvents };
}

test("Leaflet の配信を待たずに避難情報と地点選択を表示する", () => {
  const endOfAppScript = script.index + script[0].length;
  for (const asset of ["leaflet.css", "leaflet.js"]) {
    assert.ok(html.indexOf(asset) >= endOfAppScript, `${asset} が避難情報の初期表示より先に読み込まれる`);
  }
  assert.doesNotMatch(html, /id="h-min">\s*0\s*</);
  const { get } = openWithoutLeaflet();
  assert.equal(get("h-min").textContent, castle.near.flood.m.toFixed(1));
  assert.equal(get("sel").children.length, data.spots.length);
  const museum = data.spots.find((s) => s.name === "彦根城博物館");
  const select = get("sel");
  select.value = museum.id;
  select.events.change();
  assert.equal(get("h-spot").textContent, museum.label);
  assert.equal(get("h-min").textContent, museum.near.flood.m.toFixed(1));
});

test("Leaflet の CSS または JS が取得できないと地図の失敗を表示する", () => {
  for (const [id, type] of [["leaflet-css", "error"], ["leaflet-js", "error"], ["leaflet-js", "load"]]) {
    const { get, assetEvents } = openWithoutLeaflet();
    assert.ok(assetEvents[type], `${id} の ${type} を受け取る処理がない`);
    assetEvents[type]({ type, target: { id } });
    assert.match(get("map-status").textContent, /読み込めませんでした/);
    assert.equal(get("h-min").textContent, castle.near.flood.m.toFixed(1));
  }
});
