// The decisions, with no page access, so they can be tested without a browser.
(function (root) {
  const norm = (text) => String(text || "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();

  // Whole words only: "state" must not match "statement".
  const contains = (text, phrase) => {
    const wanted = norm(phrase);
    return wanted !== "" && ` ${norm(text)} `.includes(` ${wanted} `);
  };

  // The rule for a question, or a reason to leave it to the person.
  // The longest matching phrase wins. Two rules tied on length means a guess, so neither.
  function decide(label, data) {
    if (!norm(label)) return { reason: "no label found" };
    if ((data.humanOnly || []).some((p) => contains(label, p))) return { reason: "needs a person" };
    let best = [], length = 0;
    for (const rule of data.rules || []) {
      const longest = Math.max(0, ...rule.match.filter((p) => contains(label, p)).map((p) => norm(p).length));
      if (longest > length) { best = [rule]; length = longest; }
      else if (longest && longest === length) best.push(rule);
    }
    if (!best.length) return { reason: "no saved answer" };
    if (new Set(best.map((r) => r.value)).size > 1) return { reason: "two saved answers match" };
    return { rule: best[0] };
  }

  // The option for an answer, or -1. Exact first, then an option that starts with the
  // answer ("Yes, I am authorized"). Never "closest": a wrong answer is worse than none.
  function pickOption(texts, rule) {
    const options = texts.map(norm);
    for (const wanted of [rule.value, ...(rule.options || [])].map(norm)) {
      const exact = options.indexOf(wanted);
      if (exact >= 0) return exact;
      const starts = options.flatMap((o, i) => (wanted && o.startsWith(wanted + " ") ? [i] : []));
      if (starts.length === 1) return starts[0];
    }
    return -1;
  }

  // Words on controls that move an application forward. The filler never presses these.
  const forbidden = (text) => /\b(submit|apply|send|continue|next|save|finish|sign in|log in|create account)\b/i.test(text || "");

  const api = { norm, contains, decide, pickOption, forbidden };
  if (typeof module !== "undefined") module.exports = api;
  else root.JobCore = api;
})(globalThis);
