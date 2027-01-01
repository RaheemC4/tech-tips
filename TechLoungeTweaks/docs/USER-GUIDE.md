# Tech Lounge Tweaks user guide

Press **Ctrl + K** to find a Windows 11 setting, an app or a tool. If you’re starting with a new PC, open **System restore** first, then review the **Recommended** preset. To see which drivers need attention, open **Drivers**.

## Find a setting

Resize the window to suit your screen. Long lists split into pages so you can read each row in full. Use the arrows beside the page number or press **Page Up** and **Page Down**. The number of rows on each page adjusts as you resize.

- **Overview** shows how many recommended switches are on, quick actions, pinned switches and a hardware summary.
- **PC status** checks disk space and devices when you open it. A restart reminder names the drivers or settings that requested it when those names were recorded. Save your work and restart Windows when it suits you. Reopen Tech Lounge to see if any tweaks changed. Unreadable settings appear separately.
- Under **Your PC**, percentages show how much of the processor (CPU), graphics (GPU) and memory (RAM) is in use. GPU usage shows the busiest graphics task across your cards. The temperature in degrees Celsius appears when available. If there are several graphics temperatures, open **PC status** to see them separately.
- Tech Lounge checks [graphics sensors in Windows](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/d3dkmthk/ns-d3dkmthk-_d3dkmt_adapter_perfdata), supported NVIDIA cards and [processor sensors identified by your PC](https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/ioctl-thermal-read-temperature). It can also read Libre Hardware Monitor, Open Hardware Monitor or MSI Afterburner if already running. An unavailable reading means the app couldn’t get a reliable number.
- **Undo changes** lists tweaks with a previous setting available. Choose **Undo** beside one to review and confirm. The app checks the setting again before it changes anything. **Undo session** restores supported tweaks together and expires when you close the dashboard. The same page links to compression and ignored drivers. Files removed by disk cleanup cannot be restored here.
- **Activity** keeps the last 60 dashboard actions on this PC. The time and result describe that attempt. Open **PC status** for current issues or **Drivers** for current versions.
- **Tweaks** shows every switch. Choose a category to narrow the list or use the pin beside a switch to put it on Overview. You can pin up to six.
- **Presets** lets you review changes before applying them. **More tools** contains specialist features including BIOS Info and NVIDIA Control Centre.
- **Ctrl + K** finds apps, tweaks and tools. Try “free up space”, “OpenMouse”, “RAM” or “restore point”. Choose a result to open the relevant page. App and repair results highlight the card so you can review it first.
- Pick a category to narrow the results. The back arrow or **Backspace** in an empty search field goes up one level. **Search everywhere** keeps your text when a section has no matches.
- The bell and **Settings → View updates** open the same panel for app and tool updates. Use **Drivers** to check devices. **Settings** also contains the accent colours and **Reduce motion**.
- The selected tab moves with you when you change categories. You can switch again immediately. Windows reduced motion also stops the transitions.

![Browse tweak categories in Search](search.png)

![Tweak categories and switches](tweaks.png)

The dashboard screenshots and video use sample data. Some tray and installer screenshots show an earlier build, so their layout may differ.

Overview appears once it has been painted. The moon rises as your score increases.
A recent hardware summary is retained locally for up to 24 hours, scoped to this
Windows installation, and replaced by a live read on each launch. Hardware reads
run alongside tweak detection rather than waiting behind it. The last completed tweak results are also retained, so reopening preserves the
score and category counts while a fresh live scan runs. Closing after changes saves the
updated result snapshot.

**Speed test** shows the current stage, transfer speeds and response times as they arrive. The live grade is an estimate until testing finishes. You can leave the tray test and return to it from Quick actions. **Reduce motion** keeps the readings live and skips the transitions.

![Live speed test with demonstration readings](network-live.png)

**Disk cleanup** on Overview estimates the total space across standard categories, including unchecked items. It shares the scan with the cleanup page for up to a minute. Scanning does not remove anything. Open the page to check the sizes, select categories or choose **Rescan**.

In the full app, **Disk cleanup → Standard** shows the total size found and the space left on
the Windows drive. Click a category or press **Space** on its checkbox. The
**Clean up** button shows the selected size. **Rescan** and switching pages
keep your choices. The Recycle Bin and Prefetch start unchecked and reset
after each cleanup.

In Standard, **Clean up** starts immediately unless you include the Recycle Bin. If you do,
choose **Delete permanently** to empty your bin on all drives and remove the
other selected files. **Cancel** or **Esc** leaves everything in place.

You can leave the page while cleanup runs. The sidebar shows **Cleaning…** until it finishes.
**Last cleanup** shows the space actually freed. Expand **Cleanup details** for the results by category.
**Delivery Optimization** measures the bytes Windows has cached so far, even when an update is only partly downloaded.
It asks Windows to clear eligible downloads and checks the cache again. Empty files and bookkeeping data can remain after the download data is gone.
Windows may keep files it needs. If a category still has skipped files, it starts unticked on your
next attempt in this session. You can select it again when the files are available.

Empty categories are grouped below the list. NVIDIA settings use compact comparison rows,
and Speed test arranges activity results across columns to reduce scrolling.
Its bufferbloat legend shows the added-latency thresholds used by the test. The
grade meter fills by grade, with A+ full; it is a qualitative scale, not a percentage.
The bell opens **Updates**. You can check the app and bundled tools separately and scroll the list on smaller screens.

In the tray, **Cleanup** shows how many bytes you have selected and how much space the scan found. Empty categories start folded. Choose **Clean up** to review the categories, then **Delete** to confirm or **Cancel** to return with your selection intact. Selecting the Recycle Bin empties it permanently when you confirm.

![Desktop Disk cleanup with demonstration data](cleanup.png)

### Optional caches

Open **Disk cleanup → Advanced** to check browser, app, graphics and developer caches. These sizes stay separate from Standard and the tray. Every advanced scan starts with nothing selected. If an app is running, close it and choose **Rescan** to check again.

Select the caches you want to clear. Review the names and sizes, then confirm with **Clear caches** or choose **Cancel**. Browser cleanup targets cached files and leaves passwords, cookies and browsing history alone. Games may stutter while they rebuild shader caches. Developer tools may need to download packages again.

![Advanced cleanup with demonstration data](cleanup-advanced.png)

### Reduce Memory from the desktop

Setup adds both commands to the desktop menu. Right-click an empty part of the desktop and choose **Show more options → Reduce Memory**. It sits directly below **Clear temporary files**. Installing the commands or applying Recommended runs neither action.

Before requesting administrator permission, Tech Lounge shows the program to expect. Desktop Window Manager (DWM) runs under a separate Windows account, so trimming its memory requires permission. Select **Continue** to see the Windows prompt or **Cancel** to stop before any cleanup.

- **Windows PowerShell** from **Microsoft** installs or updates the protected helper and sets up any enabled automatic checks. This can happen during installation or the first manual cleanup after a silent update. The Microsoft signature covers PowerShell itself.
- **DwmCheck.exe** is the Tech Lounge Tweaks memory helper. Windows may show **Unknown publisher** because it is unsigned. Before manual cleanup, Tech Lounge checks its protected location and compares its SHA-256 digest with the bundled copy. A mismatch stops cleanup. Reopen Tech Lounge to restore the bundled version.
- If you didn’t start the action, the program differs from the explanation or you are unsure, choose **No**. Background updates and scheduled memory checks never ask for approval. During uninstall, Windows may ask to run **DwmCheck.exe** to remove the helper and its task.

Eligible apps have a visible or minimised window and belong to your account and session. The shell, Windows components, other users and inaccessible processes are skipped. The blue notice shows just the RAM freed. It shows **0 MB RAM freed** if available memory falls or increases by less than 1 MB. At 1,000 MB it switches to GB. Other activity can affect the measurement. For troubleshooting, the **LastMemoryResult** value under HKCU\Software\TechLoungeTweaks records both readings, the signed change in bytes, the DWM exit code and app counts.

Open **Disk cleanup → Memory settings and last result** for the last manual before-and-after measurements of RAM in use and available, including any decrease in available RAM and skipped processes. Windows can bring pages back immediately, which may cause a short pause. Trimming does not restart DWM, repair a leak or guarantee better performance.

**Automatic DWM cleanup** defaults to on. During setup, review the Windows PowerShell prompt described above. A silent per-user task checks every minute while signed in. The check exits unless physical RAM available is at most 15%, Desktop Window Manager uses at least 512 MiB, you have been idle for at least 60 seconds and Windows accepts notifications normally. A 30-minute cooldown starts before each trim attempt, even if the trim fails. It never trims other apps or clears the standby list. No new background service runs.

Checks wait for Explorer or the desktop to be in front. Fullscreen windows on any monitor, presentations, recognised games and uncertain process identity block a trim. Windowed game detection also uses the game filenames saved in PC status. If a separate DWM guard is already active, Tech Lounge leaves that task in control. Standard accounts can approve a manual action with administrator credentials. Automatic checks need an administrator signed in to the desktop.

Turn **Automatic DWM cleanup** off in Memory settings to remove the app’s task. Updates respect your choice and tasks disabled in Task Scheduler. Background updates add both desktop commands immediately without asking for permission. An existing DWM task keeps running. When Windows requires administrator approval for a new or updated helper, setup finishes automatically the next time you approve opening the dashboard, Reduce Memory, or a tray action such as creating a restore point. Windows cannot grant these permissions during a standard-user background update. Uninstall removes both desktop commands and the app's task and retires the protected helper at restart.

