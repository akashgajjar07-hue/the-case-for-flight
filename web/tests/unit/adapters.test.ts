import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { format } from "../../src/format.ts";
import { ledger } from "../../src/ledger.ts";
import { indexRows, keyOf, lookup, simulatedAllowed, VERDICTS } from "../../src/decide.ts";

const data = (name: string) => JSON.parse(readFileSync(new URL(`../../public/data/${name}`, import.meta.url), "utf8"));
const rates = { batch: 60, handling: 2, dedicated: 60, attempt: 18, pFallback: 1 / 12 };

test("number formats", () => {
  assert.equal(format(3809.44, "int"), "3,809");
  assert.equal(format(-15627.27, "aed"), "−AED 15,627");
  assert.equal(format(-0.2, "aed"), "AED 0");
  assert.equal(format(-746658, "aedk"), "−AED 747k");
  assert.equal(format(0.75932, "pct0"), "76%");
});

test("F6: batch of ten, diversion, cancellation and run-anyway", () => {
  const base = { vanTotal: 10, vanFlown: 0, urgentTotal: 0, urgentFlown: 0, runsAnyway: false };
  const free = { ...rates, attempt: 0, pFallback: 0 };
  assert.equal(ledger(free, base).baseline, 80);
  assert.equal(ledger(free, { ...base, vanFlown: 1 }).saving, 2);
  assert.equal(ledger(free, { ...base, vanFlown: 10 }).saving, 80);
  assert.equal(ledger(free, { ...base, vanFlown: 10, runsAnyway: true }).saving, 20);
});

test("F3 and F5: urgent parcel gains 37, standard parcel on a running batch loses 21", () => {
  const urgent = ledger(rates, { vanTotal: 0, vanFlown: 0, urgentTotal: 1, urgentFlown: 1, runsAnyway: false });
  assert.ok(Math.abs(urgent.saving - 37) < 1e-9);
  const standard = ledger(rates, { vanTotal: 6, vanFlown: 1, urgentTotal: 0, urgentFlown: 0, runsAnyway: false });
  assert.ok(Math.abs(standard.saving - -21) < 1e-9);
});

test("every control combination was computed, and nothing else is accepted", () => {
  const decide = data("decide.json");
  const index = indexRows(decide.rows);
  assert.equal(index.size, decide.rows.length);
  for (const archetype of ["compact_urban", "dispersed_industrial"])
    for (const envelope of ["conservative", "permissive"])
      for (const grounding of decide.grounding)
        for (let ed = 0; ed < 6; ed++)
          for (let urgent = 0; urgent < 3; urgent++)
            for (let road = 0; road < 3; road++)
              for (let opex = 0; opex < 3; opex++) {
                const row = decide.rows[lookup(index, { archetype, envelope, grounding, ed, urgent, road, opex })];
                assert.ok(VERDICTS.includes(row[7]));
              }
  const bad = { archetype: "compact_urban", envelope: "conservative", grounding: 45, ed: 0, urgent: 0, road: 0, opex: 0 };
  assert.throws(() => lookup(index, bad), new RegExp(keyOf(bad).replace(/\|/g, "\\|")));
});

test("no simulated result exists, or is allowed, for a fleet that was not run", () => {
  const des = data("des.json");
  const executed: number[] = des.design.executed_capacities;
  assert.ok(des.cells.every((c: any) => executed.includes(c.n)));
  assert.ok(!simulatedAllowed(3, executed));
  assert.ok(!simulatedAllowed(4, [1, 2]));
});

test("the parcel ledger on Home uses these constants: 2, 60, 18, 1 in 12, 23, -21 and +37", () => {
  const text = readFileSync(new URL("../../../config/illustrative_constants.yml", import.meta.url), "utf8");
  const c = (k: string) => Number(new RegExp(`^  ${k}: \\{value: (-?[0-9.]+)`, "m").exec(text)![1]);
  assert.deepEqual(["handling", "dedicated", "attempt", "fallback_one_in", "drone_expected", "standard_loss", "urgent_gain"].map(c), [2, 60, 18, 12, 23, -21, 37]);
  assert.equal(c("attempt") + c("dedicated") / c("fallback_one_in"), c("drone_expected"));
  assert.equal(c("backup_expected"), c("dedicated") / c("fallback_one_in"));
  assert.equal(c("handling") - c("drone_expected"), c("standard_loss"));
  assert.equal(c("dedicated") - c("drone_expected"), c("urgent_gain"));
  assert.equal(c("pay_more"), -c("standard_loss"));
});
