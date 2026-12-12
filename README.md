https://github.com/user-attachments/assets/8d8ecb2f-5e60-4093-8ae9-647d72ed4dc1

# Tech Lounge Tweaks

Choose what changes on your Windows PC. Review a preset, apply individual tweaks or open quick tools from the system tray.

**[Download the latest ZIP](https://github.com/RaheemC4/tech-tips/releases/latest/download/TechLoungeTweaks.zip)** | [Full guide](https://github.com/RaheemC4/tech-tips/blob/main/docs/USER-GUIDE.md) | [Release notes](https://github.com/RaheemC4/tech-tips/blob/main/RELEASE-NOTES.md) | [Watch the 4K tour](https://github.com/RaheemC4/tech-tips/raw/refs/heads/main/docs/techlounge-feature-tour.mp4)

## Get started

1. Download and extract the ZIP.
2. Run **TechLoungeTweaks-Setup.exe** and follow setup.
3. Create a restore point, then choose the changes you want.

Designed for Windows 11 x64. NVIDIA hardware is only needed for NVIDIA-specific features.

![Overview with the moonlit tweak score and quick actions](docs/home.png)

## Find your way around

Open **Tweaks** and pick a category, or press **Ctrl + K** to search for a setting or tool. Select a category to browse inside search. Use the back arrow to return to your previous results. Use the pin beside any switch to keep it on **Overview**. You can pin up to six. **More tools** holds the specialist utilities.

![Tweak categories, descriptions and pin controls](docs/tweaks.png)

**Disk cleanup** on Overview shows how much space the preselected files could free. Open it to check each category, change the selection or rescan. Scanning leaves your files alone. Choose **Clean Up** to remove the selected files.

### Faster results

Overview reads hardware details without waiting for the full list of drives and volumes. If you switch **System info** tabs while a check is running, the results stay with the tab you picked. Use **Re-read hardware** to refresh them.

The tray reads power plans directly from Windows. Disk cleanup uses a bundled Rust scanner to count files and bytes, with the existing Python scanner available as a fallback. The scanner only reads folders. You still choose what to delete, and you don’t need to install Rust.

## Choose what to change

**Apply Recommended** opens a short checklist. Click outside it or press **Esc** to cancel. Choose **Review tweaks** to switch off a whole group or expand it and skip individual changes. Switching something off here leaves it alone. **Apply changes** runs your selection once. The standard preset includes removing 11 built-in apps for all users and clearing existing Start pins once per profile. You can skip either action.

**Recommended leaves Windows Update alone.** If updates are already paused, resume them in Windows Settings or switch off **Tweaks → System → Pause Windows Updates**. The separate **Apply All** preset still includes a pause and other high-impact changes. Read its confirmation carefully.

![Review the recommended changes in Presets](docs/review.png)

**Recommended already applied** means all ten recommended switches are on. Extra tweaks are fine. If just one is missing, the checklist names it. You can review one-time actions like removing apps and clearing Start pins separately.

The score includes optional tweaks. As it changes, the moon moves over the mountains. You can stop at any score.

## Quick actions

Pick a power plan, check drivers, run a speed test, scan for files to clean up or create a restore point from the tray. **Open app** takes you to the full toolkit. The header shows the last count verified by the desktop app. Use the back arrow to switch tools while a scan, speed test or driver download continues.

![Quick actions in the system tray](docs/companion.png)

**Speed test** shows live download, upload and latency readings. The grade is an estimate until the test finishes.

In **Drivers**, **Download & open installer** saves the file to the Downloads folder you set in File Explorer. For NVIDIA drivers, the app checks the publisher, unpacks the files automatically and opens the verified NVIDIA installer. You choose the components and whether to continue.

Right-click the tray icon and choose **Exit companion** to close the desktop app, its floating tools and the tray together. Save any work when prompted.

### NVIDIA driver alerts

On supported desktop GeForce cards, the tray checks NVIDIA when it starts and about once a minute while online. It checks the installed version and confirms that NVIDIA’s download link is live. The check uses a small compressed response. It never downloads a driver in the background on its own.

Each newer Game Ready release gets one quiet Windows notification. It follows your Windows notification and Do Not Disturb settings. You can return to it in Notification Centre with **Win + N**. Choose **Download now** to download, verify and unpack the driver, then choose your installation options in NVIDIA setup. Selecting the notification body opens **GPU drivers** for review.

The tray removes the alert when Windows reports the same or a newer driver, even if you updated it elsewhere. Other graphics cards still have manual checks and vendor links in **Drivers**.

## Automatic updates

Setup registers the tray companion to start quietly about 30 seconds after sign-in. It checks for releases after another 30 seconds and normally every 15 minutes after that. An existing opt-out is preserved during a background upgrade.

The desktop app also wakes the tray when it verifies a new release. The standard-user tray checks the GitHub release digest and downloaded ZIP independently before installing alongside the running version. Open desktop windows keep working and the next launch uses the new files. A failed check retries after one minute, with longer waits up to 15 minutes if the problem persists.

To switch immediately when an update is ready, open the bell and select **Restart & apply**. The app closes and reopens with the new version. Windows may ask for administrator approval.

**Older installations and portable copies** still on the legacy feed need the latest GitHub setup once to move to automatic updates.

DLSS Swapper, Bulk Crap Uninstaller and NVIDIA Profile Inspector update from their supported official stable release feeds. Open the bell in the top right and choose **Update all** to run available app and tool updates together. You can cancel downloads. A tool that is running is deferred. Driver Booster, TreeSize and the reviewed Windows integrations are refreshed with complete app releases rather than downloading unreviewed replacements separately.

Downloads retain the existing official-source and checksum checks, and tool updates keep previous files for rollback. These updates manage the app’s own toolbox, not every program installed on Windows.

The packaged connection worker is checked with real HTTPS data and normal certificate verification during release preparation. Incomplete download or upload tests remain clearly labelled rather than receiving a misleading grade.

## Before applying changes

Read each setting. Disabling Memory Integrity can prevent some anti-cheat games from launching; disabling CPU mitigations reduces security. App removal and cleared Start pins need manual restoration.

Toggle a tweak off or use **Revert category** to undo a category. **Restore Session Changes** restores supported values saved during the current session; it does not undo every tool or app removal. Use a restore point for wider recovery.

During a batch, cards show queued, applying and verified results as each setting finishes. Category actions recheck that category rather than every unrelated tweak. The dashboard score includes optional tweaks too; applying Recommended does not mean every tweak should be enabled.

## Help

Resize the main window from any edge or corner. The tray follows Windows display scaling and keeps the footer anchored as you move between pages. Choose one of six accent colours or enable **Reduce motion** in **Settings**. The app also respects the Windows motion preference.

To uninstall, open **Settings → Apps → Installed apps → Tech Lounge Tweaks → Uninstall**. Removing the app and tray keeps your Windows changes and saved preferences.

The custom window controls preserve Windows animations and restore the original window size and position, including after rapidly minimising and maximising.

Connection tests switch download servers after timeouts, empty responses or other server failures. A speed stays **Testing** until data arrives. Failed directions remain **Unavailable**; an incomplete test does not receive a bufferbloat grade. Retry to measure both directions.

Valid bytes from shortened responses are counted, and the next request stays on the working server rather than incorrectly treating that response as empty.

Speed measurement excludes connection setup and warms up from the first received bytes. All eight download streams and six upload streams start immediately in their respective phases, without speed thresholds or a bandwidth cap. Readings use actual transferred bytes, with the same average for the live and final result. Different test servers and traffic conditions can still produce different results.

### HatchZip

**Apps → File tools** installs the latest stable HatchZip Windows desktop release, resolved from GitHub each time. The installer size and SHA-256 must match release metadata before it runs. If metadata is unavailable or invalid, installation stops. Its local monochrome icon follows the selected theme. HatchZip extraction consumes the source archive as files are extracted.

### Discord and OpenAsar

Installing stable Discord from **Apps** also installs the latest verified OpenAsar nightly and an on-demand repair launcher. Existing Discord Desktop, Start menu and taskbar shortcuts use that launcher. It checks the newest complete Discord version, restores missing OpenAsar from a verified local copy, then starts Discord and exits. It adds no Windows startup entry, scheduled task, service or background watcher. Discord's own startup preference is unchanged.

After an update, fully quit Discord from its system tray icon and reopen it through its shortcut or taskbar pin. Discord's internal update restart and its own Windows auto-start can bypass the launcher. If Windows retains an older taskbar launch target, unpin Discord and pin the **Discord** Start menu entry again. Reinstalling Discord through TechLoungeTweaks reconnects the launcher; installing it elsewhere may replace the shortcuts.

The launcher and versioned original-file backups live in `%LOCALAPPDATA%\TechLoungeTweaks\Discord`. It preserves existing OpenAsar builds and recognised renamed archives used by other client mods. If repair is blocked, it records the reason in `launcher.log` and opens Discord normally. A future incompatible Discord/OpenAsar release may still need an updated integration. To remove it, reinstall official Discord to restore its files and shortcuts, replace any remaining repair shortcut with the official Discord shortcut, then remove the helper folder.

Logs: `%LOCALAPPDATA%\TechLoungeTweaks\Logs\TL-api.log`.

See the [full guide and credits](https://github.com/RaheemC4/tech-tips/blob/main/docs/USER-GUIDE.md) for detailed features, troubleshooting, bundled software and licences. The video uses representative demonstration data.
