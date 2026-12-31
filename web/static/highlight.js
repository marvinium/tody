const todyHighlight = (() => {
  const keywords = new Set([
    "fn", "pub", "let", "const", "type", "import", "extern", "case",
    "true", "false", "panic", "test", "if", "else", "and", "or",
  ]);
  const word = /[A-Za-z0-9_]+/y;
  const entities = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  const escape = s => s.replace(/[&<>"']/g, c => entities[c]);

  const paint = (code, recovering) => {
    let holes = [];
    let out = "";
    let i = 0;

    const span = (cls, start) => {
      out += `<span class="${cls}">${escape(code.slice(start, i))}</span>`;
    };

    const escapes = (c, quote) => !(quote === "`" && c === "`") && !(recovering && c === "\n");

    const endsWithLine = quote => quote === '"' || !code.includes("`", i);

    const literal = (start, quote) => {
      for (;;) {
        if (i >= code.length) {
          span("s", start);
          return recovering;
        }
        const c = code[i];
        if (c === "\n" && recovering && endsWithLine(quote)) break;
        if (c === "#" && code[i + 1] === "{") {
          i += 2;
          holes.push({ quote, depth: 0 });
          break;
        }
        if (c === quote) {
          i += 1;
          break;
        }
        i += c === "\\" && i + 1 < code.length && escapes(code[i + 1], quote) ? 2 : 1;
      }
      span("s", start);
      return true;
    };

    const comment = (start, hole) => {
      while (i < code.length && code[i] !== "\n") {
        if (hole && code[i] === "{") hole.depth += 1;
        if (hole && code[i] === "}") {
          if (hole.depth === 0) break;
          hole.depth -= 1;
        }
        i += 1;
      }
      span("c", start);
    };

    while (i < code.length) {
      const start = i;
      const c = code[i];
      const hole = holes[holes.length - 1];
      word.lastIndex = i;
      const run = word.exec(code);
      if (c === "\n" && recovering && hole) {
        i += 1;
        out += c;
        holes = holes.filter(h => !endsWithLine(h.quote));
      } else if (c === "/" && code[i + 1] === "/") {
        i += 2;
        comment(start, hole);
      } else if (c === '"' || c === "`") {
        i += 1;
        if (!literal(start, c)) return null;
      } else if (run) {
        i = word.lastIndex;
        if (/[0-9]/.test(c)) span("n", start);
        else if (keywords.has(run[0])) span("k", start);
        else if (/[A-Z]/.test(c)) span("t", start);
        else out += run[0];
      } else if (hole && c === "}" && hole.depth === 0) {
        i += 1;
        holes.pop();
        if (!literal(start, hole.quote)) return null;
      } else {
        if (hole && c === "{") hole.depth += 1;
        if (hole && c === "}") hole.depth -= 1;
        i += 1;
        out += escape(c);
      }
    }
    return recovering || holes.length === 0 ? out : null;
  };

  return code => paint(code, false) ?? paint(code, true);
})();
