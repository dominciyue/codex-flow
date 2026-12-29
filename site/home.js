(() => {
  const el = id => document.getElementById(id);
  const theme = el("theme");
  const root = document.documentElement;
  function syncTheme() {
    theme.setAttribute("aria-label", root.dataset.theme === "dark" ? theme.dataset.light : theme.dataset.dark);
  }
  syncTheme();
  theme.addEventListener("click", () => {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    try { localStorage.setItem("codex-flow-theme", root.dataset.theme); } catch {}
    syncTheme();
  });
  const locale = el("language");
  const base = locale.href;
  const updateLocale = () => { locale.href = base + location.hash; };
  updateLocale();
  window.addEventListener("hashchange", updateLocale);

  const tasks = [...document.querySelectorAll(".task")];
  tasks.forEach(task => task.addEventListener("click", () => {
    tasks.forEach(b => b.setAttribute("aria-pressed", String(task === b)));
    el("brief-path").textContent = task.dataset.path;
    el("brief-text").textContent = task.dataset.brief;
  }));
  const toggle = el("conflict");
  function changeScope() {
    for (const node of [el("waves"), el("difference")])
      node.textContent = node.dataset[toggle.checked ? "on" : "off"];
    el("explore").href = "./demo/?limit=3&shared=" + Number(toggle.checked) + "&task=plan-test";
  }
  toggle.addEventListener("change", changeScope);
  changeScope();

  const methods = [...el("methods").children];
  methods.forEach((button, i) => button.addEventListener("click", () => {
    methods.forEach(b => b.setAttribute("aria-pressed", String(button === b)));
    el("zip").hidden = i === 0;
    el("pip").hidden = i === 1;
  }));

  let timer;
  const message = el("message");
  for (const button of document.querySelectorAll(".copy")) {
    button.setAttribute("aria-label", button.textContent.trim());
    button.addEventListener("click", async () => {
      const text = button.dataset.target === "command"
        ? document.querySelector(".install-option:not([hidden]) code").textContent
        : [el("brief-path").textContent, el("brief-text").textContent, button.dataset.rules].join("\n");
      try {
        await navigator.clipboard.writeText(text);
        clearTimeout(timer);
        message.textContent = message.dataset.done;
        message.hidden = false;
        timer = setTimeout(() => { message.hidden = true; }, 1700);
      } catch {
        // Preserve newlines on browsers that cannot write to the clipboard.
        const dialog = document.createElement("dialog");
        const area = document.createElement("textarea");
        area.value = text;
        area.readOnly = true;
        area.setAttribute("aria-label", message.dataset.fallback);
        const close = document.createElement("button");
        close.textContent = "OK";
        close.onclick = () => dialog.close();
        dialog.addEventListener("close", () => dialog.remove());
        dialog.append(message.dataset.fallback, area, close);
        document.body.append(dialog);
        dialog.showModal();
        area.select();
      }
    });
  }
})();
