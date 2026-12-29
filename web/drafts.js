(() => {
  "use strict";

  // sessionStorage separates tabs and origins (including ports). The public
  // service session ID separates restarts. Never pass an authorization token.
  function withDraft(scope, fallback, action) {
    try {
      if (!scope || typeof scope !== "object" || Array.isArray(scope))
        return fallback;
      const { session, key, fingerprint } = scope;
      if (
        typeof session !== "string" ||
        !session.trim() ||
        typeof key !== "string" ||
        (key !== "main" && !/^[0-9a-f]{16}$/i.test(key)) ||
        typeof fingerprint !== "string" ||
        !/^[0-9a-f]{64}$/i.test(fingerprint)
      )
        return fallback;

      const name = `codex-flow:draft:v1:${session}:${key}:${fingerprint}`;
      return action(window.sessionStorage, name);
    } catch {
      // Storage access, quota, corrupt entries and invalid inputs are nonfatal.
      return fallback;
    }
  }

  // Encode only the editor string, even when empty or incomplete JSON.
  // write and clear report success. read returns null when no draft is usable.
  window.FlowDrafts = {
    write(scope, text) {
      if (typeof text !== "string") return false;
      return withDraft(scope, false, (storage, name) => {
        storage.setItem(name, JSON.stringify(text));
        return true;
      });
    },
    read(scope) {
      return withDraft(scope, null, (storage, name) => {
        const text = JSON.parse(storage.getItem(name));
        return typeof text === "string" ? text : null;
      });
    },
    clear(scope) {
      return withDraft(scope, false, (storage, name) => {
        storage.removeItem(name);
        return true;
      });
    },
  };
})();
