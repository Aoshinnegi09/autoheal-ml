// Windows node.exe may not receive the parent WSL environment. Default off.
const { randomUUID } = require("node:crypto");
const path = require("node:path");

function capturePath(label, args = process.argv.slice(2), env = process.env) {
	if (!args.includes("--capture") || env.AUTOHEAL_NO_CAPTURE === "1")
		return null;
	if (!/^[a-zA-Z0-9_-]{1,64}$/.test(label)) throw Error("Invalid capture name");
	return path.join(__dirname, ".tools", "captures", label + "-" + randomUUID() + ".png");
}

module.exports = { capturePath };
