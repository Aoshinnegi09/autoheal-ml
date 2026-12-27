const assert = require("node:assert/strict");
const path = require("node:path");
const { capturePath } = require("./capture.cjs");

assert.equal(capturePath("I-status", ["I"], {}), null);
assert.equal(capturePath("research", ["--preview", "--research"], {}), null);
const args = ["I", "--capture"];
assert.equal(capturePath("I", args, { AUTOHEAL_NO_CAPTURE: "1" }), null);
assert.throws(() => capturePath("../gallery", args, {}));
const file = capturePath("I-status", args, {});
assert.equal(path.dirname(file), path.join(__dirname, ".tools", "captures"));
assert.notEqual(file, capturePath("I-status", args, {}));
