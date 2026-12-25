// Fills fields on the page you are looking at, then stops.
// Never submits, never moves to the next step, never touches passwords or captchas.
(() => {
  if (globalThis.__jobFill) return;
  const core = globalThis.JobCore;
  const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
  const visible = (el) => el.getClientRects().length > 0 && getComputedStyle(el).visibility !== "hidden";
  const text = (el) => (el?.textContent || "").replace(/\s+/g, " ").trim();
  // A label can wrap its own control. A list's options are not part of the question.
  const labelText = (label) => {
    const copy = label?.cloneNode(true);
    copy?.querySelectorAll("select, textarea, button, [role=listbox]").forEach((el) => el.remove());
    return text(copy);
  };
  const TRAP = /captcha|honeypot|beecatcher/i; // fields that exist to catch software

  // The only place that clicks. It refuses anything that could send the form.
  function press(el) {
    const form = el.closest("form");
    const type = (el.getAttribute("type") || "").toLowerCase();
    const sends = el.tagName === "BUTTON" ? type === "submit" || (type === "" && form) : type === "submit" || type === "image";
    if (sends || el.closest("a[href]") || (el.matches("button, input[type=button]") && core.forbidden(text(el) || el.value))) return false;
    el.click();
    return true;
  }

  function type(el, value) {
    const proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    el.focus();
    // The page's framework ignores `el.value = x`; the built-in setter plus events works.
    Object.getOwnPropertyDescriptor(proto, "value").set.call(el, value);
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
    el.blur();
    return el.value === value;
  }

  const byIds = (ids) => (ids || "").split(/\s+/).map((id) => text(document.getElementById(id))).filter(Boolean).join(" ");

  function ownLabel(el) {
    return el.labels?.length ? [...el.labels].map(labelText).join(" ") : byIds(el.getAttribute("aria-labelledby")) || el.getAttribute("aria-label") || "";
  }

  // The question a field belongs to. Workday's own buttons name themselves after their
  // current value ("Select One"), so its field block is read first.
  function questionFor(el) {
    const block = el.closest("[data-automation-id^='formField']");
    const heading = labelText(block?.querySelector("legend, label"));
    if (heading) return heading;
    if (el.matches("[type=radio], [type=checkbox]")) {
      const group = el.closest("fieldset, [role=radiogroup], [role=group]");
      return text(group?.querySelector("legend")) || (group && (byIds(group.getAttribute("aria-labelledby")) || group.getAttribute("aria-label")))
        || text(el.closest(".application-question")?.querySelector(".application-label, .text"));
    }
    return ownLabel(el) || text(el.closest(".application-question")?.querySelector(".application-label")) || el.placeholder || "";
  }

  // Opens a custom dropdown and picks an option.
  async function choose(control, rule) {
    if (!press(control)) return "left alone: this button could send the form";
    if (control.matches("input")) control.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    let options = [];
    for (let i = 0; i < 20 && !options.length; i++) {
      await sleep(100);
      const list = document.getElementById(control.getAttribute("aria-controls") || "");
      options = [...(list || document).querySelectorAll("[role=option]")].filter(visible);
    }
    const index = core.pickOption(options.map(text), rule);
    if (index < 0) {
      control.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
      return options.length ? "no option matches the saved answer" : "the list did not open";
    }
    const picked = text(options[index]);
    press(options[index]);
    await sleep(150);
    // Read it back: a click that did not register must not be reported as filled.
    const box = control.closest("[data-automation-id^='formField'], .select__container, .field") || control.parentElement;
    return core.contains(text(box) + " " + (control.value || ""), picked) ? "" : "the choice did not stay";
  }

  async function attachResume(input) {
    if (input.files.length) return "";
    try {
      const response = await fetch(chrome.runtime.getURL("resume.pdf"));
      if (!response.ok) throw new Error();
      const transfer = new DataTransfer();
      transfer.items.add(new File([await response.blob()], "resume.pdf", { type: "application/pdf" }));
      input.files = transfer.files;
      input.dispatchEvent(new Event("change", { bubbles: true }));
      return "";
    } catch {
      return "attach your resume by hand";
    }
  }

  async function run() {
    const data = globalThis.JOB_ANSWERS || { rules: [], humanOnly: [] };
    const filled = [], left = [], groups = new Set();
    const record = (el, label, value, problem) => {
      (problem ? left : filled).push({ label: label || "(no label)", detail: problem || value });
      (el.closest("fieldset") || el).setAttribute("data-job-fill", problem ? "left" : "filled");
    };
    const controls = document.querySelectorAll("input, textarea, select, button[aria-haspopup=listbox]");
    for (const el of controls) {
      const kind = (el.getAttribute("type") || "").toLowerCase();
      const trap = TRAP.test([el.id, el.name, el.className, el.closest("[data-automation-id]")?.dataset.automationId].join(" "));
      if (trap || el.disabled || el.readOnly || (el.tagName === "INPUT" && ["hidden", "submit", "button", "image", "reset", "password", "search"].includes(kind))) continue;
      if (kind === "file") {
        const about = [ownLabel(el), el.id, el.name, text(el.closest("[role=group], fieldset, .field, .application-question"))].join(" ");
        if (/resume|\bcv\b/i.test(about) && !/cover letter/i.test(ownLabel(el))) record(el, "Resume", "attached", await attachResume(el));
        continue;
      }
      if (!visible(el) && !["radio", "checkbox"].includes(kind)) continue;

      const label = questionFor(el);
      if (kind === "radio" || kind === "checkbox") {
        const box = el.closest("fieldset, [role=radiogroup], [role=group], [data-automation-id^='formField'], .application-question");
        const key = box || el;
        if (groups.has(key)) continue;
        groups.add(key);
        const members = box ? [...box.querySelectorAll(`input[type=${kind}]`)] : [el];
        if (members.some((m) => m.checked)) continue;
        const { rule, reason } = core.decide(label || ownLabel(el), data);
        if (!rule) { record(el, label || ownLabel(el), "", reason); continue; }
        const index = core.pickOption(members.map(ownLabel), rule);
        if (index >= 0) press(members[index]);
        record(el, label, rule.value, index < 0 ? "no option matches the saved answer" : members[index].checked ? "" : "the choice did not stay");
        continue;
      }

      const dropdown = el.matches("button, [role=combobox]");
      const current = el.tagName === "SELECT" ? el.value && text(el.selectedOptions[0])
        : el.tagName === "BUTTON" ? !/^select one/i.test(text(el)) && text(el)
        : el.value || (dropdown && text(el.closest(".select__control")?.querySelector("[class*=single-value]")));
      if (current) continue; // never overwrite what is already there
      const { rule, reason } = core.decide(label, data);
      if (!rule) { record(el, label, "", reason); continue; }
      if (el.tagName === "SELECT") {
        const index = core.pickOption([...el.options].map(text), rule);
        if (index >= 0) {
          el.selectedIndex = index;
          el.dispatchEvent(new Event("change", { bubbles: true }));
        }
        record(el, label, rule.value, index < 0 ? "no option matches the saved answer" : "");
      } else if (dropdown) {
        record(el, label, rule.value, await choose(el, rule));
      } else {
        record(el, label, rule.value, type(el, rule.value) ? "" : "the value did not stay");
      }
    }
    show(filled, left);
    return { filled, left };
  }

  // Every answer is listed, because a wrong one is invisible in "11 fields filled".
  function show(filled, left) {
    if (!filled.length && !left.length) return;
    document.getElementById("job-fill-panel")?.remove();
    const panel = document.createElement("aside");
    panel.id = "job-fill-panel";
    const add = (tag, content, parent = panel) => parent.appendChild(Object.assign(document.createElement(tag), { textContent: content }));
    const close = add("button", "Close");
    close.type = "button";
    close.addEventListener("click", () => panel.remove());
    for (const [title, items] of [[`Check these ${filled.length} answers`, filled], [`${left.length} left for you`, left]]) {
      if (!items.length) continue;
      add("h2", title);
      const list = add("ul", "");
      for (const item of items) add("li", `${item.label}: ${item.detail}`, list);
    }
    add("p", "Nothing has been submitted. Read everything, then submit it yourself.");
    document.body.append(panel);
  }

  globalThis.__jobFill = { run, press };
  globalThis.chrome?.runtime?.onMessage?.addListener((message) => {
    if (message?.type === "fill") run();
  });
})();
