// Run with: node --test tests/emergency.test.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const source = readFileSync(new URL("../crowdvision/emergency.js", import.meta.url), "utf8");
const { bearing, distance, guide, offset, proximity, toMetres } = await import(
  `data:text/javascript,${encodeURIComponent(source)}`
);
const origin = { lat: 0, lon: 0 };

test("distance and bearing match known values", () => {
  assert.ok(Math.abs(distance(origin, { lat: 0, lon: 1 }) - 111195) < 1);
  assert.equal(Math.round(bearing(origin, { lat: 1, lon: 0 })), 0);
  assert.equal(Math.round(bearing(origin, { lat: 0, lon: 1 })), 90);
  assert.equal(Math.round(bearing(origin, { lat: 0, lon: -1 })), 270);
});

test("offset and toMetres undo each other", () => {
  const centre = { lat: 40, lon: -75 };
  const { east, north } = toMetres(centre, offset(centre, 120, -80));
  assert.ok(Math.abs(east - 120) < 0.01 && Math.abs(north + 80) < 0.01);
});

test("guide picks the nearest gate", () => {
  const gates = [
    { name: "Near", east: 0, north: 50 },
    { name: "Far", east: 300, north: 0 },
  ];
  const best = guide(origin, gates, origin);
  assert.equal(best.gate.name, "Near");
  assert.equal(Math.round(best.metres), 50);
});

test("the ring gets warmer as the gate gets closer", () => {
  assert.equal(proximity(1000).percent, 0);
  assert.equal(proximity(400).state, "COLDER");
  assert.equal(proximity(200).state, "WARMER");
  assert.equal(proximity(0).state, "WARMER (very close)");
});

test("the script has no way to send the position", () => {
  assert.doesNotMatch(source, /fetch\(|XMLHttpRequest|sendBeacon|WebSocket|setStateValue|setTriggerValue|localStorage/);
});
