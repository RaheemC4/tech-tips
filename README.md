# Tech Lounge Tweaks

Set up Windows 11, inspect hardware connections, check drivers and free up space from one dashboard. Press **Ctrl + K** to go straight to a setting, or review the **Recommended** preset and leave out the changes you don’t want.

**[Download for Windows 11 x64](https://github.com/RaheemC4/tech-tips/releases/latest/download/TechLoungeTweaks.zip)** · [User guide](https://github.com/RaheemC4/tech-tips/blob/main/docs/USER-GUIDE.md) · [What’s new](https://github.com/RaheemC4/tech-tips/blob/main/RELEASE-NOTES.md) · [4K video](https://github.com/RaheemC4/tech-tips/raw/refs/heads/main/docs/techlounge-feature-tour.mp4)

[![Watch the 48-second Tech Lounge Tweaks tour](docs/techlounge-feature-tour-poster.png)](docs/techlounge-feature-tour.mp4)

*48-second tour with sample data. Search at 0:06, customise a preset at 0:09, follow driver updates at 0:13 and open Hardware inspector at 0:18. See connection history at 0:30 and Undo at 0:42. Progress is condensed.*

> [!CAUTION]
> Tech Lounge Tweaks is unsigned. The bundled Driver Booster and TreeSize executables have been modified and their publisher signatures are invalid. Their safety and licences have not been verified. Read the [bundle notes](https://github.com/RaheemC4/tech-tips/blob/main/docs/USER-GUIDE.md) and investigate any security warnings before installing.

## Set up your PC

1. **Install.** Extract the ZIP and run `TechLoungeTweaks-Setup.exe`. Keep the suggested location, use **Browse** to choose a drive or type the exact folder. Setup checks the space available before you install. Updates use the same location. The dashboard uses Microsoft Edge WebView2 and requests administrator access for system changes.
2. **Save a restore point.** Open **Tech Lounge Tweaks** from Start and choose **System restore**. Check that Windows created the point. Back up personal files separately.
3. **Pick your changes.** Choose **Apply Recommended → Review tweaks**. Expand a group or switch it off, then select **Apply changes**. To start with one setting, open **Tweaks** instead.

> [!IMPORTANT]
> Want to keep your apps and Start layout? Switch off **Remove built-in apps for everyone** and **Clear Start pins for everyone** before applying Recommended. By default it removes up to 11 apps for all users and clears pins once per profile. You’ll need to reinstall apps and repin items manually.

**Recommended** turns on **Game Mode** and checks the **Reduce Memory** shortcut. The Overview score reaches 100 when all 11 recommended switches are on. It counts optional tweaks separately. You can leave any switch off.

**Apply category** stays at the bottom of **Tweaks** when a category spans several pages. You can queue another category and cancel it before it starts. **System** and **Recommended** both leave Windows Update alone. **Apply All** can turn off Defender and pause updates until 2051.

![Overview with quick actions, pinned tweaks and live hardware readings](docs/home.png)

## Find the right tool

The layout adapts to your window. When a list needs more space, use the arrows beside the page number or press **Page Up** and **Page Down**.

| I want to… | Where to go |
| --- | --- |
| Find a switch or an app | Press **Ctrl + K**, type “game mode”, “Steam” or “free up space”, then use the arrow keys and **Enter**. **Esc** closes search. |
| Keep favourite settings close | Under **Tweaks**, pin up to six switches to **Overview**. |
| Find a slow USB drive, display or PCIe link | Open **More tools → Hardware inspector** or press **Ctrl + K** and search for “USB”. |
| Check memory or temperatures | Open **PC status**. Some PCs expose more sensors than others. MSI Afterburner is optional. |
| See why games lag during downloads | Run **Speed test**. Compare your idle delay with the delay during downloads and uploads. |
| Set up a new PC | Browse **Apps** for browsers, runtimes and game clients. Check the app’s installation notes first. |
| Repair Windows or tune graphics | Open **More tools** for Windows repair tools, BIOS information and the NVIDIA Control Centre on supported PCs. |
| Review changes after restarting | Choose **Overview → Undo changes**. Step back through up to 12 changes per supported switch, or review the latest saved changes together. |
| See which tweaks have changed | Open **PC status → Monitor** for conflicts, evidence, competitive stability and game settings. |
| Set a frame cap for one game | Choose **More tools → NVIDIA Control Centre → Driver settings** and browse for its executable. Check the profile name and number of applications before saving. |

## Hardware inspector

An external SSD can be connected and still be running at USB 2 speeds. Open **More tools → Hardware inspector**, choose **Slower links** and select the drive. Compare the current link with the capability Windows reports, then try another port or cable and press **F5**. These are connection rates. They won’t predict how fast a file will copy.

![Hardware inspector comparing current and maximum speeds, with a slower USB drive selected](docs/hardware.png)

- **Devices** compares USB, PCIe, storage, memory, display and network readings. Search for a model or try `bus:usb is:slow`. Select **Free ports & slots** to see unused logical ports and firmware-reported slots. One physical socket can have multiple entries.
- **Tree** and **Board** trace connections. A GPU can reduce its link speed while idle. Scan again under load before changing anything.
- **History** shows observed changes over 30 days, including possible drive dropouts. **Leftovers** lists remembered devices and driver packages for review. The inspector never removes drivers.
- **Settings** (Ctrl + ,) lets you opt into tray monitoring, notifications and read-only MCP access. An amber dot on the tray icon marks issues when monitoring is on. **Fleet** shares counts only when you choose a folder and a PC label. **Export** saves a detailed local report. Review it before sharing.

The scan uses Windows directly. No separate inspector installation is required. Some drivers omit readings. See the [Hardware inspector guide](docs/USER-GUIDE.md#hardware-inspector) for limits, safe eject, exports, command-line use and the optional [agent skill](docs/techlounge-hardware/SKILL.md).

## NVIDIA Control Centre

Open **More tools → NVIDIA Control Centre**. Search the driver library or load an executable, compare profiles and review linked changes before saving. **Balanced** leaves frame caps, G-SYNC, V-Sync, HDR and DLSS alone. Installing an update, Apply All and Windows Defaults leave your NVIDIA driver profiles alone.

- **Frame pacing**, **Performance**, **DLSS & motion**, **HDR & colour** and **Image quality** show supported driver controls. Game and hardware support vary.
- **History** keeps up to 12 edits per target. Save a reference before updating a driver or export compatible overrides as a single-profile .nip.
- **Display** previews one change at a time with a 15-second confirmation window. **Video** separately reviews RTX Video driver preferences.
- **Benchmark** compares per-game frame times from NVIDIA FrameView's PresentMon or an imported PresentMon CSV. Live readings run only on request.

See the [Control Centre guide](docs/USER-GUIDE.md#nvidia-control-centre) for compatibility, recovery and settings that still need NVIDIA app.

## Update drivers together

Open **Drivers** to start a check. Available updates sit above the other installed devices. Use the search field to narrow the list, then untick anything you want to leave alone. **Check again** keeps the current results visible as the new scan runs.

**Save your work first.** Clicking **Update all** or **Update selected** immediately starts the visible, checked updates. Your display or connection can briefly drop. Starting a supported Intel Ethernet or graphics update accepts the licence linked beside the button.

![Drivers with selected updates, installed and available versions, and a separate review suggestion](docs/drivers.png)

- **Download** and **Installation** show progress for each device. Previously downloaded packages are checked before reuse.
- **Review only** means there’s a possible match without a verified automatic install. These entries stay out of the batch.
- **Interrupted?** Reopen Drivers within seven days. If the remaining updates still match, choose **Resume updates**. Follow any restart instructions.
- The arrow next to a driver opens its actions. Use **Ignored** to bring an update back. **Roll back** depends on Windows having a previous driver.

## Free up space

**Disk cleanup** shows how much the scan found. The **Clean up** button shows how much you’ve actually selected. Untick a category and watch the amount change. **Rescan** keeps your choices.

You can change pages during cleanup. Check **Last cleanup** for the amount freed. Delivery Optimization shows the bytes Windows has actually cached, even for partial downloads. Windows decides which files it can release. If it keeps some, you’ll see the result and that category will be unticked.

![Disk cleanup with the full scan estimate, selected size and individual file categories](docs/cleanup.png)

| Option | What happens |
| --- | --- |
| **Standard** | Cleaning begins immediately. If you include the Recycle Bin, you’ll first be asked to confirm emptying it on all drives. Deleted files are permanent. |
| **Advanced** | Optional browser, app and graphics caches start unchecked. Review your selection before clearing them. |
| **Compression** | Check how much space Windows compression is saving, or choose a folder separately. Files stay in place. Allow free space to undo compression. |
| **Clear temporary files** | Setup adds this to the desktop right-click menu. It deletes eligible files from your own Temp folder immediately and shows the count. |
| **Reduce Memory on the desktop menu** | Right-click the desktop and choose **Show more options → Reduce Memory**. Tech Lounge explains why Desktop Window Manager (DWM) needs administrator approval and names the program Windows will ask about. Cancel if the request is unexpected. A blue notice shows the RAM freed after trimming DWM and eligible apps. |

Setup and silent updates add both desktop commands automatically. Under **Disk cleanup → Memory settings and last result**, see physical RAM in use and available before and after the last manual run. Changes are temporary. Apps may pause briefly as they reload pages.

**Recognising the Windows prompt.** During memory setup, expect **Windows PowerShell** from Microsoft. For an installed helper, expect **DwmCheck.exe**. Windows may show **Unknown publisher** because the helper is unsigned. Tech Lounge compares it with the bundled copy before running it. Only continue after an action you started. [Read the memory guide](docs/USER-GUIDE.md#reduce-memory-from-the-desktop).

**Automatic DWM cleanup** defaults to on for eligible Windows 11 installations. A silent one-minute check requires at least 512 MiB in DWM, no more than 15% RAM available and at least 60 seconds idle. It waits 30 minutes between attempts. After a background update, new DWM checks start on the next approved administrator launch or manual Reduce Memory action. Turn them off independently in Memory settings. Neither the desktop command nor the task clears standby memory.

## See what changed

**PC status** shows current issues. **Activity** records what happened on earlier attempts. A failed install can stay in Activity even after a successful retry.

Open **Overview → Undo changes** to see saved settings you can restore individually. **Undo session** restores supported changes together while the dashboard is still open. Check here before closing the app, as some settings only keep their previous value for this session.

<details>
<summary>See the preset review and Undo screens</summary>

| Choose what to apply | Restore a saved setting |
| --- | --- |
| ![Recommended preset with optional groups](docs/review.png) | ![Undo changes with a saved tweak and other recovery options](docs/undo.png) |

</details>

## Tray and updates

**Speed test** uses [Speedtest.net](https://www.speedtest.net/apps/cli) by default. Select **Start test** for automatic selection, or open **Speedtest.net · Auto** on the dashboard or **Servers** in the tray. Search nearby servers by provider or town, or enter a server ID. Both views remember your choice. Select **Auto** to let Ookla choose again. The official client downloads on first use for personal, non-commercial testing.

**GPU reminders** appear on the desktop at each normal tray startup if a supported GeForce or Radeon RX card has a verified update. Review it when you’re ready. Dismissing the banner keeps the update on Home.

**Last test** shows your last completed download speed on the tray’s Home screen. Open **Speed** for the date, time, upload speed, latency and grade. Tests from the dashboard and tray both count. Restarting Windows or updating Tech Lounge keeps the result.

The tray remembers the last restore point Tech Lounge created, even after an update or restart. Open **Restore** to see the full date and time.

Minimise the dashboard for the quickest return through **Open app**. **X** closes it fully and leaves the tray companion running. Right-click the tray icon and choose **Exit companion** to quit.

The companion starts at sign-in and normally checks for app updates every 15 minutes. Use **… → Updates → Check now** in the tray for a manual check. Updates take effect on the next launch or through **Restart & apply** in the dashboard. Older portable installs need the latest setup once.

<details>
<summary>Installation details, troubleshooting and source</summary>

- Installing stable Discord through **Apps** also installs OpenAsar nightly and a shortcut repair launcher. HatchZip deletes the original archive during extraction. Keep a separate copy if you need it.
- To uninstall, use **Windows Settings → Apps → Installed apps**. Check the folder shown before selecting **Uninstall**. Your Windows changes, saved preferences and undo history stay on the PC.
- For help, include the step that failed and the message you saw. The log is at `%LOCALAPPDATA%\TechLoungeTweaks\Logs\TL-api.log`. Remove personal details before sharing any excerpts.
- Explore the [source](https://github.com/RaheemC4/tech-tips/tree/main/TechLoungeTweaks/src), [tests](https://github.com/RaheemC4/tech-tips/tree/main/TechLoungeTweaks/tests) and [full guide with credits](https://github.com/RaheemC4/tech-tips/blob/main/docs/USER-GUIDE.md). [Manrope](https://github.com/RaheemC4/tech-tips/blob/main/TechLoungeTweaks/src/web/manrope-OFL.txt) and [Inter](https://github.com/RaheemC4/tech-tips/blob/main/TechLoungeTweaks/src/web/Inter-LICENSE.txt) are included.

</details>
