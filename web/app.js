(() => {
  // Navigation & Theme
  const navDirectoryBtn = document.getElementById("nav-directory");
  const navBrowserBtn = document.getElementById("nav-browser");
  const navFilesBtn = document.getElementById("nav-files");
  const navChatBtn = document.getElementById("nav-chat");
  const viewDirectory = document.getElementById("view-directory");
  const viewBrowser = document.getElementById("view-browser");
  const viewFiles = document.getElementById("view-files");
  const viewChat = document.getElementById("view-chat");
  const themeToggleBtn = document.getElementById("theme-toggle");

  // Directory elements
  const tbody = document.getElementById("nodes-tbody");
  const searchInput = document.getElementById("search-input");
  const clearBtn = document.getElementById("clear-search");
  const refreshBtn = document.getElementById("refresh-btn");
  const rnsStatusEl = document.getElementById("rns-status");
  const wsStatusEl = document.getElementById("ws-status");
  const nodeCountEl = document.getElementById("node-count");

  // Browser elements
  const browserTabsEl = document.getElementById("browser-tabs");
  const newTabBtn = document.getElementById("new-tab-btn");
  const navBackBtn = document.getElementById("nav-back");
  const navForwardBtn = document.getElementById("nav-forward");
  const navReloadBtn = document.getElementById("nav-reload");
  const addressForm = document.getElementById("address-form");
  const addressInput = document.getElementById("address-input");
  const bookmarkBtn = document.getElementById("bookmark-btn");
  const sourceBtn = document.getElementById("source-btn");
  const nodesRailBtn = document.getElementById("nodes-rail-btn");
  const nodesRail = document.getElementById("nodes-rail");
  const nodesRailSearch = document.getElementById("nodes-rail-search");
  const nodesRailList = document.getElementById("nodes-rail-list");
  const drawerBtn = document.getElementById("drawer-btn");
  const closeDrawerBtn = document.getElementById("close-drawer-btn");
  const libraryDrawer = document.getElementById("library-drawer");
  const bookmarksListEl = document.getElementById("bookmarks-list");
  const historyListEl = document.getElementById("history-list");
  const clearHistoryBtn = document.getElementById("clear-history-btn");
  const browserMetaEl = document.getElementById("browser-meta");
  const pageContentEl = document.getElementById("page-content");
  const pageRawEl = document.getElementById("page-raw");

  /** @type {Map<string, any>} */
  const nodesMap = new Map();
  /** @type {string[]} */
  let nodeOrder = [];
  let searchQuery = "";
  let railQuery = "";
  let reconnectDelayMs = 1000;

  const themes = ["yorha", "bunker", "platinum", "graphite"];
  let currentTheme = localStorage.getItem("rns-theme") || "yorha";
  if (!themes.includes(currentTheme)) currentTheme = "yorha";

  function applyTheme(theme) {
    currentTheme = theme;
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("rns-theme", theme);
    themeToggleBtn.textContent = `THEME: ${theme.toUpperCase()}`;
  }

  themeToggleBtn.addEventListener("click", () => {
    const next = themes[(themes.indexOf(currentTheme) + 1) % themes.length];
    applyTheme(next);
  });
  applyTheme(currentTheme);

  function switchView(view) {
    viewDirectory.hidden = view !== "directory";
    viewBrowser.hidden = view !== "browser";
    viewFiles.hidden = view !== "files";
    viewChat.hidden = view !== "chat";
    navDirectoryBtn.classList.toggle("active", view === "directory");
    navBrowserBtn.classList.toggle("active", view === "browser");
    navFilesBtn.classList.toggle("active", view === "files");
    navChatBtn.classList.toggle("active", view === "chat");
  }

  navDirectoryBtn.addEventListener("click", () => switchView("directory"));
  navBrowserBtn.addEventListener("click", () => switchView("browser"));
  navFilesBtn.addEventListener("click", () => switchView("files"));
  navChatBtn.addEventListener("click", () => switchView("chat"));

  // --- Directory Logic ---
  function formatRelativeTime(unixSeconds) {
    if (!unixSeconds) return "—";
    const diff = Math.max(0, Math.floor(Date.now() / 1000 - unixSeconds));
    if (diff < 5) return "just now";
    if (diff < 60) return `${diff}s ago`;
    if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
    if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
    return `${Math.floor(diff / 86400)}d ago`;
  }

  function formatHash(hash) {
    if (!hash || hash.length <= 16) return hash || "";
    return `${hash.slice(0, 8)}…${hash.slice(-8)}`;
  }

  function setBadge(el, text, variant) {
    el.textContent = text;
    el.className = `badge ${variant}`;
  }

  function rebuildStableOrder() {
    nodeOrder = Array.from(nodesMap.keys()).sort((a, b) => {
      const na = nodesMap.get(a) || {};
      const nb = nodesMap.get(b) || {};
      const nameA = (na.display_name || "").trim().toLowerCase();
      const nameB = (nb.display_name || "").trim().toLowerCase();
      if (!nameA && nameB) return 1;
      if (nameA && !nameB) return -1;
      if (nameA !== nameB) return nameA.localeCompare(nameB);
      return a.localeCompare(b);
    });
  }

  function getFilteredNodes() {
    const q = searchQuery.trim().toLowerCase();
    const list = nodeOrder.map((h) => nodesMap.get(h)).filter(Boolean);
    if (!q) return list;
    return list.filter((n) => {
      const name = (n.display_name || "").toLowerCase();
      const hash = (n.destination_hash || "").toLowerCase();
      return name.includes(q) || hash.includes(q);
    });
  }

  function renderTable(highlightedHash = null) {
    const filtered = getFilteredNodes();
    nodeCountEl.textContent = `${nodesMap.size} ${nodesMap.size === 1 ? "node" : "nodes"}`;
    tbody.innerHTML = "";

    if (filtered.length === 0) {
      const tr = document.createElement("tr");
      tr.className = "empty-row";
      const td = document.createElement("td");
      td.colSpan = 6;
      td.textContent = searchQuery
        ? "No nodes match your search."
        : "Waiting for NomadNet announces...";
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }

    for (const node of filtered) {
      const tr = document.createElement("tr");
      if (highlightedHash && node.destination_hash === highlightedHash) {
        tr.classList.add("row-flash");
      }

      const tdName = document.createElement("td");
      if (node.display_name) {
        tdName.className = "node-name";
        const nameLink = document.createElement("a");
        nameLink.className = "mu-link";
        nameLink.href = "#";
        nameLink.textContent = node.display_name;
        nameLink.addEventListener("click", (e) => {
          e.preventDefault();
          openAddressInBrowser(`${node.destination_hash}:/page/index.mu`, false);
        });
        tdName.appendChild(nameLink);
      } else {
        tdName.className = "node-unnamed";
        tdName.textContent = "(unnamed node)";
      }
      tr.appendChild(tdName);

      const tdHash = document.createElement("td");
      const hashWrap = document.createElement("span");
      hashWrap.className = "hash-cell";
      hashWrap.title = node.destination_hash;

      const hashText = document.createElement("span");
      hashText.textContent = formatHash(node.destination_hash);
      hashWrap.appendChild(hashText);

      const copyBtn = document.createElement("button");
      copyBtn.type = "button";
      copyBtn.className = "copy-btn";
      copyBtn.textContent = "Copy";
      copyBtn.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(node.destination_hash);
          copyBtn.textContent = "Copied";
          setTimeout(() => { copyBtn.textContent = "Copy"; }, 1200);
        } catch {
          copyBtn.textContent = "Failed";
        }
      });
      hashWrap.appendChild(copyBtn);
      tdHash.appendChild(hashWrap);
      tr.appendChild(tdHash);

      const tdHops = document.createElement("td");
      tdHops.className = "num";
      tdHops.textContent = String(node.hops ?? 0);
      tr.appendChild(tdHops);

      const tdCount = document.createElement("td");
      tdCount.className = "num";
      tdCount.textContent = String(node.announce_count ?? 1);
      tr.appendChild(tdCount);

      const tdSeen = document.createElement("td");
      tdSeen.className = "num";
      tdSeen.textContent = formatRelativeTime(node.last_seen);
      if (node.last_seen) {
        tdSeen.title = new Date(node.last_seen * 1000).toISOString();
      }
      tr.appendChild(tdSeen);

      const tdAction = document.createElement("td");
      tdAction.className = "num";
      const browseBtn = document.createElement("button");
      browseBtn.type = "button";
      browseBtn.className = "btn-secondary btn-sm";
      browseBtn.textContent = "Browse";
      browseBtn.addEventListener("click", () => {
        openAddressInBrowser(`${node.destination_hash}:/page/index.mu`, true);
      });
      tdAction.appendChild(browseBtn);
      tr.appendChild(tdAction);

      tbody.appendChild(tr);
    }
    renderNodesRail();
  }

  function renderNodesRail() {
    if (!nodesRailList) return;
    const q = railQuery.trim().toLowerCase();
    const list = nodeOrder
      .map((h) => nodesMap.get(h))
      .filter(Boolean)
      .filter((n) => {
        if (!q) return true;
        return (
          (n.display_name || "").toLowerCase().includes(q) ||
          (n.destination_hash || "").toLowerCase().includes(q)
        );
      });

    nodesRailList.innerHTML = "";
    if (list.length === 0) {
      const li = document.createElement("li");
      li.className = "rail-node-meta";
      li.textContent = "No matching nodes";
      nodesRailList.appendChild(li);
      return;
    }

    for (const node of list) {
      const li = document.createElement("li");
      li.className = "library-item";

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "library-item-btn";
      btn.textContent = node.display_name || formatHash(node.destination_hash);
      btn.title = `${node.destination_hash} (${node.hops ?? 0} hops)`;
      btn.addEventListener("click", () => {
        openAddressInBrowser(`${node.destination_hash}:/page/index.mu`, false);
      });
      li.appendChild(btn);

      const meta = document.createElement("span");
      meta.className = "rail-node-meta";
      meta.textContent = `${node.hops ?? 0}h`;
      li.appendChild(meta);

      const newTabBtnEl = document.createElement("button");
      newTabBtnEl.type = "button";
      newTabBtnEl.className = "copy-btn";
      newTabBtnEl.textContent = "+";
      newTabBtnEl.title = "Open in new tab";
      newTabBtnEl.addEventListener("click", () => {
        openAddressInBrowser(`${node.destination_hash}:/page/index.mu`, true);
      });
      li.appendChild(newTabBtnEl);

      nodesRailList.appendChild(li);
    }
  }

  async function fetchHealth() {
    try {
      const res = await fetch("/api/health");
      if (!res.ok) throw new Error("Health check failed");
      const data = await res.json();
      if (data.rns && data.rns.connected) {
        setBadge(rnsStatusEl, "RNS: Connected", "badge-ok");
        rnsStatusEl.title = `Aspect: ${data.rns.aspect_filter}`;
      } else {
        setBadge(rnsStatusEl, "RNS: Offline", "badge-warn");
        rnsStatusEl.title = (data.rns && data.rns.error) || "Reticulum not connected";
      }
    } catch {
      setBadge(rnsStatusEl, "RNS: Error", "badge-err");
    }
  }

  async function fetchNodes() {
    try {
      const res = await fetch("/api/nodes?limit=200");
      if (!res.ok) return;
      const data = await res.json();
      nodesMap.clear();
      for (const node of data.nodes || []) {
        nodesMap.set(node.destination_hash, node);
      }
      rebuildStableOrder();
      renderTable();
    } catch {
      // Ignore transient fetch errors
    }
  }

  function connectWebSocket() {
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const url = `${proto}//${window.location.host}/ws/announces`;
    setBadge(wsStatusEl, "Stream: Connecting...", "badge-muted");

    const ws = new WebSocket(url);
    ws.addEventListener("open", () => {
      reconnectDelayMs = 1000;
      setBadge(wsStatusEl, "Stream: Live", "badge-ok");
    });
    ws.addEventListener("message", (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === "snapshot" && Array.isArray(msg.nodes)) {
          nodesMap.clear();
          for (const node of msg.nodes) {
            nodesMap.set(node.destination_hash, node);
          }
          rebuildStableOrder();
          renderTable();
        } else if (msg.type === "announce" && msg.node) {
          const isNew = !nodesMap.has(msg.node.destination_hash);
          nodesMap.set(msg.node.destination_hash, msg.node);
          if (isNew) {
            nodeOrder.push(msg.node.destination_hash);
          }
          renderTable(msg.node.destination_hash);
        }
      } catch {
        // Ignore malformed messages
      }
    });
    ws.addEventListener("close", () => {
      setBadge(wsStatusEl, "Stream: Reconnecting...", "badge-warn");
      setTimeout(connectWebSocket, reconnectDelayMs);
      reconnectDelayMs = Math.min(reconnectDelayMs * 2, 15000);
    });
    ws.addEventListener("error", () => ws.close());
  }

  searchInput.addEventListener("input", () => {
    searchQuery = searchInput.value;
    clearBtn.hidden = searchQuery.length === 0;
    renderTable();
  });

  clearBtn.addEventListener("click", () => {
    searchInput.value = "";
    searchQuery = "";
    clearBtn.hidden = true;
    renderTable();
    searchInput.focus();
  });

  refreshBtn.addEventListener("click", () => {
    fetchHealth();
    fetchNodes();
  });

  // --- Micron Browser Logic ---
  let nextTabId = 1;
  /** @type {Array<{id: number, title: string, address: string, html: string, raw: string, meta: string, loading: boolean, showRaw: boolean, stack: string[], stackIdx: number}>} */
  const tabs = [];
  let activeTabId = null;

  function createTab(initialTitle = "New Tab") {
    const tab = {
      id: nextTabId++,
      title: initialTitle,
      address: "",
      html: "",
      raw: "",
      meta: "",
      loading: false,
      showRaw: false,
      stack: [],
      stackIdx: -1,
    };
    tabs.push(tab);
    activeTabId = tab.id;
    renderBrowser();
    return tab;
  }

  function getActiveTab() {
    return tabs.find((t) => t.id === activeTabId) || null;
  }

  function closeTab(id) {
    const idx = tabs.findIndex((t) => t.id === id);
    if (idx === -1) return;
    tabs.splice(idx, 1);
    if (tabs.length === 0) {
      createTab();
      return;
    }
    if (activeTabId === id) {
      activeTabId = tabs[Math.max(0, idx - 1)].id;
    }
    renderBrowser();
  }

  function renderTabsBar() {
    browserTabsEl.innerHTML = "";
    for (const tab of tabs) {
      const el = document.createElement("div");
      el.className = `browser-tab ${tab.id === activeTabId ? "active" : ""}`;
      el.addEventListener("click", () => {
        activeTabId = tab.id;
        renderBrowser();
      });

      const titleSpan = document.createElement("span");
      titleSpan.className = "browser-tab-title";
      titleSpan.textContent = tab.title || "New Tab";
      el.appendChild(titleSpan);

      const closeBtn = document.createElement("button");
      closeBtn.type = "button";
      closeBtn.className = "browser-tab-close";
      closeBtn.textContent = "×";
      closeBtn.title = "Close tab";
      closeBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        closeTab(tab.id);
      });
      el.appendChild(closeBtn);

      browserTabsEl.appendChild(el);
    }
  }

  function renderBrowser() {
    renderTabsBar();
    const tab = getActiveTab();
    if (!tab) return;

    addressInput.value = tab.address;
    navBackBtn.disabled = tab.stackIdx <= 0;
    navForwardBtn.disabled = tab.stackIdx < 0 || tab.stackIdx >= tab.stack.length - 1;
    sourceBtn.textContent = tab.showRaw ? "Rendered" : "Raw .mu";

    if (tab.meta) {
      browserMetaEl.textContent = tab.meta;
      browserMetaEl.hidden = false;
    } else {
      browserMetaEl.hidden = true;
    }

    if (tab.loading) {
      pageContentEl.hidden = false;
      pageRawEl.hidden = true;
      pageContentEl.innerHTML = `<div class="browser-empty"><p>Fetching over Reticulum...</p></div>`;
      return;
    }

    if (tab.showRaw) {
      pageContentEl.hidden = true;
      pageRawEl.hidden = false;
      pageRawEl.textContent = tab.raw || "";
    } else {
      pageRawEl.hidden = true;
      pageContentEl.hidden = false;
      if (tab.html) {
        pageContentEl.innerHTML = tab.html;
      } else {
        pageContentEl.innerHTML =
          `<div class="browser-empty"><p>Enter a NomadNet destination hash above, or click <strong>Browse</strong> on any node in the Directory.</p></div>`;
      }
    }
  }

  async function navigateTab(tab, address, { pushHistory = true, refresh = false, formData = null } = {}) {
    const cleanAddr = address.trim();
    if (!cleanAddr) return;

    tab.loading = true;
    tab.address = cleanAddr;
    tab.meta = "";
    renderBrowser();

    try {
      const res = await fetch("/api/browse", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          address: cleanAddr,
          refresh,
          data: formData,
        }),
      });
      const payload = await res.json();
      if (!res.ok) {
        throw new Error(payload.detail || "Failed to load page");
      }

      tab.address = payload.address;
      tab.title = payload.title || payload.destination_hash;
      tab.html = payload.html;
      tab.raw = payload.raw_micron;
      tab.meta = payload.from_cache
        ? (payload.stale ? "Loaded from stale cache (node unreachable)" : "Loaded from local cache")
        : "Fetched live over Reticulum";

      if (pushHistory) {
        tab.stack = tab.stack.slice(0, tab.stackIdx + 1);
        tab.stack.push({ address: payload.address, formData });
        tab.stackIdx = tab.stack.length - 1;
      }
      fetchLibrary();
    } catch (err) {
      tab.html = `<div class="browser-empty"><p>Error: ${String(err.message || err).replace(/[<>&]/g, "")}</p></div>`;
      tab.raw = "";
      tab.meta = "Fetch failed";
    } finally {
      tab.loading = false;
      renderBrowser();
    }
  }

  function openAddressInBrowser(address, newTab = false, formData = null) {
    switchView("browser");
    const active = getActiveTab();
    const isEmptyTab =
      active && !active.address && !active.loading && active.stack.length === 0;
    const tab =
      newTab && !isEmptyTab
        ? createTab("Loading...")
        : active || createTab("Loading...");
    navigateTab(tab, address, { pushHistory: true, formData });
  }

  function collectFormFields(fieldsSpec) {
    const data = {};
    const tokens = fieldsSpec.split("|").map((s) => s.trim()).filter(Boolean);
    const inputs = pageContentEl.querySelectorAll("[data-mu-field]");

    for (const token of tokens) {
      if (token.includes("=")) {
        const [k, ...rest] = token.split("=");
        data[`var_${k.trim()}`] = rest.join("=");
      }
    }

    for (const input of inputs) {
      const name = input.getAttribute("data-mu-field");
      if (!name) continue;
      if (tokens.includes("*") || tokens.includes(name)) {
        if (input.type === "checkbox" || input.type === "radio") {
          if (input.checked) data[`field_${name}`] = input.value;
        } else {
          data[`field_${name}`] = input.value;
        }
      }
    }
    return data;
  }

  pageContentEl.addEventListener("click", (e) => {
    const link = e.target.closest("a.mu-link[data-mu-target]");
    if (!link) return;
    e.preventDefault();
    const target = link.getAttribute("data-mu-target");
    const isFile = link.getAttribute("data-mu-file") === "true";
    const fieldsSpec = link.getAttribute("data-mu-fields");
    const tab = getActiveTab();
    if (!tab || !target) return;

    if (isFile) {
      queueDownload(target);
      switchView("files");
      return;
    }

    const formData = fieldsSpec ? collectFormFields(fieldsSpec) : null;
    navigateTab(tab, target, { pushHistory: true, formData });
  });

  addressForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const tab = getActiveTab() || createTab();
    navigateTab(tab, addressInput.value, { pushHistory: true });
  });

  newTabBtn.addEventListener("click", () => createTab());

  navBackBtn.addEventListener("click", () => {
    const tab = getActiveTab();
    if (!tab || tab.stackIdx <= 0) return;
    tab.stackIdx -= 1;
    const entry = tab.stack[tab.stackIdx];
    navigateTab(tab, entry.address, { pushHistory: false, formData: entry.formData || null });
  });

  navForwardBtn.addEventListener("click", () => {
    const tab = getActiveTab();
    if (!tab || tab.stackIdx >= tab.stack.length - 1) return;
    tab.stackIdx += 1;
    const entry = tab.stack[tab.stackIdx];
    navigateTab(tab, entry.address, { pushHistory: false, formData: entry.formData || null });
  });

  navReloadBtn.addEventListener("click", () => {
    const tab = getActiveTab();
    if (!tab || !tab.address) return;
    const entry = tab.stack[tab.stackIdx] || {};
    navigateTab(tab, tab.address, { pushHistory: false, refresh: true, formData: entry.formData || null });
  });

  sourceBtn.addEventListener("click", () => {
    const tab = getActiveTab();
    if (!tab) return;
    tab.showRaw = !tab.showRaw;
    renderBrowser();
  });

  drawerBtn.addEventListener("click", () => {
    libraryDrawer.hidden = !libraryDrawer.hidden;
    if (!libraryDrawer.hidden) fetchLibrary();
  });

  if (closeDrawerBtn) {
    closeDrawerBtn.addEventListener("click", () => {
      libraryDrawer.hidden = true;
    });
  }

  nodesRailBtn.addEventListener("click", () => {
    nodesRail.hidden = !nodesRail.hidden;
  });

  nodesRailSearch.addEventListener("input", () => {
    railQuery = nodesRailSearch.value;
    renderNodesRail();
  });

  bookmarkBtn.addEventListener("click", async () => {
    const tab = getActiveTab();
    if (!tab || !tab.address) return;
    const entry = tab.stack[tab.stackIdx] || {};
    await fetch("/api/bookmarks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: tab.title || tab.address,
        address: tab.address,
        data: entry.formData || null,
      }),
    });
    fetchLibrary();
    nodesRail.hidden = false;
  });

  clearHistoryBtn.addEventListener("click", async () => {
    await fetch("/api/history", { method: "DELETE" });
    fetchLibrary();
  });

  async function fetchLibrary() {
    try {
      const [bRes, hRes] = await Promise.all([
        fetch("/api/bookmarks"),
        fetch("/api/history?limit=50"),
      ]);
      if (bRes.ok) {
        const bData = await bRes.json();
        bookmarksListEl.innerHTML = "";
        for (const bm of bData.bookmarks || []) {
          const li = document.createElement("li");
          li.className = "library-item";

          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "library-item-btn";
          btn.textContent = bm.title;
          btn.title = bm.address;
          btn.addEventListener("click", () => openAddressInBrowser(bm.address, false, bm.data || null));
          li.appendChild(btn);

          const del = document.createElement("button");
          del.type = "button";
          del.className = "copy-btn";
          del.textContent = "×";
          del.addEventListener("click", async () => {
            await fetch(`/api/bookmarks/${bm.id}`, { method: "DELETE" });
            fetchLibrary();
          });
          li.appendChild(del);
          bookmarksListEl.appendChild(li);
        }
      }

      if (hRes.ok) {
        const hData = await hRes.json();
        historyListEl.innerHTML = "";
        for (const item of hData.history || []) {
          const li = document.createElement("li");
          li.className = "library-item";
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "library-item-btn";
          btn.textContent = item.title || item.address;
          btn.title = item.address;
          btn.addEventListener("click", () => openAddressInBrowser(item.address, false));
          li.appendChild(btn);
          historyListEl.appendChild(li);
        }
      }
    } catch {
      // Ignore transient errors
    }
  }

  // --- File Share & Media Manager ---
  const downloadForm = document.getElementById("download-form");
  const downloadAddressInput = document.getElementById("download-address-input");
  const downloadsTbody = document.getElementById("downloads-tbody");
  const mediaPreviewPanel = document.getElementById("media-preview-panel");
  const previewTitleEl = document.getElementById("preview-title");
  const previewBodyEl = document.getElementById("preview-body");
  const closePreviewBtn = document.getElementById("close-preview-btn");

  /** @type {Map<number, any>} */
  const downloadsMap = new Map();

  function formatBytes(bytes) {
    if (!bytes) return "—";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function statusBadgeClass(status) {
    if (status === "completed") return "badge-ok";
    if (status === "downloading") return "badge-accent";
    if (status === "failed") return "badge-err";
    if (status === "cancelled") return "badge-warn";
    return "badge-muted";
  }

  function renderDownloads() {
    const items = Array.from(downloadsMap.values()).sort(
      (a, b) => (b.created_at || 0) - (a.created_at || 0)
    );
    downloadsTbody.innerHTML = "";
    if (items.length === 0) {
      const tr = document.createElement("tr");
      tr.className = "empty-row";
      const td = document.createElement("td");
      td.colSpan = 5;
      td.textContent = "NO TRANSFERS QUEUED. CLICK A /file/ LINK IN THE BROWSER OR QUEUE ONE ABOVE.";
      tr.appendChild(td);
      downloadsTbody.appendChild(tr);
      return;
    }

    for (const dl of items) {
      const tr = document.createElement("tr");

      const tdName = document.createElement("td");
      tdName.className = "node-name";
      tdName.textContent = dl.filename;
      tdName.title = `${dl.destination_hash}${dl.remote_path}${dl.error ? ` — ${dl.error}` : ""}`;
      tr.appendChild(tdName);

      const tdStatus = document.createElement("td");
      const badge = document.createElement("span");
      badge.className = `badge ${statusBadgeClass(dl.status)}`;
      badge.textContent = String(dl.status || "queued").toUpperCase();
      tdStatus.appendChild(badge);
      tr.appendChild(tdStatus);

      const tdProg = document.createElement("td");
      const progWrap = document.createElement("div");
      progWrap.className = "progress-wrap";
      const track = document.createElement("div");
      track.className = "progress-track";
      const fill = document.createElement("div");
      fill.className = "progress-fill";
      const pct = Math.round((dl.progress || 0) * 100);
      fill.style.width = `${pct}%`;
      track.appendChild(fill);
      const pctLabel = document.createElement("span");
      pctLabel.className = "progress-pct";
      pctLabel.textContent = `${pct}%`;
      progWrap.appendChild(track);
      progWrap.appendChild(pctLabel);
      tdProg.appendChild(progWrap);
      tr.appendChild(tdProg);

      const tdSize = document.createElement("td");
      tdSize.className = "num";
      tdSize.textContent = formatBytes(dl.size_bytes || dl.received_bytes);
      tr.appendChild(tdSize);

      const tdActions = document.createElement("td");
      tdActions.className = "num";

      if (dl.status === "completed") {
        const previewBtn = document.createElement("button");
        previewBtn.type = "button";
        previewBtn.className = "btn-secondary btn-sm";
        previewBtn.textContent = "PREVIEW";
        previewBtn.addEventListener("click", () => openMediaPreview(dl));
        tdActions.appendChild(previewBtn);

        const saveLink = document.createElement("a");
        saveLink.className = "btn-secondary btn-sm";
        saveLink.style.marginLeft = "6px";
        saveLink.style.textDecoration = "none";
        saveLink.href = `/api/downloads/${dl.id}/content`;
        saveLink.download = dl.filename;
        saveLink.textContent = "SAVE";
        tdActions.appendChild(saveLink);
      } else if (dl.status === "queued" || dl.status === "downloading") {
        const cancelBtn = document.createElement("button");
        cancelBtn.type = "button";
        cancelBtn.className = "btn-secondary btn-sm";
        cancelBtn.textContent = "CANCEL";
        cancelBtn.addEventListener("click", async () => {
          await fetch(`/api/downloads/${dl.id}/cancel`, { method: "POST" });
        });
        tdActions.appendChild(cancelBtn);
      }

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "copy-btn";
      delBtn.style.marginLeft = "6px";
      delBtn.textContent = "Delete";
      delBtn.title = "Delete";
      delBtn.addEventListener("click", async () => {
        const res = await fetch(`/api/downloads/${dl.id}`, { method: "DELETE" });
        if (res.ok) {
          downloadsMap.delete(dl.id);
          renderDownloads();
        }
      });
      tdActions.appendChild(delBtn);

      tr.appendChild(tdActions);
      downloadsTbody.appendChild(tr);
    }
  }

  async function openMediaPreview(dl) {
    const url = `/api/downloads/${dl.id}/content`;
    const mime = dl.mime_type || "application/octet-stream";
    previewTitleEl.textContent = `■ PREVIEW // ${dl.filename}`;
    previewBodyEl.innerHTML = "";
    mediaPreviewPanel.hidden = false;

    if (mime.startsWith("image/")) {
      const img = document.createElement("img");
      img.src = url;
      img.alt = dl.filename;
      previewBodyEl.appendChild(img);
    } else if (mime.startsWith("audio/")) {
      const audio = document.createElement("audio");
      audio.controls = true;
      audio.src = url;
      previewBodyEl.appendChild(audio);
    } else if (mime.startsWith("video/")) {
      const video = document.createElement("video");
      video.controls = true;
      video.src = url;
      previewBodyEl.appendChild(video);
    } else if (mime === "application/pdf") {
      const frame = document.createElement("iframe");
      frame.src = url;
      frame.style.width = "100%";
      frame.style.height = "520px";
      frame.style.border = "1px solid var(--border)";
      previewBodyEl.appendChild(frame);
    } else if (mime.startsWith("text/") || mime === "application/json") {
      const res = await fetch(url);
      const text = await res.text();
      const pre = document.createElement("pre");
      pre.className = "preview-text";
      pre.textContent = text;
      previewBodyEl.appendChild(pre);
    } else {
      const p = document.createElement("p");
      p.textContent = `Inline preview not available for ${mime}. Use SAVE to download.`;
      previewBodyEl.appendChild(p);
    }
  }

  closePreviewBtn.addEventListener("click", () => {
    mediaPreviewPanel.hidden = true;
    previewBodyEl.innerHTML = "";
  });

  async function queueDownload(address) {
    const clean = address.trim();
    if (!clean) return;
    const res = await fetch("/api/downloads", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ address: clean }),
    });
    if (res.ok) {
      const rec = await res.json();
      downloadsMap.set(rec.id, rec);
      renderDownloads();
    }
  }

  downloadForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    await queueDownload(downloadAddressInput.value);
    downloadAddressInput.value = "";
  });

  async function fetchDownloads() {
    try {
      const res = await fetch("/api/downloads");
      if (!res.ok) return;
      const data = await res.json();
      downloadsMap.clear();
      for (const dl of data.downloads || []) {
        downloadsMap.set(dl.id, dl);
      }
      renderDownloads();
    } catch {
      // Ignore transient errors
    }
  }

  function connectDownloadsWebSocket() {
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${window.location.host}/ws/downloads`);
    ws.addEventListener("message", (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === "snapshot" && Array.isArray(msg.downloads)) {
          downloadsMap.clear();
          for (const dl of msg.downloads) {
            downloadsMap.set(dl.id, dl);
          }
          renderDownloads();
        } else if (msg.type === "download" && msg.download) {
          downloadsMap.set(msg.download.id, msg.download);
          renderDownloads();
        }
      } catch {
        // Ignore malformed messages
      }
    });
    ws.addEventListener("close", () => {
      setTimeout(connectDownloadsWebSocket, 3000);
    });
    ws.addEventListener("error", () => ws.close());
  }

  // --- LXMF Chat ---
  const lxmfMyAddressEl = document.getElementById("lxmf-my-address");
  const lxmfCopyBtn = document.getElementById("lxmf-copy-btn");
  const lxmfAnnounceBtn = document.getElementById("lxmf-announce-btn");
  const lxmfPropInput = document.getElementById("lxmf-prop-input");
  const lxmfPropBtn = document.getElementById("lxmf-prop-btn");
  const lxmfPeerForm = document.getElementById("lxmf-peer-form");
  const lxmfPeerInput = document.getElementById("lxmf-peer-input");
  const lxmfFriendsList = document.getElementById("lxmf-friends-list");
  const lxmfConversationsList = document.getElementById("lxmf-conversations-list");
  const lxmfPeersList = document.getElementById("lxmf-peers-list");
  const lxmfBlockedList = document.getElementById("lxmf-blocked-list");
  const chatHeaderEl = document.getElementById("chat-header");
  const chatPeerActions = document.getElementById("chat-peer-actions");
  const chatFriendBtn = document.getElementById("chat-friend-btn");
  const chatBlockBtn = document.getElementById("chat-block-btn");
  const chatClearBtn = document.getElementById("chat-clear-btn");
  const chatMessagesEl = document.getElementById("chat-messages");
  const chatSendForm = document.getElementById("chat-send-form");
  const chatMsgInput = document.getElementById("chat-msg-input");
  const chatSendBtn = document.getElementById("chat-send-btn");

  let activeChatPeer = "";
  let chatMessages = [];

  async function fetchLxmfIdentity() {
    try {
      const res = await fetch("/api/lxmf/identity");
      if (!res.ok) return;
      const data = await res.json();
      lxmfMyAddressEl.value = data.address || "(offline)";
    } catch {
      // Ignore
    }
  }

  lxmfCopyBtn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(lxmfMyAddressEl.value);
      lxmfCopyBtn.textContent = "Copied";
      setTimeout(() => { lxmfCopyBtn.textContent = "Copy"; }, 1200);
    } catch {
      // Ignore
    }
  });

  lxmfAnnounceBtn.addEventListener("click", async () => {
    await fetch("/api/lxmf/announce", { method: "POST" });
  });

  async function fetchConversations() {
    try {
      const res = await fetch("/api/lxmf/conversations");
      if (!res.ok) return;
      const data = await res.json();

      lxmfConversationsList.innerHTML = "";
      for (const conv of data.conversations || []) {
        const li = document.createElement("li");
        li.className = "library-item";
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "library-item-btn";
        btn.textContent = `${conv.display_name || formatHash(conv.peer_hash)} (${conv.message_count})`;
        btn.addEventListener("click", () => openConversation(conv.peer_hash));
        li.appendChild(btn);
        lxmfConversationsList.appendChild(li);
      }

      lxmfPeersList.innerHTML = "";
      for (const peer of data.peers || []) {
        const li = document.createElement("li");
        li.className = "library-item";
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "library-item-btn";
        btn.textContent = peer.display_name || formatHash(peer.destination_hash);
        btn.addEventListener("click", () => openConversation(peer.destination_hash));
        li.appendChild(btn);
        lxmfPeersList.appendChild(li);
      }
    } catch {
      // Ignore
    }
  }

  function renderChatMessages() {
    chatMessagesEl.innerHTML = "";
    for (const m of chatMessages) {
      const div = document.createElement("div");
      div.className = `chat-bubble ${m.direction === "out" ? "out" : "in"}`;

      const meta = document.createElement("div");
      meta.className = "chat-bubble-meta";
      meta.style.display = "flex";
      meta.style.justifyContent = "space-between";
      meta.style.gap = "8px";

      const label = document.createElement("span");
      const statusText = m.status === "timeout" ? "timed out after 5m" : (m.status || "");
      label.textContent = m.direction === "out" ? `YOU [${statusText}]` : "PEER";
      meta.appendChild(label);

      if (m.direction === "out" && m.status === "sending") {
        const cancelBtn = document.createElement("button");
        cancelBtn.type = "button";
        cancelBtn.className = "copy-btn";
        cancelBtn.textContent = "Cancel";
        cancelBtn.addEventListener("click", async () => {
          await fetch(`/api/lxmf/messages/${m.id}/cancel`, { method: "POST" });
        });
        meta.appendChild(cancelBtn);
      } else if (
        m.direction === "out" &&
        (m.status === "failed" || m.status === "timeout" || m.status === "cancelled")
      ) {
        const retryBtn = document.createElement("button");
        retryBtn.type = "button";
        retryBtn.className = "copy-btn";
        retryBtn.textContent = "Retry";
        retryBtn.addEventListener("click", async () => {
          await fetch(`/api/lxmf/messages/${m.id}/retry`, { method: "POST" });
        });
        meta.appendChild(retryBtn);
      }

      div.appendChild(meta);

      const body = document.createElement("div");
      body.textContent = m.content || "";
      div.appendChild(body);

      chatMessagesEl.appendChild(div);
    }
    chatMessagesEl.scrollTop = chatMessagesEl.scrollHeight;
  }

  async function openConversation(peerHash) {
    activeChatPeer = peerHash.trim().toLowerCase();
    chatHeaderEl.textContent = `PEER: ${activeChatPeer}`;
    chatPeerActions.hidden = false;
    chatMsgInput.disabled = false;
    chatSendBtn.disabled = false;

    const res = await fetch(`/api/lxmf/messages/${activeChatPeer}`);
    if (res.ok) {
      const data = await res.json();
      chatMessages = data.messages || [];
      renderChatMessages();
    }
  }

  async function fetchFriendsAndBlocked() {
    try {
      const [fRes, bRes, pRes] = await Promise.all([
        fetch("/api/lxmf/friends"),
        fetch("/api/lxmf/blocked"),
        fetch("/api/lxmf/propagation"),
      ]);
      if (fRes.ok) {
        const fData = await fRes.json();
        lxmfFriendsList.innerHTML = "";
        for (const f of fData.friends || []) {
          const li = document.createElement("li");
          li.className = "library-item";
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "library-item-btn";
          btn.textContent = `★ ${f.alias || formatHash(f.peer_hash)}`;
          btn.addEventListener("click", () => openConversation(f.peer_hash));
          li.appendChild(btn);

          const del = document.createElement("button");
          del.type = "button";
          del.className = "copy-btn";
          del.textContent = "×";
          del.addEventListener("click", async () => {
            await fetch(`/api/lxmf/friends/${f.peer_hash}`, { method: "DELETE" });
            fetchFriendsAndBlocked();
            fetchConversations();
          });
          li.appendChild(del);
          lxmfFriendsList.appendChild(li);
        }
      }
      if (bRes.ok) {
        const bData = await bRes.json();
        lxmfBlockedList.innerHTML = "";
        for (const b of bData.blocked || []) {
          const li = document.createElement("li");
          li.className = "library-item";
          const span = document.createElement("span");
          span.className = "rail-node-meta";
          span.textContent = formatHash(b.peer_hash);
          li.appendChild(span);

          const unb = document.createElement("button");
          unb.type = "button";
          unb.className = "copy-btn";
          unb.textContent = "Unblock";
          unb.addEventListener("click", async () => {
            await fetch(`/api/lxmf/blocked/${b.peer_hash}`, { method: "DELETE" });
            fetchFriendsAndBlocked();
            fetchConversations();
          });
          li.appendChild(unb);
          lxmfBlockedList.appendChild(li);
        }
      }
      if (pRes.ok) {
        const pData = await pRes.json();
        lxmfPropInput.value = pData.propagation_node || "";
      }
    } catch {
      // Ignore
    }
  }

  lxmfPropBtn.addEventListener("click", async () => {
    await fetch("/api/lxmf/propagation", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ node_hash: lxmfPropInput.value.trim() }),
    });
    fetchFriendsAndBlocked();
  });

  chatFriendBtn.addEventListener("click", async () => {
    if (!activeChatPeer) return;
    await fetch("/api/lxmf/friends", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ peer_hash: activeChatPeer, alias: "" }),
    });
    fetchFriendsAndBlocked();
    fetchConversations();
  });

  chatBlockBtn.addEventListener("click", async () => {
    if (!activeChatPeer) return;
    await fetch("/api/lxmf/blocked", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ peer_hash: activeChatPeer, reason: "Blocked by user" }),
    });
    fetchFriendsAndBlocked();
    fetchConversations();
  });

  chatClearBtn.addEventListener("click", async () => {
    if (!activeChatPeer) return;
    await fetch(`/api/lxmf/messages/${activeChatPeer}`, { method: "DELETE" });
    chatMessages = [];
    renderChatMessages();
    fetchConversations();
  });

  lxmfPeerForm.addEventListener("submit", (e) => {
    e.preventDefault();
    if (lxmfPeerInput.value.trim()) {
      openConversation(lxmfPeerInput.value.trim());
      lxmfPeerInput.value = "";
    }
  });

  chatSendForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const content = chatMsgInput.value.trim();
    if (!activeChatPeer || !content) return;
    chatMsgInput.value = "";
    await fetch("/api/lxmf/send", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ peer_hash: activeChatPeer, content }),
    });
  });

  function connectMessagesWebSocket() {
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${window.location.host}/ws/messages`);
    ws.addEventListener("message", (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === "message" && msg.message) {
          const item = msg.message;
          if (item.peer_hash === activeChatPeer) {
            const idx = chatMessages.findIndex((m) => m.id === item.id);
            if (idx !== -1) chatMessages[idx] = item;
            else chatMessages.push(item);
            renderChatMessages();
          }
          fetchConversations();
        }
      } catch {
        // Ignore
      }
    });
    ws.addEventListener("close", () => setTimeout(connectMessagesWebSocket, 3000));
    ws.addEventListener("error", () => ws.close());
  }

  // Init
  createTab();
  setInterval(() => renderTable(), 15000);
  fetchHealth();
  fetchNodes();
  fetchLibrary();
  fetchDownloads();
  fetchLxmfIdentity();
  fetchConversations();
  fetchFriendsAndBlocked();
  connectWebSocket();
  connectDownloadsWebSocket();
  connectMessagesWebSocket();
})();
