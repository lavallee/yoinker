document.documentElement.classList.add("js");

async function copyText(button, text) {
  const original = button.textContent;

  try {
    await navigator.clipboard.writeText(text.trim());
    button.textContent = "Copied";
  } catch {
    button.textContent = "Select + copy";
  }

  window.setTimeout(() => {
    button.textContent = original;
  }, 1800);
}

document.querySelectorAll("[data-copy-target]").forEach((button) => {
  button.addEventListener("click", () => {
    const target = document.getElementById(button.dataset.copyTarget);
    if (target) copyText(button, target.textContent);
  });
});

document.querySelectorAll("[data-copy-text]").forEach((button) => {
  button.addEventListener("click", () => {
    const label = button.querySelector("em");
    copyText(label || button, button.dataset.copyText);
  });
});

/* Theme toggle (respects prefers-color-scheme by default) */
const themeToggle = document.getElementById("theme-toggle");
if (themeToggle) {
  const saved = window.localStorage.getItem("yoinker-theme");
  if (saved === "light" || saved === "dark") {
    document.documentElement.setAttribute("data-theme", saved);
  }

  function currentTheme() {
    const explicit = document.documentElement.getAttribute("data-theme");
    if (explicit) return explicit;
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }

  function syncThemeLabel() {
    themeToggle.textContent = currentTheme() === "dark" ? "Light" : "Dark";
  }

  syncThemeLabel();
  themeToggle.addEventListener("click", () => {
    const next = currentTheme() === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    window.localStorage.setItem("yoinker-theme", next);
    syncThemeLabel();
  });
}

/* Hero Command Bar switcher */
const heroCmd = document.getElementById("hero-cmd");
const heroHint = document.getElementById("hero-cmd-hint");
const cmdTabs = document.querySelectorAll(".cmd-tab");

cmdTabs.forEach((tab) => {
  tab.addEventListener("click", () => {
    cmdTabs.forEach((t) => {
      const active = t === tab;
      t.classList.toggle("is-active", active);
      t.setAttribute("aria-selected", String(active));
    });
    if (heroCmd) heroCmd.textContent = tab.dataset.cmd || "";
    if (heroHint) heroHint.textContent = tab.dataset.hint || "";
  });
});

/* Interactive Decision Timeline & supersedes Preview */
const RECORDS = {
  "dep-v1": {
    id: "github-sverweij-dependency-cruiser",
    title: "dependency-cruiser (initial assessment)",
    badge: "Try · Mixed",
    badgeClass: "pill-try",
    lineageHtml:
      '<code>dep-cruiser v1</code> <span aria-hidden="true">→</span> superseded by <code>dep-cruiser v2</code> (after CI trial)',
    evidenceHtml:
      '<strong>Evidence:</strong> Pinned commit <code>1f28f44a</code> (<code>README.md</code>, <code>doc/rules-reference.md</code>). Bounded trial scoped to one package-boundary regression fixture.',
    transfers: [
      { label: "Adopted", cls: "pill-borrow", text: 'Named <code>from</code>/<code>to</code> boundary contract' },
      { label: "Try", cls: "pill-try", text: "Single CI boundary rule vs. ESLint baseline" },
      { label: "Rejected", cls: "pill-reject", text: "Architecture diagrams as canonical truth" },
    ],
    cmd: "python3 skills/yoinker/scripts/record.py timeline --format html skills/yoinker/schemas/examples/assessment.md",
  },
  "skills-v1": {
    id: "github-example-org-agent-skills",
    title: "example-org/agent-skills (schema example)",
    badge: "Deferred · Track",
    badgeClass: "pill-track",
    lineageHtml:
      '<code>agent-skills</code> <span aria-hidden="true">⋯</span> relates to <code>dep-cruiser v1</code> · reopen when evaluation results ship',
    evidenceHtml:
      '<strong>Evidence:</strong> Shipped fixture <code>skills/yoinker/schemas/examples/assessment.md</code> (commit <code>01234567</code>). Linked to <code>lead:3f1c2a9b…</code>.',
    transfers: [
      { label: "Deferred", cls: "pill-track", text: "Review skill with rubric file (watch for eval results)" },
      { label: "Rejected", cls: "pill-reject", text: "Bundled installer (writes global agent config)" },
    ],
    cmd: "python3 skills/yoinker/scripts/record.py validate skills/yoinker/schemas/examples/assessment.md",
  },
  "dep-v2": {
    id: "github-sverweij-dependency-cruiser-v2",
    title: "dependency-cruiser (post-trial adoption)",
    badge: "Adopted · Borrow",
    badgeClass: "pill-borrow",
    lineageHtml:
      '<code>dep-cruiser v2</code> <span aria-hidden="true">←</span> <strong>supersedes</strong> <code>dep-cruiser v1</code> (trial passed in CI)',
    evidenceHtml:
      '<strong>Evidence:</strong> Outcome log confirmed 1-rule CI gate caught drift in 1.4s with zero false positives; recorded via <code>record.py set --supersedes</code>.',
    transfers: [
      { label: "Adopted", cls: "pill-borrow", text: "Executable CI boundary rule promoted to required check" },
      { label: "Deferred", cls: "pill-track", text: "Monorepo-wide alias graph expansion" },
      { label: "Rejected", cls: "pill-reject", text: "Auto-generated SVG architecture posters" },
    ],
    cmd: "python3 skills/yoinker/scripts/record.py set docs/yoinker/dep-v2.md --disposition borrow --supersedes github-sverweij-dependency-cruiser",
  },
};

const recordCards = document.querySelectorAll("[data-record-id]");
const lineageNodes = document.querySelectorAll("[data-record-node]");
const inspId = document.getElementById("insp-id");
const inspTitle = document.getElementById("insp-title");
const inspBadge = document.getElementById("insp-badge");
const inspEvidence = document.getElementById("insp-evidence");
const inspTransfers = document.getElementById("insp-transfers");
const inspCmd = document.getElementById("insp-cmd");
const lineageText = document.getElementById("preview-lineage-text");

function selectRecord(id) {
  const rec = RECORDS[id];
  if (!rec) return;

  recordCards.forEach((card) => {
    const active = card.dataset.recordId === id;
    card.classList.toggle("is-active", active);
    card.setAttribute("aria-selected", String(active));
  });

  lineageNodes.forEach((node) => {
    node.classList.toggle("is-selected", node.dataset.recordNode === id);
  });

  if (inspId) inspId.textContent = rec.id;
  if (inspTitle) inspTitle.textContent = rec.title;
  if (inspBadge) {
    inspBadge.textContent = rec.badge;
    inspBadge.className = `verdict-pill ${rec.badgeClass}`;
  }
  if (inspEvidence) inspEvidence.innerHTML = rec.evidenceHtml;
  if (lineageText) lineageText.innerHTML = rec.lineageHtml;
  if (inspTransfers) {
    inspTransfers.innerHTML = rec.transfers
      .map(
        (t) =>
          `<li><span class="mini-verdict ${t.cls}">${t.label}</span> <span>${t.text}</span></li>`
      )
      .join("");
  }
  if (inspCmd) inspCmd.textContent = rec.cmd;
}

recordCards.forEach((card) => {
  card.addEventListener("click", () => selectRecord(card.dataset.recordId));
});

lineageNodes.forEach((node) => {
  node.addEventListener("click", () => selectRecord(node.dataset.recordNode));
  node.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      selectRecord(node.dataset.recordNode);
    }
  });
});
