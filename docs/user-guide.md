# Lattice User Guide

This guide covers connecting to the Reticulum network, browsing and pinning NomadNet sites, hosting your own Micron (`.mu`) node, chatting over LXMF, and running Lattice against a headless Raspberry Pi.

---

## 1. First Launch & Connecting to Reticulum

Open the **Network** tab to view live Reticulum diagnostics, configured interfaces, and active paths.

### Standalone vs. Shared `rnsd`
- **Standalone (default):** Lattice starts its own embedded Reticulum instance using `~/.reticulum/config`.
- **Shared `rnsd`:** If `rnsd` is already running on your machine with `share_instance = Yes`, Lattice automatically detects and attaches to it (`MODE: SHARED RNSD`).

### Guided Interface & RNode Wizard
Click **+ ADD INTERFACE** (or **EDIT** on an existing interface) in the **Network** tab to configure Reticulum without hand-editing `~/.reticulum/config`:

- **AutoInterface:** Discovers peers on your local LAN/Wi-Fi automatically (great for testing between two devices on the same network).
- **TCPClientInterface:** Connects to a remote Reticulum transport node over the internet. The wizard includes preset community entry points if you don't have a local peer yet.
- **TCPServerInterface:** Listens on a TCP port so other Reticulum nodes can connect to you.
- **RNodeInterface (LoRa USB):** Connects to a flashed RNode over serial (`/dev/ttyACM0`, `/dev/ttyUSB0`, or `COMx` on Windows). Set frequency, bandwidth, spreading factor, coding rate, and TX power directly in the wizard.
  - *Linux / Raspberry Pi note:* Make sure your user is in the `dialout` group (`sudo usermod -aG dialout $USER`, then log out and back in) so Lattice can open serial ports.

> **Tip:** Click **APPLY & RESTART RNS** (or restart Lattice) after modifying interfaces so Reticulum reloads `~/.reticulum/config`.

---

## 2. Hosting Your Own NomadNet Node & Serving Micron Pages

Lattice includes a built-in NomadNet node host so you can publish `.mu` pages and downloadable files directly from the desktop app without running a separate NomadNet instance.

1. Go to the **Network** tab and click **NODE HOST**.
2. Check **Enable Personal NomadNet Node**.
3. Set your **Node Name** (this is broadcast in your RNS announce).
4. Choose or keep the default **Pages (.mu)** and **Files Dir** folders (click **OPEN** next to either field to open the folder in your file manager).
5. Click **SAVE & APPLY**.
   - Your **Node Hash** (32-character hex destination hash) is generated from a persistent `node_identity` file and displayed both in the **Node Host** dialog and in the top **Network** banner.
   - Click **COPY HASH** to share your node address (`<node_hash>:/page/index.mu`), and **ANNOUNCE** to broadcast your node immediately.

### Serving & Editing Micron (`.mu`) Pages
- Any file placed in **Pages (.mu)** is served at `/page/<relative_path>` (for example, `index.mu` → `<node_hash>:/page/index.mu`, `about.mu` → `<node_hash>:/page/about.mu`).
- Any file placed in **Files Dir** is served for download at `/file/<relative_path>`.
- Click **EDIT PAGES (.mu)** inside the **Node Host** dialog to create or edit `.mu` pages right inside Lattice:
  - Pick an existing page from the dropdown or enter a new path (e.g. `about.mu`).
  - Click **SAVE PAGE** to write the file and hot-reload the node host, or **SAVE & PREVIEW** to jump straight to that page in the **Browser** tab.
  - You can also click **BROWSE MY NODE** (or **BROWSE** in the Network banner) anytime to preview your live site.

---

## 3. Browsing NomadNet & Offline Pinning

1. Open the **Directory** tab (or the left rail in **Browser**) to see discovered `nomadnetwork.node` peers.
2. Click **BROWSE** on any node, or paste `<32-hex-hash>:/page/index.mu` into the **Browser** address bar.
3. **Tabs, Bookmarks & Forms:** Open multiple sites in tabs, bookmark favorite pages, and submit inline Micron forms.
4. **Offline Site Pinning:** Pin important `.mu` pages in the **Browser** tab so they stay cached locally and remain readable when a peer is offline or over intermittent LoRa links.

---

## 4. LXMF Messaging, `lxmf://` Links & Identity Backup

Open the **Chat** tab to send and receive encrypted LXMF messages.

- **Your LXMF Hash:** Displayed at the top of the **Chat** tab. Click **COPY** to copy your hash, or **IDENTITY / QR** to view your QR code and `lxmf://<hash>` URI.
- **Starting a Chat:** Click a discovered `lxmf.delivery` peer in the left list, paste a 32-character LXMF hash, or click/paste an `lxmf://<hash>` URI anywhere (Micron pages, Browser address bar, or Chat peer box) to jump directly to that conversation.
- **Attachments:** Attach images, files, or audio (`FIELD_IMAGE`, `FIELD_FILE_ATTACHMENTS`, `FIELD_AUDIO`) for interoperability with Sideband and NomadNet.
- **Propagation Nodes:** Select an `lxmf.propagation` node in the **Chat** bar for store-and-forward delivery when recipients are offline, and click **SYNC** to pull waiting messages.
- **Encrypted Identity Backup:** In **Chat → IDENTITY / QR**, export an encrypted backup string protected by a passphrase, or import a backup on another machine to keep the same LXMF identity.

---

## 5. File Transfers

- Clicking a downloadable file link (`/file/...`) on a NomadNet page queues it in the **Files** tab.
- Lattice tracks Reticulum Resource transfer progress live and lets you **Save As...** once complete.

---

## 6. Settings, Themes & Remote Raspberry Pi Mode

Click **SETTINGS** in the top bar to configure:

- **Appearance:** Switch between **YoRHa**, **Bunker**, **Platinum**, and **Graphite** themes.
- **Backend Profile (Embedded vs. Remote Pi):**
  - **EMBEDDED LOCAL:** Runs the FastAPI/RNS backend inside Lattice (default).
  - **REMOTE PI / SERVER:** Connects the desktop UI to a headless Lattice backend running on another machine (such as an always-on Raspberry Pi at `http://<pi-ip>:8000`).
  - To set up a headless Raspberry Pi node with auto-start on boot:
    ```bash
    ./packaging/linux/install-rpi.sh --headless --systemd
    sudo loginctl enable-linger "$USER"
    ```
- **Client & LXMF:** Set your LXMF display name, minimize-to-tray behavior, and desktop notifications.
- **Reticulum Core (`[reticulum]`) & Advanced INI:** Toggle `enable_transport`, `share_instance`, `shared_instance_port`, and `loglevel`, or switch to **ADVANCED (RAW INI)** to edit `~/.reticulum/config` directly.
