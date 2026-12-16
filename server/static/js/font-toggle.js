(() => {
    const storageKey = "skykid-draw-doc-font-mode";
    const fontStyleUrl = "https://cdn.jsdelivr.net/npm/lxgw-wenkai-webfont@1.7.0/lxgwwenkaimono-regular.css";
    const button = document.getElementById("fontToggle");
    if (!button) return;

    const ensureFontLoaded = () => {
        if (document.getElementById("customPageFont")) return;
        const link = document.createElement("link");
        link.id = "customPageFont";
        link.rel = "stylesheet";
        link.href = fontStyleUrl;
        document.head.appendChild(link);
    };

    const applyMode = (mode) => {
        const next = mode === "font" ? "font" : "system";
        if (next === "font") ensureFontLoaded();
        document.body.dataset.fontMode = next;
        button.textContent = next === "font" ? "🖥️ 使用系统默认" : "🖋️ 使用字体";
        button.setAttribute("aria-pressed", String(next === "font"));
        localStorage.setItem(storageKey, next);
    };

    applyMode(localStorage.getItem(storageKey) || "system");
    button.addEventListener("click", () => {
        applyMode(document.body.dataset.fontMode === "font" ? "system" : "font");
    });
})();
