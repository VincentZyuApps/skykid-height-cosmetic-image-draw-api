(() => {
    const controls = Array.from(document.querySelectorAll("[data-param]"));
    const knownControls = new Map(controls.map((control) => [control.dataset.param, control]));
    const customRows = document.getElementById("customRows");
    const status = document.getElementById("builderStatus");
    const outputs = {
        koishi: document.getElementById("koishiOutput"),
        suffix: document.getElementById("suffixOutput"),
        render: document.getElementById("renderOutput"),
        preview: document.getElementById("previewOutput"),
    };

    if (!customRows || !outputs.koishi || !outputs.suffix || !outputs.render || !outputs.preview) return;

    const setStatus = (message) => {
        if (!status) return;
        status.textContent = message || "";
        if (message) window.setTimeout(() => {
            if (status.textContent === message) status.textContent = "";
        }, 2200);
    };

    const fullUrl = (path, query) => {
        const url = new URL(path, window.location.href);
        url.search = query;
        return url.toString();
    };

    const buildQuery = () => {
        const params = new URLSearchParams();
        for (const control of controls) {
            const key = control.dataset.param;
            if (!key) continue;
            if (control.type === "checkbox") {
                if (control.checked) {
                    params.set(key, control.hasAttribute("data-value") ? control.dataset.value : "true");
                }
                continue;
            }
            const value = control.value.trim();
            if (value !== "") params.set(key, value);
        }
        for (const row of customRows.querySelectorAll(".custom-row")) {
            const key = row.querySelector(".custom-key").value.trim();
            const value = row.querySelector(".custom-value").value;
            if (key) params.set(key, value);
        }
        return params.toString();
    };

    const syncOutputs = () => {
        const query = buildQuery();
        outputs.koishi.value = query;
        outputs.suffix.value = query ? `?${query}` : "";
        outputs.render.value = fullUrl("/img/render", query);
        outputs.preview.value = fullUrl("/preview-html", query);
    };

    const addCustomRow = (key = "", value = "") => {
        const row = document.createElement("div");
        row.className = "custom-row";
        row.innerHTML = `
            <input class="custom-key" type="text" placeholder="参数名，例如 ts_color">
            <input class="custom-value" type="text" placeholder="参数值">
            <button class="mini-button remove-custom" type="button">删除</button>
        `;
        row.querySelector(".custom-key").value = key;
        row.querySelector(".custom-value").value = value;
        row.querySelector(".remove-custom").addEventListener("click", () => {
            row.remove();
            syncOutputs();
        });
        row.querySelectorAll("input").forEach((input) => input.addEventListener("input", syncOutputs));
        customRows.appendChild(row);
        return row;
    };

    const resetBuilder = (withBlankRow = true) => {
        for (const control of controls) {
            if (control.type === "checkbox") control.checked = false;
            else control.value = "";
        }
        customRows.innerHTML = "";
        if (withBlankRow) addCustomRow();
        syncOutputs();
    };

    const extractQuery = (value) => {
        let text = value.trim();
        if (!text) return "";
        if (/^https?:\/\//i.test(text)) {
            try {
                return new URL(text).search.slice(1);
            } catch {
                return "";
            }
        }
        const questionIndex = text.indexOf("?");
        if (questionIndex >= 0) text = text.slice(questionIndex + 1);
        return text.replace(/^\?/, "");
    };

    const setControlValue = (control, value) => {
        const enabled = ["1", "true", "yes", "on"].includes(value.toLowerCase());
        if (control.dataset.param === "show_project_logo") {
            control.value = String(enabled);
        } else if (control.type === "checkbox") {
            control.checked = control.dataset.value === "" ? value === "" : enabled;
        } else {
            control.value = value;
        }
    };

    document.getElementById("parseImport").addEventListener("click", () => {
        const query = extractQuery(document.getElementById("importInput").value);
        resetBuilder(false);
        if (!query) {
            addCustomRow();
            setStatus("没有解析到参数");
            return;
        }
        const unknown = [];
        for (const [key, value] of new URLSearchParams(query)) {
            const control = knownControls.get(key);
            if (control && !(key === "logo" && value !== "")) setControlValue(control, value);
            else unknown.push([key, value]);
        }
        if (unknown.length) unknown.forEach(([key, value]) => addCustomRow(key, value));
        else addCustomRow();
        syncOutputs();
        setStatus("已回填已有参数");
    });

    document.getElementById("resetBuilder").addEventListener("click", () => {
        document.getElementById("importInput").value = "";
        resetBuilder();
        setStatus("已清空");
    });
    document.getElementById("addCustom").addEventListener("click", () => addCustomRow());
    controls.forEach((control) => {
        control.addEventListener("input", syncOutputs);
        control.addEventListener("change", syncOutputs);
    });

    document.querySelectorAll("[data-copy-target]").forEach((button) => {
        button.addEventListener("click", async () => {
            const target = document.getElementById(button.dataset.copyTarget);
            const text = target ? target.value : "";
            if (!text) {
                setStatus("没有可复制的内容");
                return;
            }
            try {
                await navigator.clipboard.writeText(text);
            } catch {
                target.focus();
                target.select();
                document.execCommand("copy");
            }
            setStatus("已复制");
        });
    });

    document.querySelectorAll("[data-open-target]").forEach((button) => {
        button.addEventListener("click", () => {
            const target = document.getElementById(button.dataset.openTarget);
            if (target && target.value) window.open(target.value, "_blank", "noopener");
        });
    });

    resetBuilder();
})();