**Advanced · Standby memory** is separate. Windows already counts standby pages as available. Discarding this cache can increase disk reads, slow loading and cause stutter. For an intentional one-time purge only, install a Microsoft-signed [RAMMap](https://learn.microsoft.com/sysinternals/downloads/rammap) separately under **Program Files\Sysinternals** as **RAMMap64.exe** or **RAMMap64a.exe** on ARM64. Review its licence before use. Choose **Clear standby list** and confirm. Tech Lounge verifies the protected location and publisher before requesting the operation. Normal cleanup needs no extra download.

### Clear temporary files from the desktop

Right-click an empty part of the desktop, choose **Show more options** if needed, then **Clear temporary files**. This permanently deletes eligible files in your own Temp folder immediately, without asking for confirmation. A small blue notice in the lower right shows how many files were removed and closes on its own.

Files in use, protected files, Windows temp files and the Recycle Bin stay untouched. The shortcut needs a dedicated Temp or Tmp folder. To review files first or remove the shortcut, go to **Disk cleanup**.

### Save space on your Windows drive

Open **Disk cleanup → Compression**. The app checks whether Windows is already compressed. Opening the page leaves your settings alone.

- If **Windows compression is on**, you can leave it on. The app measures the space saved in the background. A dated result can be reused for up to one day or until restart. **Check again** requests a fresh measurement.
- **Compress Windows** starts immediately. Windows chooses its own system files. You don’t need to choose a folder or a method. Your games, apps and personal documents stay as they are.
- **Turn off compression** asks you to confirm. Allow several gigabytes of free space for Windows to use again.
- **Check again** reads the setting and updates the estimate if compression is on. If the app can’t tell whether compression is on, it won’t offer to change it.

**How much space am I saving?** Compare **Now** with **Without compression**. For example, if the files use 10.5 GB and would normally take up 18 GB, you’re saving about 7.5 GB. The estimate covers compressed files the app could check in your Windows folder. It counts each file once. Protected files and Windows updates can affect the total.

Keep your PC on while Windows works. You can minimise the app. If you have plenty of space, leave the setting alone. Some things may take longer to open.

![Space used with and without Windows compression, using example figures](windows-compression.png)

### Compress a folder

1. Close any apps using the folder. Go to **Disk cleanup → Compression → Choose folder**. Pick a folder saved on this PC. This step only scans the folder and its subfolders.
2. Review the largest files, then open the file list to search by file or subfolder name. A game folder can include local saves and settings. Check that you want to include them. The size shown is the amount to process. Actual savings vary. **Skip photos, videos and archives** is on by default. Changing this option checks the folder again.
3. Choose a method below, select **Compress folder** and confirm. Use **Rescan** if the review is over 15 minutes old.

   | Method | When to choose it |
   | --- | --- |
   | **Balanced** (XPRESS8K) | Start here for a mix of everyday files. |
   | **Fastest** (XPRESS4K) | Use it for frequently opened games or apps when speed matters more than space. |
   | **Extra savings** (XPRESS16K) | Pick it for a larger folder you open occasionally when you can wait a little longer. |
   | **Maximum savings** (LZX) | Pick it for older projects you rarely change. It usually takes longest and saves the most space. |

4. You can visit other pages. **Stop after this file** finishes the current file and keeps completed changes. Check the result for skipped files and space saved.

Your files stay in place and keep their quality. They may take longer to open. Editing a file may undo its compression. Files added later stay as they are.

- On a **fast drive (SSD)**, try **Fastest** on one game and check how quickly it loads.
- On a **hard drive (HDD)**, try **Balanced** on older files while you’re away from the PC.
- On **either drive**, skip files you change every day. Keep space free for updates and undo.

**Compressed folders** shows the last recorded savings. **Review** checks the files again, including after a restart. Choose **View files** to see the list, then **Undo compression** to restore the files compressed by Tech Lounge. Check the free space needed before confirming. If a folder also contains files compressed elsewhere, review it again after undoing Tech Lounge’s changes to see the separate **Uncompress folder** option.

The app skips files in use, protected or very small files, links and files stored only online. Folder compression leaves the Windows setting alone. Select **Windows drive** to return to it.

![Compression methods, filter and previously compressed folders with sample data](compression.png)

### Files in use

Disk cleanup retries ordinary read-only files and continues past locked or
protected files. It retains the existing app-folder and junction exclusions,
never overrides permissions or file locks, and deletes read-only files through
an exclusive Windows file handle without changing their attributes. Both the tray and full app use this shared cleanup engine.

Selecting a power plan keeps the tray on Quick actions. Its dropdown shows the
verified active plan and marks that option with a check, without a separate
success screen. The selector is disabled while switching; a failed switch is
reported inline so it does not silently appear successful.

On **Home**, choose a power plan at the top. The row below it shows CPU and GPU temperatures and how much memory is in use. **N/A** means a reading is unavailable. The readings and animations pause when you switch tabs or close the tray.

**Space to free** uses the latest standard scan from Overview or the tray for up to five minutes. It includes unchecked categories. Open **Cleanup** to review the files and see how much you’ve selected.

**Last test** shows the download speed from your most recent complete test in the tray or dashboard. Select **Speed** to see both speeds, latency, grade and the local date and time. Tech Lounge keeps one result in your Windows profile across restarts and app updates. An interrupted or incomplete test leaves the previous result in place. **No result yet** means you haven’t completed a test since installing this feature.

**Restore point** shows the last time Tech Lounge created a point on this PC. Open **Restore** for the full date and time. The tray remembers it across restarts and app updates and can recover older saves from Windows history. If Windows skips a save or it fails, the date stays the same. **No record** means the tray found no Tech Lounge save. Windows may have other points or may have removed older ones. Check System Restore in Windows to see which points you can still use.

Use the bottom tabs to move between **Home**, **Cleanup**, **Speed**, **Restore** and **Drivers**. Press **Esc** to return home. **Start test** begins the connection test and **Create point** asks Windows to save a restore point. Opening either tab lets you review it first.

The tray checks for GPU updates when it starts and periodically while it runs. It compares supported desktop GeForce cards with NVIDIA’s Game Ready releases. On supported desktop Radeon RX 5000, 6000, 7000 and 9000 cards, it checks the installed Adrenalin version against the recommended Windows 11 release on AMD’s matching product page.

With notifications enabled, a verified update appears as a desktop banner and in Windows notification history. The banner waits while Windows reports the desktop is busy, for example during a full-screen game. **Review update** opens the NVIDIA check. **View AMD driver** opens the card’s page on AMD’s website. Dismiss the banner to silence that version until the next normal tray start. A silent app update continues the current session.

**Home** shows **Checking…**, **Up to date** or **Update ready**. Dismissing a banner leaves the update visible on Home. **Unavailable** means the release or installed version could not be verified. **Manual check** means the automatic check does not cover your card. Opening Home starts no driver downloads or all-device scans.

In **Drivers**, select the circular arrows to check again. The previous readings stay visible. **Couldn’t verify** means the tray could not confirm the latest release. If a check fails, **Last result** identifies older readings. Downloads stay disabled until the tray can verify the update.

The tray uses a private copy of Inter, the same typeface as the desktop app. The main action uses a saturated version of your chosen accent colour. The tab bar stays in place when the window expands.

![Tray GPU drivers with preview data](tray-drivers.png)
![Checking for a driver update with preview data](tray-drivers-refresh.png)
![Tray menu with Hardware inspector, recent connections and MCP status](tray-menu.png)
![Tray cleanup layout with preview data](tray-cleanup.png)
![Tray cleanup result with preview data](tray-result.png)

Right-click the tray icon to scan with **Hardware inspector**, review **Recent connections** or open **Inspector settings**. Monitoring and agent access are optional.

The tray opens at the Windows display scale. The tabs slide between tools and the window grows upwards to make room for longer lists. **Reduce motion** turns off the transitions. Choose **… → Updates** to check the installed app version, view the latest result or choose **Check now** without opening the dashboard. An active task can queue the check. The dashboard bell also shows bundled tools. The menu hides **Open app** whenever the same button is already visible below.

Each release serves its interface from a content-versioned local address, so
WebView cannot show a previous release's cached design after an update. Saved
themes are retained. Installed releases update quietly through the tray companion while the desktop app stays open. Active tray actions defer the check.
Overview keeps one restore-point shortcut above the tweak controls.
The Overview shortcut opens **Speed test** for your first run. Once you’ve chosen
a network, the shortcut starts a new test or opens the current test or result.
Tests continue when you visit another tab. Returning restores progress and results for
the current app session. The run button is hidden while a test is active.
Window minimise, maximise and restore dispatch immediately through Windows'
native compositor while retaining the custom title bar. Accepted close requests
fade and lower the complete window over 160 ms after tool/save checks finish.
Reduced motion skips the close fade. Screenshots show transparency
enabled; actual appearance follows Windows accessibility preferences. The frost
uses the app's theme backdrop, not a live blur of the desktop behind the window.

### Monitor and saved changes

Choose **Overview → PC status → Monitor**. Expand a conflict to compare the current and saved values. **Audit tweaks** shows each setting’s coverage, saved changes and evidence. A matching registry value cannot establish an FPS gain. The retired Gaming Task Priority switch remains available for recovery because [Microsoft documents](https://learn.microsoft.com/en-us/windows/win32/procthread/multimedia-class-scheduler-service) that the two priority fields are unused and the High category treats the task priority as 2.

**Undo changes** keeps up to 12 steps per supported registry switch across app and Windows restarts. Undo the latest matching change to reveal the preceding step. **Undo latest changes** restores one step per listed switch. The app records original values before writing and keeps machine backups separate from user backups. A later external change, incompatible backup or unreadable field blocks that switch. Review the conflict before changing it again. Without a saved value the app cannot reconstruct an earlier setup.

**Competitive stability mode** is a one-time review. It offers to restore matching changes made here to foreground priority, network throttling, timer coalescing, power throttling, fullscreen optimisations and the retired Games task setting. It leaves security, untracked settings and NVIDIA profiles alone. Check PC status for restart advice.

**Monitor saved tweaks** checks the saved values every five minutes while the updated tray companion runs. It reports changes without reapplying anything. **Pause maintenance during play** defers scheduled app, tool, driver and tweak checks while Windows reports a full-screen Direct3D game or a listed game is in front. It does not stop running downloads or manual checks. Both options start on.

Open **Games & background apps**, browse for a game or enter up to 40 executable filenames, choose optional background apps and select **Save settings**. Only filenames are saved. With apps selected, the tray checks focus roughly every three seconds. It lowers selected normal-priority processes to Below normal during play and restores them when you switch away, deselect them or exit the tray normally. It leaves changed priorities alone. If the tray is forcibly terminated, restart the affected app to reset its priority. Voice, capture and launcher processes are outside the selection.

### Session undo

Session undo is held in memory and ends when the app closes. It covers tweak
registry values and the original active power plan, boot timer flag, memory
features, service state, firewall/offload settings, USB power settings and NVIDIA
telemetry task states. It does not delete a newly created power plan or undo
separate debloat, Defender, driver-profile, installation or repair workflows.
Use a Windows restore point for wider recovery. Windows Defaults and individual
off switches still apply their documented off values; they are not a factory reset.

Bulk actions now reconcile with verified backend states and report partial failures
or unknown state instead of showing unverified success. Disk Cleanup accepts only
server-owned category IDs and skips symbolic links/junctions and protected app files.


[![Tech Lounge Tweaks video preview](https://raw.githubusercontent.com/RaheemC4/tech-tips/main/docs/techlounge-feature-tour-poster.png)](https://github.com/RaheemC4/tech-tips/raw/refs/heads/main/docs/techlounge-feature-tour.mp4)

[Watch the 48-second tour in the README](https://github.com/RaheemC4/tech-tips#readme) or [download the 4K video](https://github.com/RaheemC4/tech-tips/raw/refs/heads/main/docs/techlounge-feature-tour.mp4). See how to find a tweak, keep your Start pins, follow a driver update, identify a slow USB link, trace a PCIe connection, check drive history and undo a setting. The tour uses the dashboard with sample data, condensed progress and an original soundtrack.

Rapid floating-tool drags retain movements that arrive while the host is catching up.

Tool closure hands input back to the host before hiding the tool, and slow shutdown
no longer triggers an automatic reopen. NVPI caption covers are host-owned windows,
clipped to its rounded frame without cross-process child-window parenting.
The NVPI covers use the selected publisher theme's original header colour.
NVPI starts under a hidden host-owned staging window, then transfers to the main
host once fitted. This keeps startup rendering hidden without repeatedly emptying
its window region; the extra fixed settling delay is skipped when staging succeeds.
If initial ownership needs the region fallback, that region is restored once
cloaked staging succeeds, so it cannot keep the fitted tool invisible.
Its Open button shows **Opening…** until the subwindow is ready. Driver/profile
initialization still takes time. BCU and DLSS keep their existing launch paths.
Saved maximization, splash and backdrop settings are normalized before launch;
the startup guard also handles late titles and restored bounds. NVPI retains
control of its WPF nonclient rendering rather than forcing a DWM frame reset.
NVPI settings tolerate the publisher file's mismatched UTF-8/UTF-16 declaration
and are saved with a matching encoding. BCU's native caption and system buttons
are removed, including if loading restores them, so its red X cannot cover the
host's themed close button. The tool is hidden before the host UI is activated.
Native fixtures exercise slow closure against a competing foreground window;
live compatibility with each publisher still requires verification.

The Defender chooser distinguishes installed app files from leftover Windows Security
package registrations. With the antivirus absent, remaining folders are recommended
for cleanup; Security-only removal skips antivirus and broader security changes.

Mouse back/forward buttons and Alt+Left/Right navigate between visited pages.
The main window opens centred in the usable area of the monitor containing the mouse pointer.

Every page reads the **live** system state, so the app shows what is actually
set on your machine rather than assuming. The dashboard has a curated recommended
preset, and individual pages explain the scope and undo options for their changes.

![Overview](home.png)

---

## Download

**[⬇ Download TechLoungeTweaks.zip](https://github.com/RaheemC4/tech-tips/releases/latest/download/TechLoungeTweaks.zip)**

1. Download and extract the ZIP, then run **TechLoungeTweaks-Setup.exe**.
2. Choose **Browse** to put a `TechLoungeTweaks` folder on a local drive, or type the exact folder you want. A new folder must be empty. **Use default** restores the suggested location for your Windows account.
3. Check the space needed, then select **Install**. **Open app** launches the dashboard. You can also open it from Start or use the tray icon for quick actions.

**Installed size** counts the app files. Setup may need more space while it unpacks. The free space turns green with at least 25% to spare and yellow when the app fits with less room. Red means there isn’t enough space. Choose another drive or free up the amount shown. If setup needs temporary space on the Windows drive, it names that drive.

Updates use your chosen folder. If you install to a different location later, shortcuts point to the new copy. The previous folder stays on disk. Check that the new copy works before removing any old files.

Installation shows preparation, file extraction, shortcut creation and verification. The tray starts at sign-in by default. Reinstalls and background upgrades keep your startup preference.
Cancellation stops before the new version becomes current. Once setup reaches
its final registration step it finishes that step instead of interrupting it.
Automatic app updates use the same installer with the entire interface bypassed.

![Native installer](installer.png)

![Uninstaller](uninstaller.png)

Uninstall through Windows Settings. This removes the app, its shortcuts and the tray companion. Windows tweaks and your saved preferences remain.

The existing download URL is unchanged. The ZIP now contains a setup program,
not a portable app folder. Existing portable users run setup once to migrate;
the old portable copy can be kept until the installed version is verified.

### Installed app and tray companion

The native tray companion runs without administrator rights. It opens a compact
moonlit popup using the saved accent colour, with real power-plan selection
(including creating and selecting Ultimate Performance when absent), disk cleanup,
a connection test, a restore point and GPU driver checks. Actions run inside the
popup. Minimize the dashboard for the fastest return with **Open app**. **X** closes the dashboard completely and leaves the tray running. **Opening…** appears when the tray starts a fresh dashboard. Windows may ask for administrator permission when starting it. Work continues when the
popup is dismissed. The tray saves your last complete speed test and restore point date even after you exit.
Use the tabs to switch tools during a scan, speed test or driver download. Select **Drivers** to follow the same download. The screenshot below uses demonstration data.

When you open Quick actions from the hidden icons panel, that panel closes first. Right-click the icon and select **Exit companion** to close the desktop app, its floating tools and the tray. If a tool asks you to save work, respond to its prompt to finish closing.

![Tray quick actions](companion.png)

Windows asks for administrator permission only for actions that need it. Scanning leaves your files alone. Check the selected categories before confirming deletion.

The tray starts about 30 seconds after sign-in and checks for releases about 30 seconds later, then every 15 minutes. An active task can delay the next automatic check. The tray validates the installer archive against both the repository manifest and GitHub release digest, then installs quietly alongside the running version. An open desktop app can finish its work. The next launch uses the updated version. Earlier portable and legacy-feed installations need a one-time installation from GitHub.

Setup installs under `%LOCALAPPDATA%\Programs\TechLoungeTweaks` by default.
Versioned payloads preserve the previous version during installation; older
unused versions are pruned while the app is closed. Settings,
theme and logs remain under the user's profile. The complete tools are bundled
for offline installation; there is no second payload download during setup.
The tray uses Windows' existing .NET Framework, and loads the Python/backend
process only while a quick action is running. No WebView or full app stays open
just to show the tray icon. Idle appearance has no animation loop.

### Packaging and first launch

The installer targets Intel/AMD x64 Windows 11. It contains the existing
PyInstaller app and BCU's complete x64 runtime, omitting BCU's separate ARM64
payload. Setup uses fast zlib decompression; the enclosing ZIP stores the already
compressed installer without another compression pass. Installation speed depends
on CPU, disk and antivirus scanning and is not guaranteed on every PC.
The installed app does not extract its runtime on each launch.

The Nuitka packaging experiment has been retired after testing did not resolve Defender detections. Use the standard download above.

The app is unsigned. SmartScreen reputation warnings, Smart App Control blocks,
and antivirus quarantine are different outcomes. If a file is quarantined,
record the detection name and affected file for investigation; do not assume
that every detection is a false positive. Changing ZIP extraction software or
removing a downloaded-file marker does not resolve antivirus detections.

The app requests administrator access for system-wide settings. WebView2 is
also required, as described below.

### Requirements

| | |
|---|---|
| **Windows 11** | Works out of the box |
| **Windows 10** | Needs the [WebView2 runtime](https://developer.microsoft.com/microsoft-edge/webview2/) (free, from Microsoft) - the app checks on launch and links you to it if it is missing |
| **NVIDIA GPU** | Only needed for the NVIDIA Control Centre; everything else works on any machine |
| **App Installer / winget** | Optional. Install Apps prefers it, and falls back to direct vendor downloads when a debloated image has removed it |

---

## Before you start

**Make a restore point.** Choose **System restore** in the app or **Restore** in
the tray. Check that Windows created the point. Back up personal files separately.

Two tweaks will break games with kernel-level anti-cheat. They are marked
with a yellow warning in the app, but to be explicit:

- **Disable Memory Integrity** - Valorant (Vanguard) and FACEIT will refuse
  to launch.
- **Disable CPU Mitigations** - weakens Spectre/Meltdown protection.

Read each option before applying it. App removal and clearing Start pins are
not reversed by **Presets → Restore Session Changes**.

---

## What's in it

### Tweaks

![Tweaks](tweaks.png)

Around 50 tweaks across nine categories. Each one shows whether it is
currently applied, and the toggle works both ways.

| Category | What it covers |
|---|---|
| **Performance** | GameDVR, Game Mode, fullscreen optimizations, power throttling, Ultimate Performance plan, CPU priority |
| **Graphics** | Hardware GPU scheduling, variable refresh rate, windowed optimizations, mouse acceleration |
| **GPU** | NVIDIA and AMD driver-level tweaks - only the ones for your card are shown |
| **Networking** | Nagle's algorithm, network throttling, offloads, firewall popups |
| **Power** | Dynamic tick, timer coalescing, USB selective suspend and power management |
| **Advanced** | Memory compression, page combining, CPU mitigations |
| **System** | Sticky/Filter/Toggle keys (the Shift x5 pop-up), shutdown speed, menu delay, startup delay, SysMain, telemetry service |
| **Privacy** | Telemetry, activity history, advertising ID, error reporting, typing/speech/ink collection |
| **Explorer & UI** | Classic context menu, Bing in Start, snap layouts, lock screen, widgets, ads |

### One-click setup

On **Overview**, select **Apply Recommended** for a short checklist. Click outside the checklist or press **Esc** to cancel. **Review tweaks** opens the preset in **Presets**. Use a switch to skip a group, or open a group to choose individual changes. Only **Apply changes** runs your choices. A skipped setting keeps its current value. These choices apply to this run only. Regular switches in the tweak categories respond immediately and verify the result with Windows.

![Review Recommended](review.png)

**Recommended tweaks** measures the 11 recommended switches, including **Enable Game Mode**. If all 11 are on and you have eight optional switches on, the score is 100. The tray still counts all 19 of the 52 switches. App removals, Start pins and other one-time changes are separate. Select **Review settings** to check your choices. If one recommended switch is missing, the checklist names it.

Select a category under **Tweaks** to see **Apply category** and **Revert category** at the bottom of every page. You can switch categories while one is running. Choose **Apply category → Add to queue** to run the next one in order. **Cancel queued** removes a waiting category. Applying or reverting **System** leaves **Pause Windows Updates** as you set it.

The **Presets** tab also contains the other batch actions.

| Button | What it does |
|---|---|
| **Apply Recommended** | Turns on Game Mode and applies the privacy, app removal and customization choices below. Leaves Windows Update, other gaming tweaks, Xbox, Game Bar, NVIDIA settings, Defender and virtualization alone. |
| **Apply All** | Asks for confirmation, then applies the legacy tweaks (including Windows Updates paused until 2051 and risky ones), Defender off and the curated Debloat & Customization options. |
| **Restore Session Changes** | Restores values captured before this session changed a tweak, including original registry types and missing values. Leaves untouched tweaks alone. Does not undo other tools, app removals or Start pins. |
| **Windows Defaults** | Turns legacy tweaks off and enables Defender. Leaves NVIDIA driver profiles unchanged. Does not undo the new debloat actions. |

App updates and all general presets preserve NVIDIA driver profiles. Recommended
uses the same preset from the dashboard and the Debloat & Customization page.

### Pause Windows Updates

**Tweaks → System → Pause Windows Updates** pauses feature and security updates until
31 December 2051 using the pause-date settings from
[Aetherinox/pause-windows-updates](https://github.com/Aetherinox/pause-windows-updates#registry-scripts).
**Apply All** includes this pause. **Recommended** leaves the existing update schedule unchanged. The toggle reads the
current registry pause dates/status; Windows can override them after servicing
or organization policy changes. Turn the toggle off, use Windows Defaults or
choose Resume updates in Windows Settings to resume updates.

This integration changes the pause dates and pause-duration limit; it does not
change update services, active hours, WSUS or driver-update policy. Security
fixes are paused too, so resume updates when you want to install them. The
reviewed source revision and MIT licence are bundled; no script is downloaded
or run from the internet when applying a preset.

![Pause Windows Updates](pause-windows-updates.png)

### Debloat & Customization

![Debloat & Customization](debloat.png)

This page integrates selected helpers and settings from
[Win11Debloat](https://github.com/Raphire/Win11Debloat). It does not run the
upstream default preset. Existing options such as Bing search remain in their
original tabs instead of appearing twice.

**Apply Recommended** selects these customization changes: show file extensions
and hidden files, hide Home from Explorer navigation, align the taskbar left,
hide the taskbar search icon, show clock seconds, enable dark theme, hide
"Learn about this picture", clear existing Start pins once, use the Start All
Apps list, hide Start recommendations, disable Bing and Copilot in search, hide
Task View and enable the taskbar End Task option.

It also applies selected privacy and advertising settings and disables Copilot,
Recall, Click to Do and AI additions in Paint, Notepad and Edge. The optional
packaged apps selected for removal are Clipchamp, Cortana, Bing Finance, News,
Sports and Weather, Get Started, the Microsoft 365 promotional hub, Mixed Reality
Portal, Skype and the packaged Copilot app. Missing apps are already satisfied.
Xbox, Game Bar, Gaming Services, Microsoft Store, printing and Windows framework
packages are excluded. Game Mode is the only gaming switch in Recommended.

The switches select what the next **Apply selected** action will do; the status
beside each option reports its detected state. **Apply all** asks for confirmation.
Hide Gallery and hide duplicate drives are optional and off in Recommended.
Unavailable options show their minimum Windows build and are skipped. Some Start
policies depend on edition and feature rollout: a stored policy does not guarantee
that every Windows build will change its appearance. Sign out or restart manually
if Windows has not refreshed the interface.

**Clearing Start pins is a one-time action per existing user profile** with a
Start layout file. It does not lock the layout or change the default profile;
users can pin apps again. Successfully processed profiles are recorded so later
runs preserve newly added pins. The upstream helper backs up the old layout beside
the profile's `start2.bin` file.

Registry changes have individual **Undo** actions using upstream undo settings.
Registry backups and the last run log are kept under
`%LOCALAPPDATA%\TechLoungeTweaks\Debloat`. Undo is not offered for removed apps or
cleared pins; reinstall wanted apps through Microsoft Store and repin them yourself.

### NVIDIA Control Centre

![NVIDIA Control Centre](nvidia.png)

Open **More tools → NVIDIA Control Centre → Driver settings**. Reading a profile or updating the app applies nothing. Use **Games** to search NVIDIA driver applications, running processes and Steam or Epic matches. You can also browse or type an executable filename. Matching is by filename. Check the affected applications because several games can share one driver profile. Saving an unknown executable creates a new profile. **Global** affects applications that inherit those settings.

**Review preset** shows Balanced, a ten-setting replacement for the old global import. Custom values start unchecked. Choose individual fields, stage them and inspect every linked value in **Review** before saving. Other starting points include Competitive, Smooth G-SYNC, Cinematic, Dynamic generation and Power saving. In Smooth G-SYNC choose the actual game display to calculate a suggested cap three FPS below its refresh rate. The presets are optional suggestions. General Windows presets cannot import or restore NVIDIA profiles.

- **Frame pacing** links the driver and Control Panel cap fields. Use 0 for off or 20–1000 FPS. Low latency mode links the render queue and Ultra setting. In-game Reflex takes precedence. Display-specific adaptive sync permission and active VRR status are separate from the global G-SYNC preference.
- **Performance** includes cache size, compiler policy, presentation and game-specific Resizable BAR where available. Hardware and firmware support are still required. To request immediate shader compilation, use NVIDIA app → Graphics → Global Settings → Shader Cache → Compile Now.
- **DLSS & motion** offers separate quality, scale, model and generation settings. For **Custom**, enter a scale from 33 to 100%. Dynamic generation needs compatible hardware and games. Turn off conventional caps and V-Sync before using it. Confirm actual models in the NVIDIA overlay. Applying an override does not add DLSS to a game.
- **HDR & colour** is for game settings. Use RTX HDR for SDR games with Windows HDR active. Avoid double processing with in-game HDR or Windows Auto HDR. Enter a calibrated brightness for your own display. **Image quality** includes filtering, LOD bias, sharpening and legacy antialiasing. Compatibility depends on the rendering API.
- **Display** reads active outputs and monitor-reported peak brightness. Test supported resolution, refresh, scaling, adaptive sync, output colour or Windows HDR changes one at a time. Confirm within 15 seconds. Keep the app running during a preview. For game HDR, load an executable and arm one session for the selected display. Keep the dashboard open through game exit. The app checks for later changes before restoring on exit or normal shutdown. A crash or disconnected display may require a manual reset in Windows. Use NVIDIA app for DSR and DLDSR factor selection, smoothing and vendor-only display settings, then refresh to see available resolutions.
- **Video** is separate from game HDR. On a single recognised NVIDIA adapter it manages [RTX Video driver preferences](https://github.com/marcmy/RTX-Video-Tuner) for Super Resolution, priority, HDR and indicator, plus output controls where identified. These registry fields are undocumented. Use **Review video** and restart playback. Readback verifies preferences only. Cached settings may need a sign-out. Undo affects still-matching values from the last video change.
- **Benchmark** shows optional live GPU readings. Load a running game, choose 15, 30 or 60 seconds and switch back within five seconds. The live capture requires the signed NVIDIA FrameView SDK PresentMon utility and trace permissions. Alternatively import a UTF-8 PresentMon CSV up to 32 MB with Application and MsBetweenPresents, FrameTime or CPUFrameTime columns. Only the busiest matching process and swap chain contribute. A run needs 120 frames. The lows use the reciprocal of the 99th and 99.9th percentile frame times, with the latter shown from 1,000 frames. The graph plots peak frame times per interval. These are application presents, which can differ from final displayed FPS. Repeat the same scene and settings before drawing conclusions. Up to 12 summaries per executable stay on this PC.

**History and recovery.** Save a reference before a driver update. Return to the same target to compare supported fields and review selective restoration. Edits automatically store previous overrides before committing. Undo checks current values so later edits are preserved. Up to 12 edits per target are kept, including undo operations. Reset removes a supported override and leaves the profile in place. Import and export handle one .nip profile at a time. Only supported DWORD settings are transferred, never GPU identifiers or application associations. Select the target yourself before importing. Old backups stay untouched. For a complete driver archive or advanced profile administration use the separately bundled Profile Inspector.

The centre uses [NVIDIA DRS](https://docs.nvidia.com/nvapi/group__drsapi.html) and extended driver calls used by [Inspector Revamped](https://github.com/xHybred/NvidiaProfileInspectorRevamped). Unavailable controls are listed under **Driver support**. Driver readback cannot establish a performance gain or game compatibility. The page is unavailable without an NVIDIA GPU.

![No NVIDIA GPU](nvidia-amd.png)

### Windows Defender

![Defender](defender.png)

One toggle for the whole of Microsoft Defender, with the live state of each
component listed underneath.

**Tamper Protection.** Since Windows 10 1903, Windows blocks *every* app -
this one included - from switching real-time protection off while Tamper
Protection is on. There is no legitimate way around that, and anything
claiming otherwise is using a malware technique. So the toggle opens the exact
Windows Security page for you to flip that one switch yourself, then finishes
the rest. The same toggle turns everything back on.

**The antimalware service stays in memory.** With everything switched off you
will still see `MsMpEng.exe` running, and Windows still reports the service as
enabled. That is normal and not a failed toggle - Windows keeps the service
resident for as long as Defender is the installed antivirus, and nothing can
unload it. What matters is real-time protection, which is what the toggle
follows and what actually scans files. The page says as much underneath the
component list so it is not mistaken for something that did not work.

Turning Defender off leaves the PC with no antivirus until it goes back on.

**Permanently remove Defender.** The button opens a themed, mouse-operated chooser
inside the app, using a reviewed adapter for the bundled
[Defender Remover](https://github.com/ionuttbara/windows-defender-remover)
(release13-rev1). Choose Defender plus Windows Security, antivirus removal while
keeping the Security app, or remaining files after removal and restart. Each
choice requires confirmation. Antivirus removal choices also disable SmartScreen,
UAC, VBS and other protections; recovery may require reinstalling Windows.
Save work and make a system backup first.

The chooser reads this PC when opened: antivirus service, Windows Security package
registrations and manifests, remaining Defender folders and loaded engine/filter.
A package record without app files is labelled **Not installed**. When the antivirus is absent and no components remain loaded,
**Remaining Defender files** is recommended if folders remain. The combined option
is recommended only when both apps are installed. When Defender is absent, that
option becomes **Windows Security only** and runs an explicitly limited worker mode,
without antivirus registry changes or SmartScreen removal. Unknown checks stay **Unknown**.

The SHA-256-verified payload runs without a separate console. Progress and errors
appear inside the app; an operation log is retained. Returning to the Defender
page preserves progress, and the app waits for removal to finish before closing.
The Security adapter derives a validated family name even when only a provisioning
record remains, and checks the DISM removal-policy operation before attempting removal.
A failed policy step stops that package's removal attempt. There is no blind retry.
When antivirus removal is selected and its service exists, the original registry
payloads still run through `regedit /s`. Warnings remain visible rather than being
reported as a clean removal. AppX diagnostics are limited to the current operation's
time window, so earlier logon errors are not presented as this attempt's cause.
Expand **Log location** and choose **Open log folder** to inspect the operation and
servicing logs. A missing manifest or a remaining policy restriction can still
prevent Windows from removing a damaged package; this release does not claim
successful removal on the affected PC without a real post-operation check.
Restart Windows manually after completion and refresh Defender status. There is
no forced restart or scheduled logon console. The upstream CC BY-NC 4.0 licence
and attribution are included. This adapter updates through reviewed app releases.
Validation uses fixtures and mocked removal calls; actual removal is not run on
the development PC.

![Defender removal chooser](defender-removal.png)

![Removal log folder](defender-removal-log.png)

### Connection test

![Speed test](network.png)

Open **Speed test** on the dashboard or **Speed** in the tray. **Speedtest.net · Auto** is selected by default. If you previously chose built-in servers, your choice stays in place after an update.

![First speed test in the tray with Speedtest.net selected](tray-speed-start.png)

The first time you use Speedtest.net, review the [licence](https://www.speedtest.net/about/eula), [terms](https://www.speedtest.net/about/terms) and [privacy policy](https://www.speedtest.net/about/privacy). Selecting **Start test** accepts the licence and terms and lets Ookla receive your IP address, device details and test data. The app downloads and verifies the [official Speedtest CLI](https://www.speedtest.net/apps/cli) directly from Ookla for personal, non-commercial use.

**Choose a server**

1. Select **Speedtest.net · Auto** on the dashboard or **Servers** in the tray. If a server is already selected, its name replaces **Speedtest.net · Auto**.
2. Select **Find nearby servers** if prompted. This downloads the client if needed and requests the nearby list without running a speed test.
3. Search by provider or town and select the matching row. If the server is missing, type its numeric ID and select **Use server ID**. For example, search for **BeFibre** in **Belper** or enter **65375**.
4. Select **Start test** or **Test again**. The dashboard and tray share this choice across restarts and app updates. Choose **Auto** to return to automatic selection.

![Nearby server picker with provider, town and server ID in the tray](tray-speed-servers.png)

A manual test uses only the chosen server. If it can’t complete, choose another server or **Auto**. The list and results can differ from the website. In **Auto**, Ookla picks a nearby server each time. If it can’t connect before the transfer begins, the built-in test takes over. An interrupted transfer leaves your previous complete result in place.

To use the built-in test instead, open the same menu and choose **Use built-in servers**. It compares short transfers and can use different servers for download and upload.

Choose **Start test**. The progress ring tracks the current run. Watch the
highlight move from idle latency to download and upload as readings arrive.
You can leave the page and return without interrupting the test.

The final grade measures the extra delay when your connection is busy.
Expand **Added latency (ms)** for the thresholds or select a **?** for more
detail. Check the activity results for calls, streaming and gaming.

### Hardware inspector

Open **More tools → Hardware inspector** or select **Hardware inspector** in **System info**. Right-click the tray icon for **Hardware inspector**, **Recent connections** or **Inspector settings**. The settings entry shows MCP status. When monitoring is on, an amber dot marks issues and the menu gives the count. The shortcuts reuse the open dashboard when available. **Ctrl + K** finds the inspector by name or by terms such as “USB” and “NVMe”. You can also launch the versioned dashboard executable with `--inspect`.

![Hardware connections with a USB link selected](hardware.png)

**Check a connection**

1. Choose **Slower links**, **Missing drivers** or **Other issues**. Select a result for its readings and suggested checks. **Devices** returns to the normal list. Turn on **System nodes** to include lower-level and software entries. Counts refer to reported nodes. One peripheral can create several.
2. Search by model, class or connection. The connection menu also lets you choose a device type. Try `kind:monitor` or combine filters such as `bus:usb is:slow speed:<5g`. Use `g` for Gbps or `m` for Mbps. The speed filter compares reported signalling rates, including aggregate raw PCIe rates. A missing rate stays unknown. **Cards** changes the layout. Navigate between views with **Alt + Left** and **Alt + Right** or the mouse side buttons. **Ctrl + ,** opens the inspector settings.
3. Use **Tree** to follow parents and **Board** to choose memory or PCIe parts. The drawing is a logical layout. Windows may not report physical position, CPU versus chipset routing, an empty M.2 or SATA socket, or shared lane rules. Check the motherboard manual before moving hardware. Free USB ports are logical hub entries and may share a socket.
4. **Scan** or **F5** reads the hardware again. Recent results can be reused for ten seconds when returning to the page. An open inspector listens for Windows device changes. A change to a cable, display mode or network speed may need a manual scan.
5. **Rename** saves a nickname on this PC. Save an empty name to clear it. **Search online** previews the device name and, where available, a vendor and product code. Choose a search provider or use DeviceHunt for the product code alone. Searches use Brave when it is the default HTTPS browser. Check for personal information before continuing.

**How to read the results**

- USB reports the speed class Windows confirms, including lower bounds such as 10 Gbps+. Requested current is the device’s configuration limit. A cable’s rating and actual power draw may be unknown.
- PCIe shows generation and negotiated lanes. Link speed can change at idle. Display comparisons use modes available at the current resolution. A higher refresh rate at a lower resolution won’t trigger a warning.
- Memory uses firmware-reported configured and rated speeds. An XMP or EXPO suggestion does not prove a profile exists. The theoretical bandwidth figure is for a 64-bit channel.
- Drive health, temperature, hours, wear, SATA rates, Wi-Fi signal, Bluetooth charge and adapter capabilities depend on driver support and permissions. A blank maximum indicates missing evidence. The app does not perform a write benchmark.
- **Safe eject** appears for mapped USB disks. Close all files first. Confirm the request and wait for Windows to finish. A changed, shared, boot or system drive or a refusal from Windows stops the request. There is no forced dismount.
- **Leftovers** shows remembered devices, offline Bluetooth pairings where available, and third-party INF packages without a direct PnP match. An unused-looking package may support an extension or recovery. Review hidden devices in Device Manager. No package removal runs from this page.

**History and alerts**

![Connection history showing a change of speed and a possible drive dropout](hardware-history.png)

A storage device seen disconnecting and returning within 60 seconds is a possible dropout. A deliberate unplug can look the same. Rapid changes between scans, sleep and time with the companion closed may leave gaps. **Settings → Watch in the tray** enables scans after Windows device changes. **Notify me** enables alerts for new issues and possible dropouts. The tray groups bursts and defers scans while a recognised game is active when game deferral is on. These options start off.

Local history keeps up to 2,000 events for 30 days, pruned on the next scan. The most recent baseline and up to 500 local names are stored alongside it in `%LOCALAPPDATA%\TechLoungeTweaks\hardware.json`. There is no separate service. Turn off tray monitoring, close the dashboard and exit the companion before removing that file to clear the history and names.

**Reports and Fleet**

**Export** writes a new JSON, CSV or Markdown file with the entire scan, including system nodes and local names. The JSON contains structured device data and scan warnings. Review any detailed report for private model names or custom labels before sending it to anyone.

In **Fleet**, select **Share this scan**, use a distinct label for each PC and choose a trusted folder. This writes the label, timestamp, counts and a partial-results flag. Repeating the label updates its file. On another PC, use **Read folder** and select the same folder. The inspector reads up to 500 compatible summaries, with the highest issue count first. These are snapshots. Refresh them explicitly. Nothing is automatically uploaded.

**Local command and MCP**

For the default installation, run the following in PowerShell as your usual Windows user. Substitute your chosen installation directory if necessary. The windowless executable sends output to a pipe or file.

```powershell
$root = Join-Path $env:LOCALAPPDATA 'Programs\TechLoungeTweaks'
$version = (Get-Content -LiteralPath (Join-Path $root 'current.txt') -Raw).Trim()
$dashboard = Join-Path $root "versions\$version\TechLoungeTweaks.exe"
& $dashboard --hardware issues json | Out-String
& $dashboard --hardware list csv | Set-Content -LiteralPath '.\hardware.csv' -Encoding utf8
```

Use `list` for all nodes or `issues` for flagged devices. Supported formats are `json`, `csv` and `md`. For a source checkout use `python src/main.py --hardware list json` in the app build environment.

For local agent access, enable **Settings → Read-only MCP** inside the inspector. In a trusted client, set the command to the resolved dashboard path and pass `--hardware` and `mcp` as separate arguments. The two tools are `hardware_list` and `hardware_issues`. They return a fresh local report over standard input and output. They cannot change settings, eject drives or import paths. The client decides what it does with the returned data. Disable MCP to reject new calls and close the client to end the process. Refresh the versioned path after an app update.

For shell-based assistants, see the [read-only hardware skill](techlounge-hardware/SKILL.md). It is an optional file. The installer does not change your agent configuration.

The feature was independently implemented using Windows APIs, inspired by [Plugged](https://github.com/TriptoAfsin/plugged). It does not bundle Plugged.

### System information

![System Info](sysinfo.png)

CPU, motherboard, memory (including whether XMP looks active), graphics,
storage health and network adapters. Read once in the background while the app
opens, so switching tabs is instant.

### Tools

- **Windows setup** in **More tools → Windows setup & repair** groups your Windows edition,
  release, build and activation status. **Open MAS menu** verifies the bundled
  Microsoft Activation Scripts 3.12 file before opening its interactive menu
  in PowerShell. Choose an action there or exit. Opening the menu by itself
  does not select an activation or change your edition.
  **Activation details** shows the current status when Windows is activated.
  Otherwise **Activate Windows** checks licensing before opening the bundled
  MAS HWID tool.
  **Change Windows Version** opens a mouse-operated chooser inside the app,
  shows the current edition and lists Windows-supported target editions. The
  scrollable list has a slim, rounded theme-accent scrollbar with room beside
  the buttons; mouse-wheel and keyboard scrolling remain available.
  A second confirmation names the selected target before applying it through a
  hidden helper. This does not upgrade Windows 10 to 11 or offer unsupported
  downgrade paths. Edition changes may need activation and a manual restart;
  the app never restarts the PC automatically. Use **Refresh status** to recheck.
- **Boot Optimizer** - detects your CPU and GPU, then applies startup and
  shutdown tuning that suits them. Preview shows exactly what would change
  before you commit. Secure Boot, TPM and VBS are never touched, so kernel
  anti-cheat keeps working. Every change is written to a rollback file.
- **Disk Cleanup** - temp files, Windows Update cache, delivery optimization,
  crash dumps, thumbnails. Shows size per item, you pick what goes.
- **Drivers** checks for updates as soon as you open the page. You can switch
  pages or cancel the check. Returning within 30 seconds reuses recent results.
  For five minutes after a successful search, automatic checks can use
  recent Windows results for the same devices. The catalog is still checked
  online. Choose **Check again** for a fresh online search. The scan uses
  your configured Windows Update service and skips Microsoft Voice Clarity.

  Available updates appear first. The rest of your installed drivers appear
  below. Filter both groups by device type or search for a name, provider,
  version or driver file. Matching devices with the same driver and status
  share a row. Expand an installed driver for the file, device class and
  any reported problems. The installed list works offline. Use its circular
  arrow to refresh devices, or **Check graphics again** for a vendor check.

  On Windows 11 x64 the scan sends supported model IDs to the
  Microsoft Update Catalog. Device instance IDs stay on your PC. Supported
  adapters include models from Intel, Realtek, Qualcomm, MediaTek, Broadcom,
  NVIDIA and AMD. It also recognises some [TP-Link](https://devicehunt.com/view/type/usb/vendor/2357),
  [D-Link](https://devicehunt.com/view/type/usb/vendor/2001), [NETGEAR](https://devicehunt.com/view/type/usb/vendor/0846),
  [ASUS](https://devicehunt.com/view/type/usb/vendor/0B05), [Edimax](https://devicehunt.com/view/type/usb/vendor/7392),
  [Belkin](https://devicehunt.com/view/type/usb/vendor/050D) and [Mellanox](https://devicehunt.com/view/type/pci/vendor/15B3)
  adapters. Coverage depends on the device, its driver and Windows version.

  Windows Update and the Microsoft Update Catalog run together. On the first
  automatic check, you can start eligible catalog updates while Windows finishes.
  If you clear a checkbox, late results won’t add drivers to your selection.
  **Check again** keeps your current results visible until the full search
  finishes. Cancelling leaves the previous list on screen.

  **Available updates** includes Windows Update offers, exact matches for
  supported network and Bluetooth packages, and selected Intel releases.
  Save your work before starting. Your screen or connection may briefly drop.
  All eligible updates start checked. **Update all** begins immediately.
  Clear a box or narrow the list to use **Update selected** for the checked
  drivers you can see. **Update** on a single row starts only that driver.
  There is no extra confirmation window.

  Follow **Download** and **Installation** for each driver. A download shows
  its percentage when the total size is known. For other steps, a moving bar
  shows activity. The row shows when Tech Lounge is checking the package,
  making a backup, installing the driver or confirming the new version.

  **Retrying** means a direct download was interrupted. Tech Lounge makes
  up to two more attempts. It also waits briefly if Windows Update is busy.
  **Downloaded** means the package is ready. **Already downloaded** means
  the app verified a saved copy and reused it. Tech Lounge keeps up to 3 GB
  of direct downloads and clears files older than seven days the next time
  it checks that folder. Windows Update manages its own downloads.

  **Confirming** means Tech Lounge is waiting for Windows to show the new
  driver on the same device. When the other drivers finish, Tech Lounge
  checks any direct installs it couldn't confirm once more without running
  setup again. If you see **Not confirmed**, read the note in that
  row. You can check the device’s **Driver** tab in Device Manager.

  A failed download or installation affects that driver alone. **Retry failed**
  tries those drivers again without searching for updates or reinstalling
  completed ones. Each row explains what happened. A restart request won’t
  stop the app from trying your other drivers. When Windows requires a restart
  before it can install a particular driver, save your work and restart once
  the batch finishes. Open **Drivers** afterwards for an automatic check.

  For seven days after an interrupted update, Tech Lounge can recognise
  unfinished work on this PC. It checks installed versions again and selects
  only matching unfinished updates. Choose **Resume updates** to continue.
  If the device or package changed, check the new result before installing.
  Opening the app never starts a driver installation by itself.

  Tech Lounge checks direct downloads against their checksums, verifies signatures
  and saves existing driver packages in the Driver backups folder in local app data.
  Windows can decline a driver.

  Tech Lounge downloads and checks all direct packages before updating any
  devices, so a network change won’t interrupt the remaining direct downloads.
  For [Intel X550 Ethernet](https://www.intel.com/content/www/us/en/download/727998/intel-network-adapter-driver-for-microsoft-windows-11.html)
  and [supported Intel graphics](https://www.intel.com/content/www/us/en/download/864990/intel-11th-14th-gen-processor-graphics-windows.html),
  starting an update accepts the linked terms for that driver.
  The graphics driver installs last without a separate wizard or optional apps.
  Tech Lounge leaves your apps open and lets you decide when to restart.
  The supported system packages
  include specific versions for Intel Management Engine and Serial IO GPIO.

  On Windows 11 x64 from 23H2 the scan checks for newer catalog entries for
  selected Intel models and falls back to the bundled comparison if unavailable.
  A newer, exact catalog match can replace the bundled graphics offer on the
  same driver branch. Direct Intel downloads use the versions and file checks
  included with this copy of Tech Lounge.
  The catalog check also recognises supported Broadcom and ASIX USB adapters
  and Marvell and Aquantia network controllers.
  **Review only** means a model or version match has no approved installation
  route here. These rows stay out of **Update all**. Check the listing and your
  PC maker’s support page. Other versions may exist outside these sources.

  Use the arrow beside **Update** for **Details** or **Ignore this version**.
  The arrow beside **Update all** or **Update selected** can ignore multiple
  versions. Newer releases still appear. Under **Ignored**, use **Restore**
  or **Restore all**. Only offers from the last scan can reappear immediately.

  **Back up driver** saves a supported driver in the Driver backups folder.
  For a supported device, expand its installed row and choose **Roll back**
  or use **Roll back in Windows** from its update menu. Choose **Restore
  previous driver** to back up your current driver and request the previous
  one from Windows. Follow the Windows prompt. If Windows has no previous
  driver, it keeps the current one. For shared or unsupported packages,
  review the device in Device Manager. **Export driver list** saves your
  installed drivers as a CSV file in the folder you choose.

  Choose **Uninstall driver** from a row’s menu or expand an installed
  driver and choose **Uninstall driver**. It is available for
  certain third-party packages used by a single device. Removing a driver
  can interrupt your connection or disable the device. Review the device and
  package before confirming. Tech Lounge checks for shared packages, including
  disconnected devices, and exports a backup under
  `%LOCALAPPDATA%\TechLoungeTweaks\Driver backups` before removal. Use Device
  Manager to reinstall the driver from that folder if needed.

  Firmware, uncertain matches and drivers needing additional terms are left
  to Windows. **Driver tools** opens Device Manager, optional updates or update
  history. IObit Driver Booster remains a manual backup. See the bundled tool
  warning below before using it.

  The graphics section checks your installed NVIDIA driver against the latest
  release from NVIDIA's own lookup service. Versions are compared as numbers,
  so a beta or hotfix that is *newer* than the public release is reported as
  ahead rather than as an update you are missing.
  **Download & open installer** uses the Downloads folder set in File Explorer, even on another drive.
  For NVIDIA drivers, the app verifies the downloaded package, unpacks it in the background
  and verifies the installer inside. You can cancel while it unpacks. Windows may ask for
  permission before NVIDIA opens. Review the licence and choose the components in NVIDIA setup.
  The downloaded file stays in Downloads. The temporary copy is removed when setup closes.
- **Windows setup & repair** - SFC, DISM and a read-only disk check, each with a clear
  verdict on whether anything was actually wrong.
- **BIOS Info** - firmware version, boot mode, Secure Boot, TPM,
  virtualization and memory speed.
- **Apps** - runtimes, browsers and game clients, installed silently
  from the vendor. See below.
- **Virtual Machines** - switch the CPU between VirtualBox and Windows'
  hypervisor-backed security. See below.

### Included tools and updates

![Included tools](tools.png)

This personal build also includes **IObit Driver Booster 13.5.1.400** and
**TreeSize Professional 9.8.0.2301** from the supplied archives. Open launches their
application executables directly in the host's floating tool frame. Drag the
tool name or the app’s title bar to move both windows together. **Hide** keeps the session running. Choose **Open** to
restore it or **×** to close it. Their custom headers remain accessible.
They show an **Included version**, and TechLoungeTweaks
does not automatically replace them with a different publisher or repack version.
TreeSize's About window is verified as Professional 9.8.0.2301, and Driver Booster
is confirmed displaying 13.5 Pro (bundled executable 13.5.1.400). Both packaged
executables match the supplied archive hashes. Their duplicate window controls
are clipped while menus remain accessible; the host frame supplies the tool Close
button and keeps both tools centered during custom window movement.
Before Driver Booster opens, the repack's supplied settings are applied to disable
its own automatic product updates, automatic scans and automatic driver downloads,
and make Close exit rather than minimize to the tray. Existing unrelated preferences
are retained, with a first settings backup. Launch checks the bundled executable's
hash and refuses a different running copy, preventing a locally installed Free
version from intercepting the Open action.
Driver changes and disk cleanup are choices made inside each tool, never automatic
actions of opening a tool or applying the presets.

The third-party portable launchers, website shortcuts, registry-import wrappers,
and the encrypted `thanks4dl.rar` payload are excluded. These two supplied builds
contain modified executables with invalid publisher signatures; integration and
window tests do not establish their safety or validate their licences.

**DLSS Swapper, Bulk Crap Uninstaller (BCU) and NVIDIA Profile Inspector Revamped
come bundled and ready to open.** No separate installation or first-run download
is needed. BCU includes its .NET runtime for this x64 distribution. Its
welcome wizard is skipped through its portable first-run setting; other existing
preferences are preserved. The integrated frame targets BCU's main window rather
than its welcome, news or legend dialogs.
Startup window events suppress the initial surface before the integrated frame
is ready, including BCU's child-process startup.
Choose **Open** to use each complete app in an integrated frame inside
TechLoungeTweaks. DLSS, BCU and NVPI native title bars and window buttons are hidden;
BCU's standard caption is removed rather than cropped using an estimated height.
The tool has no separate taskbar or Alt-Tab entry and cannot be resized independently.
Press and hold the empty frame strip above the tool, then drag to move the entire
TechLoungeTweaks window. The gesture is handed to Windows on the window UI thread
so mouse capture is released correctly. Minimize and maximize/restore also run
on that UI thread and target the current app instance. Native
movement events keep the pair together without the old position-reset loop.
Only an actual drag moves the host: programmatic tool layout, maximization and
shutdown movements do not. NVPI attaches by its main-window title and restores
saved maximized state to Normal before launch, then fits it inside the frame. Positioning uses native
monitor DPI coordinates.

Click the blurred backdrop to **hide** the tool while its work continues. Open
restores the same session. The themed **X closes only the tool**, using its normal
close request so save/busy prompts can still appear. Publisher menus and client
controls retain their own styling. Closing a tool returns focus to the host;
the close icon is a centred SVG. NVPI keeps its profile selector header visible
while its native caption and custom window buttons are hidden. The frame follows
your selected theme. Minimizing TechLoungeTweaks minimizes its visible tool without ending the session;
restoring it brings that tool back. Tools hidden using the backdrop stay hidden
until Open is pressed. Closing TechLoungeTweaks requests closure of all hosted
tools, including hidden ones. If a tool needs a save/busy prompt handled, the main
app stays open until it can close, so no tool is left orphaned on the desktop.

Open **Updates** to compare installed and available versions. Choose **Update** when a newer release is available. Updating NVIDIA Profile Inspector keeps your profile and original settings backup separate.

**OpenMouse Desktop** is included under **More tools → Included tools** and **Updates**.
Choose **Open** to use its native mouse and keyboard controls. If you already run
a standalone copy, choose **Quit** on its tray icon first. The desktop app can
show its own tray icon during a session. Click the backdrop to keep working later
or use **×** on the Tech Lounge frame to exit OpenMouse.

Tech Lounge includes the unmodified Windows executable from the
[OpenMouse Desktop 1.8.0 release](https://github.com/OpenMouse-Project/Desktop/releases/tag/v1.8.0).
The publisher supplies an unsigned download. The bundling tool verifies both the
installer and the extracted application. Tech Lounge checks the application hash
again at launch. OpenMouse keeps its own preferences. Its
[corresponding source and build instructions](https://github.com/OpenMouse-Project/Desktop/tree/v1.8.0)
are available under the [AGPL v3 licence](https://github.com/OpenMouse-Project/Desktop/blob/v1.8.0/LICENSE).
The bundle includes the licence and source link in `resources/tools/openmouse`.

Tech Lounge checks [official stable releases](https://github.com/OpenMouse-Project/Desktop/releases)
on startup and normally every 15 minutes while the dashboard is open. The tray alone checks bundled tools at most once every six hours automatically during a session. Manual checks are still available.
It verifies the GitHub download checksum, extracts the desktop app directly and
checks its identity, version and licence before switching copies. It never runs
the setup wizard or opens the tool during an update. Close an active session with
**×** to let the next check update it. If a check fails or the publisher changes
the package format, the current copy stays available. The bell shows both versions
when an update is available.

**Tool dialogs** stay with their session when you move, hide or reopen the tool.
You can reposition a dialog within the frame. A fixed-size dialog can extend
past a small frame to keep its buttons accessible. Enlarge Tech Lounge if needed.
Finish any open confirmation before closing the tool. Windows permission prompts
and independent apps such as third-party uninstallers retain their own windows.

![Update panel](updates.png)

**Updates and the theme picker remain above open tools.** Their panels take
priority for both display and clicks while the rest of the tool stays visible
and running. Dismissing a panel restores the covered part of the tool.

Open the bell on any page to check the app and bundled tools. You can cancel a download while it runs. If a check fails, the panel tells you which version it could not confirm. Installed tools remain available offline.

The tray installs verified updates alongside the running version. Your open window keeps working and the next launch uses the new files. To switch sooner, select **Restart & apply** once the update is ready. Finish any work in open tools. The desktop closes and reopens on the new version. Windows may ask for administrator approval. A portable copy needs setup once to move to automatic updates.

![An app update ready to apply](restart.png)

Official stable tool downloads verify publisher SHA-256 checksums and archive paths
and sizes before activating a complete staged version. Unsupported packaging or
missing checksums leave the previous version intact. Cancellation during unpacking
takes effect after extraction. Close an open tool and reopen it to use its update.
Previous managed versions and their files remain under
`%LOCALAPPDATA%\TechLoungeTweaks\Updates`. The Updates panel shows Open and
available update actions without a Previous version button. There is no empty More options section. Publisher-specific portable settings are retained
with their original version; automatic settings migration is not guaranteed.

Win11Debloat and Microsoft Activation Scripts are hidden from the user-facing
update list. Their reviewed adapters still change through tested full app releases.
Windows policies and upstream interfaces can change, so future compatibility still
requires maintenance. Install Apps entries remain vendor-installed software with
their own update mechanisms.

App update identity is based on shipped contents, not a fresh packaging timestamp.
Rebuilding or republishing the same software does not count as a new app version.
A complete release ZIP is uploaded to **GitHub Releases**, with its source, README,
release notes and screenshots committed to the repository. The larger bundled ZIP
is not committed as a Git file. PUSH-TO-GITHUB.bat handles both steps; preparing a
release alone does not publish it.

### While something is running

![A scan in progress](resources.png)

Scans and downloads take minutes, so the app tracks them properly rather than
freezing a button. While one is going, the **Run** / **Download** button is
replaced by **Cancel** and a progress bar showing the tool's own real
percentage, with its current output line and an elapsed timer underneath.

**Windows Image Repair legitimately takes 10–30 minutes** and will sit on one
percentage for long stretches - that is DISM working, not the app hanging. The
elapsed timer keeps ticking so you can tell the difference, and Cancel stops it
cleanly at any point.

The job lives in the app itself, not the page, so you can switch to another tab
and come back to find it still running at the right progress. It will not let
you start a second copy of something already going, and cancelling a download
removes the half-finished file.

### Virtual Machines

![Virtual Machines](virt.png)

Two buttons, in plain English:

| | |
|---|---|
| **Virtual Machines** | Pick this to run VirtualBox, VMware or WSL properly. VMs run at full speed instead of crawling, and it fixes VirtualBox failing to start a machine. |
| **Gaming & Normal Use** | Pick this for everyday use and playing games. Memory Integrity stays off so installers and games stay fast. VMs still run, just slower. |

Whichever one is live is marked **ACTIVE NOW**, so there is never any doubt
which state the PC is in. **Apply Recommended** leaves this choice unchanged.

Why this is a choice at all: VirtualBox wants the CPU's virtualisation
directly, but Windows runs its own hypervisor for Memory Integrity, WSL2,
Docker and Sandbox. Whoever holds it, the other loses out.

**Memory Integrity is left off by both modes.** Turning it on taxes every
driver load - an earlier build enabled it and MSI installers slowed to a crawl
on a machine that had shipped with it off. Nothing here will ever switch it on
behind your back. The one exception worth knowing: **Valorant can ask for
Memory Integrity to be on**. If Vanguard complains, turn it on yourself in
*Windows Security → Device security → Core isolation*, and the app will leave
it alone.

**Neither button touches Secure Boot or TPM.** Those are firmware settings and
this app has no business changing them.

The hypervisor setting is recorded the first time you open the page, so
switching back restores *your* machine's value rather than a Windows default.

**Either choice needs a restart** - the hypervisor setting is applied at boot.

If CPU virtualisation is switched off in your BIOS the page says so in red, with
what to turn on (Intel VT-x, or SVM Mode on AMD). No software setting can work
around that one.

### Apps

![Apps](apps.png)

Choose a category above the compact app cards. Each category fits the standard
window without scrolling, with local monochrome app icons available offline.
Icons follow all six colour themes immediately, including Shiftd and runtime
tiles. Microsoft
Store and Xbox controls appear under File tools. Running installations retain
progress and cancellation when switching categories.

![Game clients](apps-games.png)

![Game clients with the purple theme](apps-games-purple.png)

File conversion tools, runtimes, browsers and game clients, installed silently - the useful half of a
toolbox like Ghost's, without the baggage.

| Group | What's in it |
|---|---|
| **File tools** | Shiftd 1.0.0: offline conversion, compression, image resizing and audio/video trimming, with a desktop app and Explorer submenu |
| **Chat & voice** | Discord with the latest OpenAsar nightly, Discord PTB |
| **Tuning tools** | MSI Afterburner (GPU overclocking/monitoring - installed without RivaTuner/RTSS; overclocking done in the real tool, never by this app) |
| **Runtimes** | Visual C++ Redistributables (2005–2022, x86 + x64), DirectX web installer, .NET Desktop Runtime 8 |
| **Browsers** | Edge & WebView2, Brave, Chrome, Firefox, Opera GX, Vivaldi |
| **Game clients** | Steam, Epic, Ubisoft Connect, EA App, GOG Galaxy, Battle.net, Rockstar, Amazon Games |

Each card shows how it will be installed. **WINGET** goes through the Windows
Package Manager, which is built into Windows 11 and keeps its own download
URLs and silent switches current - nothing to rot. **DIRECT** downloads
straight from the vendor's own domain. **MANUAL** means neither route is
available and the vendor page is the way in.

Downloads are checked against an allowlist of vendor domains before anything
is fetched, so a link that is not on the vendor's own domain is refused.
Installers are downloaded on demand and run silently. Vendor packages remain unmodified; Shiftd is the separate application described below.

Click **Install** on the **Shiftd** card to download the approximately 395 MB
(376 MiB) Shiftd 1.0.0 setup from this repository's pinned release. The app checks
its exact size and SHA-256 before running it silently. Shiftd requires Windows
10/11 x64 and installs for the current user under
`%LOCALAPPDATA%\Programs\ShiftdStandalone`. Its runtime and conversion engines
are included; normal conversion works offline without an account or activation.
This is the updated 11 October build, still labelled Shiftd 1.0.0.
Run the same installer again to upgrade or repair Shiftd. The setup is unsigned.

Open **Shiftd** from the Start menu for batch conversion, compression, maximum
output-size targets, image resizing and audio/video trimming. Image resizing
keeps proportions and never enlarges smaller images. Size targets apply per
output file; impossible targets fail without publishing oversized output.
Animated GIF, document and PDF output size targets are unsupported. Fast
lossless trimming uses nearby keyframes and cannot also resize or target a file
size. For quick conversion, right-click a supported file and choose **Shiftd >
format**, using **Show more options** on Windows 11 if needed. The desktop stays
closed, originals are preserved and existing outputs receive numbered names.
For visual video trimming, right-click a video and choose **Shiftd > Trim video**.
Preview the selected range with the timestamped seek bar, adjust its boundaries
with the mouse or keyboard, and use undo, redo or reset as needed. Preview volume
and mute do not change the saved audio. Save clip lets you choose a name and
folder, shows progress and supports cancellation. Copy file or drag the saved
clip into compatible apps; destination support varies. Originals are preserved
unless you explicitly choose removal.

Notifications are enabled on fresh installs and can be disabled in Shiftd's
Settings; upgrades preserve that choice. Uninstall through **Windows Settings >
Apps > Installed apps > Shiftd**.

The installer is downloaded only when requested, keeping the TechLoungeTweaks
ZIP small. The existing [TechLoungeTweaks download link](https://github.com/RaheemC4/tech-tips/releases/latest/download/TechLoungeTweaks.zip)
is unchanged. Shiftd uses a [separate pinned release](https://github.com/RaheemC4/tech-tips/releases/tag/shiftd-1.0.0-20261011-r2),
so future toolbox updates do not remove its installer. That release also provides
the matching source in nine archive parts and their checksums; source is optional
for installation. Keep all parts together and open `.001` with 7-Zip to extract.
Included dependencies retain their licence notices.

Shiftd replaces the ConvtPersonal card in this toolbox. Updating TechLoungeTweaks
does not automatically uninstall an existing ConvtPersonal installation.

The **Discord** card also installs the current unmodified OpenAsar nightly from
its official GitHub release. It finds the highest numeric `app-*` version under
`%LOCALAPPDATA%\Discord`, verifies the asset against the SHA-256 digest supplied
by GitHub, keeps Discord's stock `app.asar.backup`, and atomically replaces the
latest version's `resources\app.asar`. Running the card again repairs OpenAsar
if a later Discord update replaces it.

Before Discord restarts, the app merges these OpenAsar choices into
`%APPDATA%\discord\settings.json`: Performance focus, No Track on, Disable
Typing on, Splash Theming on, Quickstart on and Multi Instance off. Existing
Discord and unrelated OpenAsar settings are retained. The setup-complete flag
is written too, so OpenAsar does not show its first-launch configuration window.
OpenAsar is a third-party Discord modification and Discord updates can replace
it.

If the Windows Package Manager has been stripped out - debloated images
usually remove it - the page says so and falls back to direct downloads.

**Microsoft Store & Xbox apps** sit at the top of the same page: one button
removes them, another restores them by re-registering the copy Windows keeps
on disk. If the packages were only uninstalled, the app re-registers them from the copy
Windows keeps on disk. If that copy is gone, it pulls the Store and Xbox app
straight from Microsoft through winget. If even that fails (the Store framework
itself was stripped), a **Get from Microsoft** button opens the official Store
listing so there is always a way through.

---

## Themes

![Themes](themes.png)

**Settings → Accent colour** switches the whole app between blue,
blurple, purple, red, green and cyan. Everything follows - the icon, the score
ring, buttons and selections. Your choice is remembered
between launches.

![Purple theme](theme-purple.png)

The window is fully resizable, and drags at your monitor's refresh rate.
On a smaller screen, scroll the sidebar to reach the remaining tools.

---

## A note on BIOS tweaks

The BIOS page is **read-only by design**.

Dell, HP and Lenovo publish supported WMI interfaces for changing firmware
settings from Windows, and the app will use them where it finds one.
Consumer boards (ASUS, MSI, Gigabyte, ASRock) publish nothing equivalent -
the only route in is writing firmware NVRAM through an undocumented driver,
and a bad write bricks the board with no way back.

Change those settings in the firmware itself at POST.

---

## How do I undo a change?

Start with **Overview → Undo changes**. Choose **Undo** beside a setting to restore its saved value. Some settings keep their previous value after you close the dashboard. Others can only be restored during the same session.

- **Several tweaks at once**. Use **Undo session** or **Presets → Restore session changes** before closing the dashboard. **Windows Defaults** switches tweaks off and can differ from your original setup.
- **An entire category**. Use **Revert category** on the Tweaks page.
- **Removed apps and Start pins**. Reinstall the apps you want and pin them again manually. For Microsoft Store and Xbox apps, try the restore option in **Apps** if Windows still has the necessary files.
- **NVIDIA Control Centre**. Choose the same target and review **Undo last edit** or **History**. Video changes have a separate undo.
- **Drivers**. Expand the installed device under **Drivers** and look for **Roll back**. Windows needs a previous driver to return to.
- **Compression**. Open **Disk cleanup → Compression**. Undoing compression requires free space.
- **Boot Optimizer**. Choose **Undo** to use the rollback file.

**Activity** lists earlier results. To see what needs attention today, use **PC status**. Windows System Restore can help recover system settings and drivers. Keep a separate backup of personal files. Deleted cleanup files cannot be recovered through Undo.

---

## Something not working?

`%LOCALAPPDATA%\TechLoungeTweaks\Logs\TL-api.log` records what the app did, in plain text.
For help, include the action you tried, the message you saw and the relevant lines from the log. Remove personal details, including account names and file paths, before sharing.

---

## Preparing updates for personal PCs

In the source checkout, run **PREPARE-RELEASE.bat** to run checks, regenerate
screenshots and rebuild `TechLoungeTweaks/TechLoungeTweaks.zip`. Copy this ZIP
to your other PCs and extract the entire folder before opening the executable.

**PUSH-TO-GITHUB.bat** verifies and reuses an unchanged prepared release, or runs
the full preparation above if release files changed. It then commits and pushes the
source, README and screenshots and uploads the app ZIP to GitHub Releases. It uses the current
`RELEASE-NOTES.md` for the commit description and stops if any step fails.
It remains a single-step workflow: running PREPARE separately is optional.
ZIP replacement retries temporary Windows locks and uses a backup-and-rename
fallback for cloud-managed files. If access remains blocked, the old ZIP and
new temporary ZIP are retained and the script explains how to retry.
Both batch windows use cyan text. After a successful push, repository and direct
download links are shown, with R and D shortcuts to open them in your browser.

README wording is reviewed alongside app changes; the scripts synchronise the
reviewed copy and check its source fingerprint. They do not invent documentation
from code. See `HOW-TO-UPLOAD.txt` for setup and the developer review command.

Screenshots use sample system data to demonstrate the interface.

## Credits

The personal build bundles unmodified [Microsoft Activation Scripts 3.12](https://github.com/massgravel/Microsoft-Activation-Scripts)
interactive menu, HWID and Change Windows Edition scripts. Their GPL-3.0 licence and pinned source
reference are included in `_internal/vendor/mas/` beside the script source.
The native edition adapter follows the MAS edition-change approach while limiting
the chooser to targets reported by Windows DISM.

The personal build also bundles unmodified Win11Debloat source at commit
`32024662f3c602442e7af82bbf52c89143b31aeb`. Its MIT licence, source reference and
integrity manifest are in `_internal/vendor/win11debloat/`. The app's adapter
selects explicit options; clock seconds is implemented locally.

Built for The Tech Lounge Discord community. Tweaks are drawn from the
server's tech-tips archive plus documented Windows settings.

Bundles [NVIDIA Profile Inspector Revamped](https://github.com/xHybred/NVIDIAProfileInspectorRevamped)
by xHybred as an optional advanced editor.

The Install Apps page installs vendor software from each vendor's own servers, or
through the Windows Package Manager. The official DLSS, BCU and NVPI bundles retain
their licences and upstream references. The two user-supplied personal tools are
separate modified builds, as described under Included tools above.

The Discord installer downloads unmodified [OpenAsar](https://github.com/GooseMod/OpenAsar)
on demand from its official nightly release. OpenAsar is licensed under AGPL-3.0
and is not bundled with TechLoungeTweaks.

Use at your own risk - read what a tweak does before applying it.

### Graphics memory reporting

System Information reads dedicated VRAM through DXGI instead of the old 32-bit WMI field that could show 4 GB on larger cards. It matches the adapter identity, supports different capacities of the same GPU model, and shows N/A if no unambiguous reading is available. Driver-reported dedicated memory can be slightly below advertised capacity; shared system memory is not counted.


Hosted tool windows defer native layout updates until Windows layout callbacks return, keeping resizing and maximize/restore handling out of re-entrant callbacks.


Restart and apply posts shutdown to the native Windows UI thread after the updater helper starts. The update dialog stops polling during this handoff; active tools and jobs must still be closed first.


Updates stage the complete replacement beside the installed folder before swapping directories. Open the regular TechLoungeTweaks folder after updating; folders named TechLoungeTweaks.previous-* are retained backups, not the current installation.

### Performance and installer reliability

The Overview hardware summary and System Information reuse the same section cache.
**Refresh** in System info clears it so explicit refreshes still collect new values.
A read-only comparison on the development PC reduced the startup hardware-read
sequence from 31 PowerShell queries to 11, with the same summary. This measures
the hardware stage, not total application launch time.

Simultaneous app installs use separate temporary download folders and clean up
only their own files. Direct installers discard unused console output so a
verbose installer cannot stall on a full, unread output pipe. See the
[code review and validation notes](code-review-2026-10-09.md).


### Installer build prerequisite

The release workflow compiles the tray with Windows .NET Framework and requires
NSIS 3.x. Set `MAKENSIS` to its compiler, put it on PATH, or keep it under
`%LOCALAPPDATA%\TechLoungeBuildTools\nsis`. The personal build cache is not published.

The tray’s **Speed** tab shows download, upload, latency and the bufferbloat grade. The live graphs use up to 48 recent readings for each direction. The tray remembers the final readings and time, along with the Speedtest.net server or a fallback notice when applicable. Missing or zero speeds show as **Unavailable** when the test finishes.

![Tray connection results with synthetic preview data](tray-connection.png)

Readings appear as the test runs. **Waiting** marks the next stage and **Testing** marks the current one. You can go back and reopen Speed test to see the same readings. **Test again** starts with empty graphs.

With **Built-in** selected, the tray and dashboard compare connection times to six public Clouvider LibreSpeed servers. They test short transfers with up to three nearby candidates and Cloudflare, then choose the fastest responding download and upload routes separately. Each phase shows its own server. You can also point to each speed on the dashboard to see the server name.

The main test uses eight download streams and six upload streams. The test excludes the short comparison transfers and connection warm-up from the final speeds. If a server fails, the app can switch to another candidate and restart measurement for that direction. OVHcloud is the last download fallback. An incomplete test leaves your last complete result in place. Other tests may use different servers or routes and report different speeds.

![Tray connection test with an independently completed latency field, synthetic data](tray-connection-partial.png)
![Tray restore-point result with synthetic data](tray-restore.png)

A short progress message explains what the tray is doing. A moving line appears during scans and restore point creation. If a download reports its percentage, the line shows that fraction. The tray respects the Windows animation setting and stops the animations when hidden.

The built-in test uses one time-weighted byte-rate estimate during testing and at completion, excluding connection warm-up. Parallel connections scale up on fast links. Download requests prevent caching. Upload progress counts blocks as they are sent. With Speedtest.net selected, the app converts Ookla’s reported transfer rates to Mbps. Both tests use the same bufferbloat grading scale when idle and loaded latency are available. Reduced motion skips number interpolation.

Live number movement uses a slower critically damped follow that preserves velocity between samples. Latency updates while idle samples are collected, then stays on the completed idle ping throughout download and upload. Loaded latency is measured separately for bufferbloat and never replaces the tray latency card. Final speed updates use the same smooth number movement as live samples.
