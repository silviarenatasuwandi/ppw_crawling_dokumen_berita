document.addEventListener("DOMContentLoaded", () => {
  /* Konfirmasi sebelum submit form tertentu */
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const message = form.getAttribute("data-confirm");
      if (message && !window.confirm(message)) {
        event.preventDefault();
      }
    });
  });

  /* Sidebar responsif */
  const sidebar = document.getElementById("sidebar");
  const sidebarToggle = document.getElementById("sidebar-toggle");
  const sidebarClose = document.getElementById("sidebar-close");
  const sidebarBackdrop = document.getElementById("sidebar-backdrop");

  const setSidebarOpen = (open) => {
    if (!sidebar) return;
    sidebar.classList.toggle("is-open", open);
    if (sidebarBackdrop) sidebarBackdrop.classList.toggle("is-visible", open);
    if (sidebarToggle) sidebarToggle.setAttribute("aria-expanded", open ? "true" : "false");
    document.body.classList.toggle("sidebar-open", open);
  };

  if (sidebarToggle) {
    sidebarToggle.addEventListener("click", () => {
      setSidebarOpen(!sidebar.classList.contains("is-open"));
    });
  }
  if (sidebarClose) {
    sidebarClose.addEventListener("click", () => setSidebarOpen(false));
  }
  if (sidebarBackdrop) {
    sidebarBackdrop.addEventListener("click", () => setSidebarOpen(false));
  }
  if (sidebar) {
    sidebar.querySelectorAll(".nav-link").forEach((link) => {
      link.addEventListener("click", () => {
        if (window.matchMedia("(max-width: 1024px)").matches) {
          setSidebarOpen(false);
        }
      });
    });
  }
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && sidebar && sidebar.classList.contains("is-open")) {
      setSidebarOpen(false);
    }
  });

  /* Tab generik pada halaman preprocessing */
  document.querySelectorAll("[data-tabs]").forEach((container) => {
    const buttons = Array.from(container.querySelectorAll("[data-tab-target]"));
    const panels = Array.from(container.querySelectorAll(".tab-panel"));
    if (!buttons.length || !panels.length) return;

    const activate = (button) => {
      const targetId = button.getAttribute("data-tab-target");
      buttons.forEach((item) => {
        const active = item === button;
        item.classList.toggle("active", active);
        item.setAttribute("aria-selected", active ? "true" : "false");
      });
      panels.forEach((panel) => {
        panel.classList.toggle("active", panel.id === targetId);
      });
    };

    buttons.forEach((button) => {
      button.addEventListener("click", () => activate(button));
    });
  });

  /* Pemilih artikel otomatis submit saat nilai berubah */
  document.querySelectorAll("select[data-auto-submit]").forEach((select) => {
    select.addEventListener("change", () => {
      if (select.form) select.form.submit();
    });
  });

  /* Sinkronisasi slider dan input angka filter graph */
  const rangeEl = document.getElementById("min-similarity-range");
  const numEl = document.getElementById("min-similarity-input");
  const liveEl = document.getElementById("min-similarity-live");
  if (rangeEl && numEl) {
    const syncValue = (raw, updateNumber = true) => {
      const parsed = Number.parseFloat(raw);
      if (Number.isNaN(parsed)) return;
      const clamped = Math.min(1, Math.max(0, parsed));
      const formatted = clamped.toFixed(2);
      rangeEl.value = formatted;
      if (updateNumber || numEl.value === "") numEl.value = formatted;
      if (liveEl) liveEl.textContent = formatted;
    };

    rangeEl.addEventListener("input", () => syncValue(rangeEl.value));
    numEl.addEventListener("input", () => {
      if (numEl.value === "") return;
      const parsed = Number.parseFloat(numEl.value);
      if (!Number.isNaN(parsed) && parsed >= 0 && parsed <= 1) {
        rangeEl.value = parsed.toFixed(2);
        if (liveEl) liveEl.textContent = parsed.toFixed(2);
      }
    });
    numEl.addEventListener("blur", () => syncValue(numEl.value));
  }

  /* Tombol salin ringkasan */
  document.querySelectorAll("[data-copy-target]").forEach((button) => {
    button.addEventListener("click", async () => {
      const target = document.getElementById(button.getAttribute("data-copy-target"));
      if (!target) return;
      const originalLabel = button.innerHTML;
      try {
        const text = (target.innerText || target.textContent || "").trim();
        if (navigator.clipboard && window.isSecureContext) {
          await navigator.clipboard.writeText(text);
        } else {
          const helper = document.createElement("textarea");
          helper.value = text;
          helper.setAttribute("readonly", "");
          helper.style.position = "fixed";
          helper.style.opacity = "0";
          document.body.appendChild(helper);
          helper.select();
          document.execCommand("copy");
          document.body.removeChild(helper);
        }
        button.textContent = "Ringkasan disalin";
        window.setTimeout(() => {
          button.innerHTML = originalLabel;
        }, 1800);
      } catch (error) {
        button.textContent = "Gagal menyalin";
        window.setTimeout(() => {
          button.innerHTML = originalLabel;
        }, 1800);
      }
    });
  });
});
