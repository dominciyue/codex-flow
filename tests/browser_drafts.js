// Run with node tests/browser_drafts.js. No browser or server required.
"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const source = fs.readFileSync(path.join(__dirname, "../web/drafts.js"), "utf8");

function load(window) {
  vm.runInNewContext(source, { window }, { filename: "drafts.js" });
  return window.FlowDrafts;
}

function storage() {
  const items = new Map();
  return {
    items,
    getItem: (key) => items.get(key) ?? null,
    setItem: (key, value) => items.set(key, String(value)),
    removeItem: (key) => items.delete(key),
  };
}

const scope = { session: "service-A", key: "main", fingerprint: "a".repeat(64) };
const store = storage();
let persistentAccess = 0;
const tab = {
  sessionStorage: store,
  get localStorage() {
    persistentAccess++;
    throw Error("Unexpected persistent storage access");
  },
};
const drafts = load(tab);
assert.equal(drafts.read(scope), null);
for (const text of ['  {"题目": "草稿🌱"\r\n', "", "null", '"quoted"', "\u0000\t "]) {
  assert.equal(drafts.write({ ...scope, note: "unused" }, text), true);
  assert.equal(load(tab).read(scope), text); // Same tab after a reload.
  assert.equal(store.items.size, 1);
  const [[name, value]] = store.items;
  assert.ok(!name.includes("unused"));
  assert.equal(JSON.parse(value), text);
}
assert.equal(load({ sessionStorage: storage() }).read(scope), null);

const [name] = store.items.keys();
for (const corrupt of ["", "{", "null", "123", "false", "[]", '{"text":"unexpected"}']) {
  store.items.set(name, corrupt);
  assert.equal(drafts.read(scope), null);
}
assert.equal(drafts.write(scope, "original"), true);
store.items.set("unrelated", "leave alone");
const others = [
  { ...scope, session: "service-B" },
  { ...scope, key: "0123456789abcdef" },
  { ...scope, fingerprint: "b".repeat(64) },
];
for (const [i, other] of others.entries()) {
  assert.equal(drafts.read(other), null);
  assert.equal(drafts.write(other, String(i)), true);
}

function unavailable(api, input) {
  assert.equal(api.write(input, "bad"), false);
  assert.equal(api.read(input), null);
  assert.equal(api.clear(input), false);
}

const fail = () => { throw Error("Storage blocked"); };
for (const invalid of [
  null, undefined, [], {}, { get session() { return fail(); } },
  { ...scope, session: " " }, { ...scope, session: 123 },
  { ...scope, key: "MAIN" }, { ...scope, key: "0".repeat(15) },
  { ...scope, key: "g".repeat(16) }, { ...scope, key: ["main"] },
  { ...scope, fingerprint: "f".repeat(63) }, { ...scope, fingerprint: "z".repeat(64) },
  { ...scope, fingerprint: [scope.fingerprint] },
]) unavailable(drafts, invalid);
for (const invalid of [null, undefined, {}, 42, false, ["text"]]) {
  assert.equal(drafts.write(scope, invalid), false);
}
unavailable(load({}), scope);
unavailable(load({ get sessionStorage() { return fail(); } }), scope);
unavailable(load({ sessionStorage: { getItem: fail, setItem: fail, removeItem: fail } }), scope);
const full = load({ sessionStorage: { ...store, setItem: fail } });
assert.equal(full.write(scope, "over quota"), false);
assert.equal(full.read(scope), "original");
assert.equal(drafts.clear(scope), true);
assert.equal(drafts.clear(scope), true);
assert.equal(drafts.read(scope), null);
for (const [i, other] of others.entries()) assert.equal(drafts.read(other), String(i));
assert.equal(store.items.get("unrelated"), "leave alone");
assert.equal(store.items.size, others.length + 1);
assert.equal(persistentAccess, 0);
console.log("PASS: tab drafts, scope isolation, storage failures and targeted cleanup");
