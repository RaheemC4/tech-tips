## Tech Lounge Tweaks for Windows 11

Download **TechLoungeTweaks.zip** under Assets, extract it and run **TechLoungeTweaks-Setup.exe**. Existing installations with the current tray updater can use **… → Updates → Check now**. [Watch the 48-second 4K tour](https://github.com/RaheemC4/tech-tips/raw/refs/heads/main/docs/techlounge-feature-tour.mp4).

## What’s new

- **Reduce Memory** now explains why Windows asks for administrator permission and which program to expect. Cancel before cleanup if the prompt is unexpected. Setup and uninstall also identify the memory helper or Windows PowerShell. The launcher checks the installed helper against its bundled copy before manual cleanup.

- Setup and silent updates add **Clear temporary files** and **Reduce Memory** to the desktop menu without refreshing the desktop icon cache. Only manual Reduce Memory shows the RAM freed notice. Disk cleanup shows before-and-after readings and any decrease in available RAM.
- **Automatic DWM cleanup** defaults to on for eligible Windows 11 installations. Background updates never prompt. When administrator approval is needed, setup finishes automatically on your next approved app launch, Reduce Memory or elevated tray action. It checks once a minute and requires at least 512 MiB in DWM, at most 15% RAM available and 60 seconds idle. It skips games, presentations and fullscreen windows and waits 30 minutes between attempts. Standby clearing requires separate confirmation and Microsoft RAMMap.
- The tray reuses the account identifier for worker permissions and releases stale game priority exclusions.

- **Hardware inspector** is available from More tools, System info, Ctrl + K and the tray menu. Compare USB, PCIe, NVMe, SATA, display, memory and network links. Check battery readings, drive health, unused ports and missing drivers where available.
- **Board and Tree** show how devices connect. **History** records observed connections, link changes and possible drive dropouts. **Leftovers** lists remembered hardware and packages with no direct device match.
- **Monitoring is optional.** Enable change-driven scans, an issue indicator and notifications in the tray or use manual scans. Right-click the tray icon to see recent connections or check MCP status. Export JSON, CSV or Markdown, compare summaries in a shared folder or enable local read-only MCP. No extra service is installed.
- The updated **4K tour** shows the inspector from 0:18, including USB speed checks, PCIe connections and drive history.

## Earlier improvements

- **More tools → NVIDIA Control Centre** brings game discovery, profile comparison, selective .nip exchange, settings search and 12-edit history together. Save a reference to compare after a driver update.
- **Review before saving.** The old global import has been replaced. General presets and updates preserve NVIDIA driver profiles. Balanced leaves frame caps, sync, DLSS and HDR alone. Linked settings and conflicts appear before saving.
- **Driver controls** cover frame pacing, latency, cache, per-game Resizable BAR, DLSS scaling and generation, RTX HDR, sharpening, filtering and anti-aliasing where supported.
- **Display and Video** add timed display previews, optional one-game Windows HDR switching and separately reviewed RTX Video preferences. Availability varies by display and driver.
- **Benchmark** compares frame times by game using the NVIDIA FrameView SDK or an imported PresentMon CSV. [Read the setup and recovery guide](https://github.com/RaheemC4/tech-tips/blob/main/docs/USER-GUIDE.md#nvidia-control-centre).

- **Undo changes** keeps up to 12 changes per supported switch after a restart. Restore one step for a single switch or review a group. Later changes made elsewhere are protected.
- **PC status → Monitor** highlights conflicts, shows the evidence behind tweaks and offers a competitive stability review. Gaming Task Priority has been retired. Existing backups remain accessible.
- The tray defers scheduled checks during recognised games and runs bundled tool checks less often. Optional background app rules lower priority while your game is in front.

## Previous improvements

- **Choose a Speedtest.net server** from the dashboard or tray. Search nearby servers by provider or town, or enter an ID directly. Your choice is saved across restarts and updates. Select **Auto** to let Ookla pick a server on every test.
- If a chosen server is unavailable, the test stops and you can pick another. In **Auto**, the built-in test can still take over if Speedtest.net can’t connect before the transfer begins.
- **GPU updates** show a desktop banner when the tray starts and a supported NVIDIA GeForce or AMD Radeon RX driver is behind. Dismiss it for the session or review the update. No driver downloads automatically.
- **Delivery Optimization** uses the space Windows actually cached. Partial downloads no longer inflate the estimate, and empty files left while Windows finishes clearing the cache no longer count as skipped downloads.

- **Tweaks** keeps the category buttons on screen. Choose another category while one runs to queue it. Applying or reverting **System** leaves **Pause Windows Updates** alone.
- **Recommended** now includes **Enable Game Mode**. Overview scores the 11 recommended switches and counts optional switches separately. Updating the app alone won’t change Game Mode.
- **Disk cleanup** keeps the result when you change pages. It explains when Windows needs to keep files.
- **More tools** centres the icons on all eight cards. Setup and Uninstall redraw each rounded button against its own background to prevent square corners.

- **Last test** on tray Home remembers your download speed after Windows restarts and app updates. Open **Speed** to see both speeds, latency, grade and when you ran the test. Start a test in the tray or dashboard. Only a complete test replaces your saved result.
- **Restore points** stay on the tray’s Home screen after restarting Windows or updating the app. Open **Restore** for the date and time. A skipped or failed attempt keeps the previous save date.
- **Setup** lets you choose a drive or type an exact installation folder. It shows the installed size and checks free space before copying. Green means ample room, yellow means a close fit and red means more space is needed. Updates follow your chosen location.
- **Uninstall** shows which folder will be removed and which settings you keep.
- **Drivers** recognises matching Realtek versions even when the package writes an extra leading zero. Device, version and signature checks still apply. A package that downloads successfully and then fails verification now shows the download as complete.

- **Overview** shows your pinned tweaks, live CPU, GPU and memory usage, and temperatures where available. **PC status** shows what needs attention now. **Activity** keeps the results of earlier attempts.
- **Undo changes** shows which settings you can restore individually. Use **Undo session** before closing the dashboard to restore supported changes together.
- **Drivers** checks automatically. Select several updates together and follow download and installation progress for each one. The list stays visible during a recheck. Interrupted updates can reuse verified downloads and offer **Resume updates** when the same updates are still available.
- **Disk cleanup** shows the selected size on the button. Rescanning keeps your choices. Advanced caches start unchecked. The desktop shortcut clears eligible temporary files immediately and shows the count.
- **Compression** explains what Windows compresses, estimates the space saved and reuses recent measurements. You can separately check a folder before compressing it.
- **Speed test** shows results as they arrive. **More tools** groups Windows setup and repair actions. Floating tools follow the dashboard between displays.

## Faster everyday controls

The **Apply Recommended** dialog keeps the changes and buttons together on small screens. Longer lists now use page arrows and **Page Up** or **Page Down**. Each page adjusts to the available window size and display scale.

The tray prioritises **Open app** during background scans. The dashboard pauses hidden live readings and reuses date formatting when you filter drivers. Adjacent navigation buttons are easier to click, dialogs stand out more clearly and **Ctrl + K** shows result counts and keyboard controls. Press **Esc** once to close search.

## Before making changes

- Create a restore point and back up personal files. In **Recommended → Review tweaks**, switch off built-in app removal and Start pin clearing to keep them. Deleted files and removed apps cannot be restored through Undo.
- Save work before starting driver updates. Checked, eligible updates start immediately. A display or network connection may briefly drop, and Windows may need a restart.
- Tech Lounge Tweaks is unsigned. The bundled Driver Booster and TreeSize executables have been modified and their publisher signatures are invalid. Their safety and licences have not been verified. [Read the full guide](https://github.com/RaheemC4/tech-tips/blob/main/docs/USER-GUIDE.md) and investigate any security warnings before installing.
