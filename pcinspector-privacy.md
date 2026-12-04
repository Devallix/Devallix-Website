# Privacy Policy — PC Inspector

**Effective date:** 30 November 2026
**Last updated:** 30 November 2026
**Developer:** Devallix — [https://www.devallix.com](https://www.devallix.com)

This policy explains how PC Inspector handles information. It applies to the desktop application and to its Microsoft Store listing.

---

## 1. The short version

PC Inspector is a local-only system monitor. It reads information from your computer and displays it to you. It does **not** send that information to Devallix, to Microsoft, or to any third party. There is no account, no telemetry, no analytics and no cloud service.

---

## 2. Information displayed in the app

To show the dashboard and detail pages, PC Inspector reads the following from the device it runs on:

- operating system name and version, computer hostname, local IP address and uptime;
- CPU model, core counts, clock frequency and per-core utilisation;
- physical and swap memory usage;
- disk partitions, capacity, free space and read/write activity;
- battery charge, charging state and estimated time remaining (where a battery exists);
- network byte counters;
- the list of running processes (PID, name, status, CPU %, memory usage);
- optional NVIDIA GPU information, when an NVIDIA GPU and the NVML library are available.

Some of this — for example the hostname, IP address and process names — can be considered personal information in some jurisdictions. It is processed **only on your device** and is shown only inside the app window.

---

## 3. What we do not do

PC Inspector does not:

- collect, transmit or store system metrics on a remote server;
- send telemetry, analytics, crash reports or usage data;
- require you to sign in or create an account;
- read your files, clipboard, keystrokes, browser history or communications;
- change Windows settings or pin itself to the taskbar or Start menu;
- run at startup or in the background after you close it;
- share information with advertisers or data brokers.

The app makes no network requests of its own. The only outbound action is when **you** click a website link; that link opens in your default browser, and your browser's and the destination website's policies then apply.

---

## 4. Information stored on your device

PC Inspector does not write metric data to disk. CPU, memory, network and disk history is kept in memory only and is discarded when the app closes.

The project includes an optional local preferences mechanism at `%USERPROFILE%\.sysmon\settings.json`, but the current release does not use it and does not create that file. If a future release enables user-configurable preferences, it will contain only display settings such as refresh interval and chart length — never metric history. You can delete the `.sysmon` folder from your user profile at any time.

---

## 5. Process termination

The **End Task** control lets you terminate a running process. It acts only after you select a process and confirm the action in a dialog. Windows permissions still apply: the app cannot end protected processes or processes owned by other users without the appropriate rights. No process actions are reported anywhere.

---

## 6. Legal basis and your control

Because all processing happens locally under your control, Devallix does not act as a remote data controller for the metrics shown. You control the app: closing it stops all collection, and no metric data is written to disk.

---

## 7. Children

PC Inspector is not directed at children under 13 and does not knowingly collect information from them.

---

## 8. Security

The app uses standard Windows APIs through `psutil` and Qt. It does not run with administrator rights by default and does not use undocumented APIs. As with any system tool, only use the process-termination feature on software you are authorised to manage.

---

## 9. Changes to this policy

If the app gains features that change how information is handled, this policy will be updated and the effective date above will change. The current version is always available in the app's **About → Privacy Policy** dialog and on the Store listing.

---

## 10. Contact

Questions about this policy or the app can be sent to **devallix@yahoo.com** or through the contact page at [https://www.devallix.com](https://www.devallix.com).
