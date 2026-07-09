(() => {
    const storageKey = "skykid-draw-doc-font-mode";
    const button = document.getElementById("fontToggle");
    if (!button) return;

    const ensureFontLoaded = () => {
        if (document.getElementById("customPageFont")) return;
        const style = document.createElement("style");
        style.id = "customPageFont";
        style.textContent = `
            @font-face {
                font-family: "LXGWWenKaiMono";
                src: url("/assets/fonts/LXGWWenKaiMono-Regular.ttf") format("truetype");
                font-display: swap;
            }
        `;
        document.head.appendChild(style);
    };

    const applyMode = (mode) => {
        const next = mode === "font" ? "font" : "system";
        if (next === "font") ensureFontLoaded();
        document.body.dataset.fontMode = next;
        button.textContent = next === "font" ? "使用系统默认" : "使用字体";
        button.setAttribute("aria-pressed", String(next === "font"));
        localStorage.setItem(storageKey, next);
    };

    applyMode(localStorage.getItem(storageKey) || "system");
    button.addEventListener("click", () => {
        applyMode(document.body.dataset.fontMode === "font" ? "system" : "font");
    });
})();
