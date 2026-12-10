import assert from "node:assert/strict";
import { getPageTotal, getTotalPages, localDateString } from "../src/utils.js";

assert.equal(getPageTotal([{ amount: "12.50" }, { amount: "6.00" }]), 18.5);
assert.equal(getTotalPages(0, 10), 1);
assert.equal(getTotalPages(1, 10), 1);
assert.equal(getTotalPages(10, 10), 1);
assert.equal(getTotalPages(11, 10), 2);
assert.equal(getTotalPages(21, 10), 3);

// In Asia/Kolkata, this UTC instant is the next local calendar day.
assert.equal(localDateString(new Date("2026-12-09T18:30:00Z")), "2026-12-10");

console.log("Frontend regression tests passed.");
