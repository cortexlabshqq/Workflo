import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";
import path from "node:path";

const require = createRequire(import.meta.url);
const api = require("typescript/package.json");
assert.equal(api.name, "@typescript/typescript6", "Tooling must use the TypeScript 6 API compatibility package");
assert.match(require("typescript").version, /^6\./);
const compilerPath = require.resolve("typescript7/package.json");
const compiler = require(compilerPath);
assert.equal(compiler.name, "typescript");
assert.match(compiler.version, /^7\./);
const executable = path.resolve(path.dirname(compilerPath), compiler.bin.tsc);
const version = execFileSync(process.execPath, [executable, "--version"], { encoding: "utf8" });
assert.match(version, /^Version 7\./, "The dashboard checker must run TypeScript 7");
console.log(`Tooling API ${api.version}; ${version.trim()}`);
execFileSync(process.execPath, [executable, ...process.argv.slice(2)], { stdio: "inherit" });
