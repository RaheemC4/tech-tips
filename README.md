# Tech Lounge Tweaks

Tune Windows 11 one setting at a time or customise a preset. Check your PC’s drivers in one place, then review each update before installing it. The system tray keeps your cleanup estimate, last speed test, restore point and GPU driver status within reach.

**[Download for Windows 11 x64](https://github.com/RaheemC4/tech-tips/releases/latest/download/TechLoungeTweaks.zip)** · [Full guide](https://github.com/RaheemC4/tech-tips/blob/main/docs/USER-GUIDE.md) · [Release notes](https://github.com/RaheemC4/tech-tips/blob/main/RELEASE-NOTES.md) · [Download the 4K tour](https://github.com/RaheemC4/tech-tips/raw/refs/heads/main/docs/techlounge-feature-tour.mp4)

https://github.com/user-attachments/assets/72d28281-7e4b-4e01-a2de-4cbe19304bdb

**0:00** Tray and GPU checks · **0:17** Overview · **0:28** Recommended · **0:45** Drivers · **0:57** Extra tools · **1:05** Updates

*The 70-second tour and screenshots use sample readings. The OpenMouse scene uses the [publisher’s preview](https://github.com/OpenMouse-Project/Desktop/blob/v1.8.0/docs/screenshots/overview.jpg).*

> [!CAUTION]
> Tech Lounge is unsigned. The bundled Driver Booster and TreeSize executables have been modified and their publisher signatures are invalid. Their safety and licences have not been verified. [Review the bundle notes](https://github.com/RaheemC4/tech-tips/blob/main/docs/USER-GUIDE.md) before installing.

## First run

1. Extract the ZIP and run **TechLoungeTweaks-Setup.exe**. Setup installs for your Windows account.
2. Open **Tech Lounge Tweaks** from Start. Choose **Restore point** on Overview before changing system settings.
3. Select **Apply Recommended** to see the checklist. Choose **Review tweaks** to skip a group or individual changes, then **Apply changes**. Press **Esc** or click outside the checklist to cancel.

> [!IMPORTANT]
> Recommended leaves Windows Update alone. By default, it removes up to 11 built-in apps for all users and clears Start pins once per profile. Skip either step during review to keep those apps or pins. Restoring session changes won’t bring them back.

![Overview with the tweak score, quick actions, pinned settings and PC details](docs/home.png)

The moon rises as your score improves. Your score counts optional tweaks, so there’s no need to aim for 100. **Recommended already applied** means all ten recommended switches are on, even if you’ve enabled extras.

Press **Ctrl + K** to search or browse a category. Pin up to six switches to Overview. In **Settings**, choose one of six accent colours or turn on **Reduce motion**.

## Orbit Alpine in the system tray

Click the tray icon to see **Home**. Change your power plan at the top and use the bottom tabs for details. Scans, speed tests and downloads continue when you switch tabs or dismiss the panel. The four indicators pause when you leave Home and resume where you left off. Tapping Home again keeps the animation running.

| Home | Cleanup | Drivers |
| :---: | :---: | :---: |
| ![Home showing the power plan, space to free, download speed, last restore point and GPU update](docs/companion.png) | ![Cleanup with selected files and the space they occupy](docs/tray-cleanup.png) | ![Drivers comparing installed and available versions](docs/tray-drivers-update.png) |

- **Home** shows the full cleanup estimate. **Cleanup** shows how much you’ve selected. **Clean up** shows your selection for review. Only **Delete** removes files.
- **Speed** shows live download and upload speeds, plus how long your connection takes to respond under load.
- **Restore** creates a restore point on demand.
- **Drivers** checks supported desktop GeForce cards automatically from sign-in. Home shows **Checking…**, then **Up to date** or **Update ready** after a successful check. Windows alerts you once per new Game Ready release. Click the alert to review it or choose **Download now** to save the driver to your Downloads folder, verify it and open NVIDIA setup. You choose whether to install.

## Check drivers for all devices

1. Open **Drivers** in the desktop app. Filter by category or search by device, provider or version, even offline. Select a row to see the driver file.
2. Select **Check for updates** to ask Windows Update for drivers. This scan runs only when requested. You can cancel it or browse the app while it runs.
3. Choose **Review** to compare versions. **Download and install** checks that the update still matches your device before installing that one driver. You choose when to restart.

![Drivers page showing an example audio update and a searchable device list](docs/drivers.png)

The graphics section checks directly with the manufacturer. For drivers that need attention in Windows, open **Driver tools** to reach Windows Update, Device Manager or update history. IObit Driver Booster remains available as a backup. The built-in scan works independently.

## Keep your tools together

Open **More tools → Extra tools → OpenMouse Desktop** to configure a supported mouse or keyboard inside Tech Lounge. No separate setup is needed. If you already run a standalone copy, quit it from its tray icon first.

![Extra tools including OpenMouse Desktop, NVIDIA Profile Inspector and Bulk Crap Uninstaller](docs/tools.png)

Drag a floating tool by its top bar to move its dialogs with it. Click the dimmed background to hide the session, then **Open** to pick up where you left off. Finish any prompts before closing the tool with **×**. Windows permission prompts and independent apps keep their own windows.

## Updates and recovery

Choose **… → Updates** in the tray to see the installed version, view the last check or select **Check now**. The companion starts at sign-in and normally checks every 15 minutes. App updates install quietly and take effect on the next launch. To switch sooner, open the dashboard bell and choose **Restart & apply**. Older portable and legacy versions need the latest setup once.

[OpenMouse Desktop](https://github.com/OpenMouse-Project/Desktop/releases), DLSS Swapper, Bulk Crap Uninstaller and NVIDIA Profile Inspector update quietly from official stable releases. Updates wait for open tools to close. Tech Lounge keeps the current copy if verification fails. Driver Booster and TreeSize update with Tech Lounge.

> [!WARNING]
> **Apply All** can pause Windows updates until 2051 and turn off Defender. Disabling Memory Integrity can stop some anti-cheat games from launching. Read the confirmation before continuing.

- **Undo changes** with an individual switch, **Revert category** or **Presets → Restore Session Changes** for supported values saved during this session. Reinstall removed apps and repin Start items manually.
- **Quit everything** by right-clicking the tray icon and choosing **Exit companion**. Save any work when prompted.
- **Uninstall** from **Windows Settings → Apps → Installed apps**. Windows changes and saved preferences remain.

<details>
<summary>Installation notes and troubleshooting</summary>

Tech Lounge requires WebView2 and requests administrator approval for system-wide changes. Investigate any security warnings before proceeding.

Installing stable Discord through **Apps** also installs the third-party OpenAsar nightly and a repair launcher for Discord shortcuts. HatchZip deletes the original archive as it extracts files. Keep a separate copy if you need the original.

The tray includes [Inter](https://github.com/RaheemC4/tech-tips/blob/main/TechLoungeTweaks/src/web/Inter-LICENSE.txt). You don’t need to install a font.

For troubleshooting, check `%LOCALAPPDATA%\TechLoungeTweaks\Logs\TL-api.log`. See the [full guide and credits](https://github.com/RaheemC4/tech-tips/blob/main/docs/USER-GUIDE.md) for bundled software, licences and recovery steps.

</details>
