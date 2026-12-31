const fs = require("fs");
const path = require("path");
const todyRunner = require("../static/runner.js");

const root = path.resolve(__dirname, "../..");
const engineDir = path.resolve(process.argv[2] || path.join(root, "_build/web/engine"));
const createEngine = require(path.join(engineDir, "engine.js"));
const browserless = /^import std\/(process|sql|sqlite|os_\w+)$/m;
const localImport = /^import (?!std\/)/m;

function testCases() {
  const dir = path.join(root, "tests");
  return fs.readdirSync(dir).filter(f => f.endsWith(".tody")).sort().flatMap(f => {
    const src = fs.readFileSync(path.join(dir, f), "utf8");
    if (!/^\/\/ OUTPUT/m.test(src) || /^\/\/ (ERROR|EXIT|WARN)/m.test(src)) return [];
    if (browserless.test(src) || localImport.test(src) || /extern "/.test(src)) return [];
    const expected = src.split("\n").filter(l => l.startsWith("// OUTPUT")).map(l => l.replace(/^\/\/ OUTPUT: ?/, ""));
    return [{ name: "tests/" + f, src, expected: expected.join("\n") + "\n", withStderr: true }];
  });
}

function tourCases() {
  const lines = fs.readFileSync(path.join(root, "docs/tour.md"), "utf8").split("\n");
  const cases = [];
  for (let i = 0; i < lines.length; i++) {
    if (lines[i] !== "```tody") continue;
    const start = i + 1;
    let j = start;
    while (lines[j] !== "```") j++;
    const src = lines.slice(start, j).join("\n") + "\n";
    let k = j + 1;
    while (k < lines.length && lines[k].trim() === "") k++;
    i = j;
    if (lines[k] !== "```output" || /extern "/.test(src) || browserless.test(src)) continue;
    let e = k + 1;
    while (lines[e] !== "```") e++;
    cases.push({ name: "docs/tour.md:" + start, src, expected: lines.slice(k + 1, e).join("\n") + "\n" });
    i = e;
  }
  return cases;
}

(async () => {
  const wasmModule = await WebAssembly.compile(fs.readFileSync(path.join(engineDir, "engine.wasm")));
  const runner = todyRunner(createEngine, { wasmModule, locateFile: f => path.join(engineDir, f) });
  const cases = tourCases().concat(testCases());
  let failed = 0;
  const started = performance.now();
  for (const c of cases) {
    let output = "";
    const t = performance.now();
    const r = await runner.run(c.src, s => { output += s; }, s => { if (c.withStderr) output += s; }, c.withStderr ? c.name : "main.tody");
    const ms = (performance.now() - t).toFixed(0);
    if (r.phase === "compile") output += r.diagnostics;
    if (output === c.expected) {
      console.log(`ok    ${c.name} (${ms} ms)`);
    } else {
      failed++;
      console.log(`FAIL  ${c.name}\n      expected: ${JSON.stringify(c.expected.slice(0, 300))}\n      actual:   ${JSON.stringify(output.slice(0, 300))}`);
    }
  }
  console.log(`\nbrowser engine: ${cases.length - failed} passed, ${failed} failed in ${((performance.now() - started) / 1000).toFixed(1)} s`);
  process.exit(failed === 0 ? 0 : 1);
})();
