## Tray Home

- Home now shows the automatic NVIDIA driver check on supported desktop GeForce cards. You can see when an update is available without opening Drivers or keeping a notification around.
- Pressing the active tab again keeps the current animation running. The four Home indicators move more smoothly, ease into and out of busy states and resume where they left off when you return. They pause off Home and respect **Reduce motion**.

## Drivers for all devices

- Search the drivers already on your PC, even offline. Group devices by category and expand a row for the driver file, version and date.
- Select **Check for updates** to search Windows Update. The check runs on demand and can be cancelled. Switch pages and come back to see the result.
- Review one eligible driver at a time. **Download and install** rechecks the offer and device before making changes. Windows may request input. You choose when to restart.
- Graphics checks, NVIDIA alerts and vendor downloads stay separate. **Driver tools** includes Device Manager, Windows Update, update history and the optional IObit backup. The built-in scan never starts IObit.

## OpenMouse Desktop and floating dialogs

- Choose **OpenMouse Desktop** in **More tools → Extra tools** or **Updates**. The native app opens inside Tech Lounge with no separate setup or browser step. This build includes version 1.8.0 and checks its executable before launch.
- The app and tray now check the official OpenMouse GitHub releases and update the integrated copy quietly. Open sessions can finish first. If a download or verification fails, the existing version stays in place.
- Tool dialogs now follow the floating window, including nested prompts and separate settings windows. Hiding the tool also hides dialogs that arrive later. Open the tool again to pick up where you left off.
- Finish an open confirmation before closing the tool. Fixed-size dialogs keep their buttons accessible on smaller screens. Independent applications keep their own windows.

## Orbit Alpine tray

- The [70-second video tour](https://github.com/RaheemC4/tech-tips#readme) shows automatic GPU checks on Home and the new Drivers walkthrough at **0:45**. The README also links to a 4K copy.
- Home now shows four read-only summaries beneath the power plan. The animated icons pause when you leave Home and honour Reduce motion. **Space to free** includes every category. Cleanup confirms only the files you select.
- Use **… → Updates** to check the app version and follow progress without opening the dashboard. The menu hides actions already on screen.
- Switch between Home, Cleanup, Speed, Restore and Drivers from the bottom of the tray. Your scan, speed test or driver download continues when you switch tools.
- The mountain header shows the last verified tweak count on Home. Richer buttons, selected tabs and checkmarks follow your accent colour. The tray includes Inter and needs no system font installation.
- Cleanup updates the selected size as you tick categories. Empty categories start folded. Review the selection before deleting files.
- Choose **Start test** or **Create point** when you are ready. Opening a tab alone does not start a speed test or create a restore point.

## A more compact tray

- Quick actions and its right-click menu now use aligned icons, lighter controls and a smaller layout. The footer stays visible when you open the tray on a monitor with different scaling.
- **Open app** centres the dashboard on the display under your pointer, including when your monitors use different scales.
- Rechecking GPU drivers keeps the previous readings visible. The refresh arrows turn while the check runs.
- Disk cleanup lines up file sizes in a single list. Speed test draws live graphs. Progress messages name the current action, and downloads show a percentage when available.

## Open GPU drivers from a notification

- Click the text of a driver alert to open **GPU drivers** directly, even during a driver check. Only **Download now** on a real update starts a download.
- The optional notification preview opens the same panel and leaves real driver alerts alone.

## Quieter app updates and NVIDIA driver alerts

- The tray retries interrupted app updates automatically. A busy action can finish first, and the desktop app can wake the tray as soon as it verifies an update. Open desktop windows keep working during the install.
- Supported desktop GeForce cards get one Windows notification per newer Game Ready release. The tray checks at startup and about once a minute while online. Alerts respect Windows notification settings and clear when the installed driver catches up.
- Choose **Download now** in the notification to download and verify the driver, unpack it and open NVIDIA setup. You still choose whether to install.

## Faster Overview, tray and Disk cleanup

- Overview shows fresh PC details sooner. Windows hardware queries share results with System info, and slow replies stay on the right tab.
- The tray reads available power plans directly from Windows. Changing plans still uses the existing verification step.
- Disk cleanup starts a smaller worker and uses a read-only Rust scanner for folder totals. The Python scanner handles filters, app exclusions and unsupported folders. The Recycle Bin estimate now uses the current user's Windows bin.
- Tweak categories reuse their controls between visits. Network and USB status checks make fewer trips through PowerShell.

## Tray, search and live feedback

- Opening quick actions dismisses the hidden icons panel first. The header now shows the app name and tweak count without a separate information page. The right-click menu matches the companion. **Exit companion** closes the desktop app and its floating tools too, respecting save prompts.
- The bell opens a redesigned Updates panel. **Restart & apply** hands the update to the tray and closes the app automatically. Background installations stay quiet.
- Browse categories inside **Ctrl + K**, step back to the previous results and click outside a confirmation to cancel. Scrollbars follow the theme and app icons have smoother edges.
- Switching tools during a driver download keeps Quick actions responsive. Returning to **GPU drivers** shows the current stage.
- Speed test shows live measurements and a provisional grade in the desktop app.
- **Download & open installer** uses the Windows Downloads location, including redirected folders. NVIDIA downloads unpack automatically. The app verifies both the package and the installer, then opens NVIDIA setup for you to choose what to install.

## Overview, Tweaks and Disk cleanup

- Pin up to six switches to Overview. Find settings with Ctrl + K, move between tweak categories with a sliding selection and open specialist utilities from More tools.
- See the space you could free on Overview. Disk cleanup shares the scan, shows progress while it runs and offers a retry if it fails.
- Keep the Recommended check mark when all ten recommended switches are on, even with extras. When only one is missing, the checklist names it.
- Open the tray and move through its menus with a steady frame and footer. Power plan updates now refresh the selector in place.

## Moonlit redesign

- Review Recommended in a short checklist. Expand any group to choose individual settings. Skipped items keep their existing values, and Recommended leaves Windows Update unchanged.
- Follow progress as settings are verified. The score moves the moon, and Recommended stays marked as applied when extra tweaks are on.
- Switch tweaks quickly. The latest choice wins while Windows finishes earlier work.
- Open the redesigned tray for one-line power selection, coloured shortcuts and the last verified tweak count. Page changes can reverse mid-motion and respect reduced motion.
- Setup and removal share the new artwork. Current installations update quietly through the standard-user tray while the desktop app stays open. Legacy installations need the current setup once.

## Earlier releases

- Smooth the tray outline by painting the rounded stroke inside the native window clip. Scale its inset and corner radius with display DPI so the clip preserves antialias coverage.

- Refine the tray companion with a 380 × 366 logical-pixel home panel, compact result pages, squared controls and a subtle frame. Use a stationary 110 ms entrance fade and short page transitions without bounce. Start refreshing power plans before opening the popup, use one activation on launch and keep keyboard focus inside the popup while rebuilding a page. Preserve reduced motion, the anchored footer and a scroll-free cleanup list.

- Fix an incorrect download-server fallback: partial bytes from an IncompleteRead response now count toward both the throughput total and the per-response received-byte check. A shortened but nonempty response no longer falsely triggers an empty-response error and moves the whole test to OVHcloud. Add a regression that verifies exact byte totals and continued use of the working server.

- Remove speed-dependent startup stream restrictions: start all eight download streams and six upload streams immediately, with no application bandwidth cap. Begin warm-up at the first transferred bytes, exclude connection/fallback waiting time from the average, and sample loaded latency once measurement is ready. Add delayed 1,600 Mbps transfer and immediate-stream regressions; retain actual-byte live/final averages without selecting an old peak. Keep the packaged TLS check independent of speed-test node availability by reading bounded official repository metadata with certificate verification enabled.

- Fix installed HTTPS failures by packaging the TLS policy resource required by the build runtime. Preserve certificate and hostname verification. Release preparation now requires actual HTTPS bytes from the frozen worker through its restricted named pipe, in addition to power-plan checks. Retain the current upload-error and incomplete-test grading fixes.

- Show live per-tweak progress for category, Recommended and Apply All actions. Update switches after verified readback rather than waiting for the whole batch. Recheck only selected targets, retain unrelated states, reject stale progress messages, and release completed individual requests so later scans can refresh them. Failed changes remain visible and are not presented as applied.

- Fix stalled connection tests: fail over from the selected download server to Cloudflare and OVHcloud on network errors or empty responses, with bounded request timeouts. Keep shared fallback changes moving forward across concurrent streams. Show Testing instead of a live zero before traffic arrives, retain measured directions when another fails, and withhold bufferbloat grades for stalled or incomplete tests. Add timeout fallback, incomplete-grade and native pending-speed regressions.

- Add automatic app and supported tool updates on startup and every 15 minutes, without confirmation prompts. Start the existing tray about 30 seconds after sign-in. Keep the app responsive while checks and downloads run.
- Add Update all to the update panel. Process verified tool updates before staging the app; continue other updates when one publisher fails, retain cancellation, defer running tools and retry offline publishers later. Driver Booster and TreeSize remain tied to complete reviewed app releases.
- Restart the full app automatically when idle after startup work completes. Gate the handoff against active bridge calls, system jobs, setup processes and open tools. Verify installed-app identity and GitHub asset checksums, wait for the old process, run the per-user installer silently and reopen the installed app. Keep the existing portable handoff working.
- Serialise inventory writes across app and tray updater processes, refresh persistent records before commits, and report unavailable publishers accurately. Add batch, cancellation, idle, cross-process locking, inventory merge and marker-only installed-app handoff tests, including modified-installer rejection. No real app update or Windows activation is performed by these tests.

- Redesign the tray as a compact 380 × 430 logical-pixel home menu with flat navy surfaces, slim icon rows and restrained borders. Remove the gradient and idle filler copy. Retain theme accents, keyboard focus, reduced motion and the fixed Open app footer. Show every cleanup option and detected GPU together without scrollbars or pagination. Size each page to its content, retain the anchored footer, and match the main app’s typography.
- Show GPU drivers as amber Out of date, green Up to date, or neutral Couldn’t verify. Offer Download update for verified official vendor URLs and a vendor support page otherwise. Opening a link does not install a driver.
- Enable per-monitor DPI awareness before the full app creates UI, reload native system hand cursors in tray controls, refresh dropdown fonts at opening, and rebuild tray layout on DPI changes. Fit the main window to the monitor work area, allow a smaller minimum, and forward WebView edge/corner dragging to Windows native resizing.
- Add regression checks for tray geometry at 100%, 150%, 200% and 250%, footer bounds, wrapped GPU names, driver colour states, update-button presence and official vendor URL validation. Simulated DPI messages do not replace physical mixed-monitor testing.

- Skip unused BCU ARM64 resources before hashing and copying the x64 package, avoiding cloud-file hydration stalls during release preparation. Preserve the x64 tool and source resources.

- Add HatchZip to Install Apps > File tools with a local theme-coloured archive icon. Resolve the latest stable Windows desktop installer on each install and verify its size and SHA-256 before launch. Explain that extraction consumes the source archive.

- Fix intermittent restore failures after rapidly minimising and maximising the main window. Apply native state changes directly on the owning UI thread and repeat the native regression sequence five times, retaining work-area and original-bounds checks. Wait for completed layout and retain the initial monitor in the fixture so transitional geometry and pointer movement do not cause false failures.

- Install an on-demand native OpenAsar repair launcher with stable Discord. Keep a verified local cache, preserve original archives and route existing Discord shortcuts through the launcher with Discord's taskbar identity. Restore OpenAsar on a full quit/reopen after updates, then exit; add no startup item, task, service or watcher. Fail open to normal Discord startup if repair is blocked. Reinstalling through Install Apps reconnects the integration; external reinstalls and Discord's internal restart/auto-start can bypass it. Add native update, reinstall, file-lock, corrupt-cache, argument forwarding and shortcut checks, plus installer integration tests.

- Refresh the feature-tour video to the approved 59-second 4K/60 fps version, with a logo-first opening, quieter music/effects and updated app/tray visuals. Add a linked preview image to the README.

- Keep tray latency on idle ping. Unify live/final throughput estimates after warm-up, scale parallel streams on fast links, prevent download caching and count upload blocks while sending. Smooth completed speed readings as well as live updates. Investigated current Speedtest.net/Fast.com browser assets with REA; retain the app's public test endpoints.

- Make Updates toggle on repeat clicks with reversible entrance/exit motion. Apply matching motion to theme and confirmation panels, respect reduced motion, centre SVG control icons and align tweak-card footers.

- Slow live number movement with continuous damped tracking, retaining velocity across samples. Show measured live idle/loaded latency with explicit phase labels while keeping the final idle baseline separate. Give loading indicators a constant-length clockwise arc and a calmer rotation speed.

- Show live measured download/upload speeds in existing tray cards with smooth number transitions, and a provisional bufferbloat grade during load. Preserve independently completed results, exact final calculations, reduced motion and responsive navigation.

- Restart the loading indicator after batched native page redraws restore visibility without a managed visibility event. Verify actual screen pixels change after navigating from Home into a running action, alongside timer shutdown and reduced-motion behaviour.

- Improve gigabit download measurement with nearest-reachable Clouvider LibreSpeed node selection, large test responses and buffered reads. Display the selected city beside Mbps; retain rate-limit fallback and independent phase results.

- Remove the duplicated large action icon while tray jobs run. Keep one heading icon and show a smooth, reduced-motion-aware loading indicator beside progress below it; retain distinct completion/warning symbols.

- Carry drawn theme icons, larger type and status colours through all tray pages, with icon tiles on Home and matching cleanup/driver/restore/settings headings. Scale fonts with each popup monitor.
- Keep all four connection metric cards visible during testing. Apply phase results and progress in place, retain navigation and completed readings, clear old results on retry and keep the stationary footer.
- Fix silent zero download readings caused by Cloudflare HTTP 429 responses. Reduce download streams, read arriving bytes incrementally and switch shared streams to OVHcloud's HTTPS test file on rate limiting, with retry backoff and explicit unavailable errors.

- Revamp tray connection results with four metric cards, drawn icons, large speed/latency values and coloured bufferbloat grades. Label unavailable/zero throughput honestly, retain retry/background navigation, enlarge shared tray typography and use explicit Segoe UI Variable Semibold faces. Preserve fixed footer geometry.

- Keep tray popup height and footer position fixed across all pages. Preserve spring content navigation and opening/closing motion while removing the native height-change path implicated in repeated blue footer drawings. Check geometry throughout complete rapid-navigation transitions.

- Fix the one-frame repeated footer strips visible during animated tray resizing. Disable Win32 saved-client pixel copying for popup resizing and moving footer/page controls; verify final native resize flags alongside pixel and rapid-navigation checks.

Installed edition and native tray companion.

- Keep tray header/footer native controls alive across menu changes. Replace cached child-window composition with complete buffered animation-frame repainting. Verify native footer and page pixels during rapid navigation, hidden-to-visible cleanup, late results and theme changes to catch duplicate/stale drawings.

- Give tray Disk Cleanup a single footer layout through scanning, results and page animation. Keep both buttons equal and separated from the list, clear the moving footer backdrop, disable empty/pending cleanup, and distinguish Clean selected from Open app.

- Enlarge the Home score ring and centre its value and caption. Remove negative numeral spacing so score digits do not collide, while retaining the dashboard fit.

- Remove the Previous version button from Updates. Retain stored versions and existing update recovery safeguards.

- Fit all ten NVIDIA comparison rows and all four Networking tweak cards at 1280 x 800 and the 150% desktop viewport, retaining descriptions, grades, help and actions.
- Compact the Updates panel with inline version labels and a wider layout. Show all five tools, app versions, download progress/cancellation and restart-ready controls without scrolling at desktop sizes.

- Fit the full Home dashboard at 1280 x 800 and the 150% desktop viewport, including all five Quick Actions. Remove the repeated intro heading, move Create a restore point to Quick Actions, use three hardware columns on wider windows, and tighten category/setup spacing. Preserve normal scrolling in smaller windows.

- Compact the Home score/hardware summary, setup controls and category cards.
- Fix clipped sidebar keyboard focus, keyboard theme selection and main switches. Add focusable help and confirmation focus containment, Escape dismissal and return to the opener.
- Add the bufferbloat grading legend using the test's added-latency thresholds. Replace the unrelated latency-ratio bar with a qualitative grade meter, fully filled for A+.

- Reduce full-app scrolling with grouped compact cleanup rows, tighter NVIDIA setting comparisons, and a responsive multi-column connection summary. Preserve descriptions, warnings and readable type.
- Show cleanup activity immediately beside Clean Up, keep the summary visible while scrolling, prevent duplicate cleanup calls and retain completion/error feedback. Leaving the page never navigates back automatically.
- Keep Home always visible under General without a dropdown control.

- Animate tray page navigation and Back with a restrained 300 ms spring, continuous rapid reversal and an animated cleanup viewport height. Keep controls interactive and respect reduced motion.
- Batch native redraws when rebuilding tray pages to prevent intermediate empty frames and click-time flicker. Background progress keeps updating in place.

- Remove the tray Updates page and permanent button. Show a compact indicator only for a verified newer app release, opening update details in the full app. Keep automatic installation deferred while the full app is open.
- Restyle GPU driver results as separate cards with stronger typography, installed versions and green Current/Unknown badges. Keep unknown explicitly labelled, with amber for available updates.
- Replace the flower-like settings font glyph with a crisp drawn cog icon.
- Apply real bold font styles to tray headings and actions for a clearer hierarchy. Shorten secondary-page navigation to Back to avoid repeating Quick actions.

- Keep tray navigation responsive during connection testing by updating progress text in place, ignoring repeated phase labels and avoiding rebuilds of unrelated pages. Reopening a running test reuses its job.
- Let shared disk cleanup retry read-only files while skipping locked/protected files, using an exclusive file handle without changing attributes, and retaining app-folder/junction exclusions.

- Keep power-plan selection on Quick actions instead of opening a success screen. Update the dropdown label and active-option checkmark from Windows' verified result, prevent overlapping switches and show failures inline.

- Match the tray to the app's Segoe UI Variable Text typography with semibold weights and an older-Windows fallback.
- Reduce tray scrolling with compact single-line cleanup rows, right-aligned sizes, a taller cleanup viewport within the monitor work area, and a fixed Clean selected footer action.
- Size short result text to its actual content so Review cleanup is visible without scrolling.

- Restyle tray and power-plan menus with rounded theme-tinted surfaces, soft selection states, crisp text and DPI-aware padding. Add line icons and a separated exit action to the tray menu.
- Polish secondary tray screens with rounded cleanup rows, themed checkboxes, two-line size labels, a slim scrollbar and keyboard focus scrolling. Reset scroll position when rendering a page and expand long result messages to prevent clipping.

- Use encoding-safe loading punctuation across restore points, NVIDIA profiles, driver checks, updates and other progress labels.

- Reveal the native window only after Home is populated and painted, eliminating the brief centred loading-logo flash.
- Show a recent local hardware summary on reopening, refresh it live, and run hardware loading alongside tweak detection. Retain the last completed tweak results and score on reopening, identify them as refreshing, and replace them with a live scan.

- Add a gentle spring entrance and smooth fade-down dismissal to the tray popup, with interruption-safe reopening, native DPI rendering and reduced-motion support.
- Avoid tray-opening flashes by updating the active icon before activation, reusing unchanged icons and compositing child-control refreshes.
- Make the power-plan selector close its open dropdown without reopening on the same dismissal click.
- Dispatch minimise/maximise/restore directly through Windows' native compositor while preserving the custom title bar and taskbar work area. Remove the artificial pre-minimise wait.
- Fade the complete app window on accepted closure, preserving tool/save checks and removing the old 100 ms shutdown delay.

- Render the companion at native monitor DPI, with a compact 380 x 510 logical-pixel layout, clearer title/detail typography and quieter rounded surfaces.
- Match the app's saved theme in the popup, power menu, tray menu and active icon. Keep the tinted visual finish when Windows transparency is disabled without changing the setting or capturing the desktop.
- Scale tray and power-menu typography, padding and row height for 150% displays.
- Animate sidebar category expansion and collapse over 260 ms, preserving smooth interruption, keyboard focus and reduced-motion behaviour.

- Fix duplicated labels and stale blocks in the live tray popup by painting each button's complete backdrop in its foreground paint pass. Verify real on-screen rendering at 150% scaling.
- Carry the selected theme across the full frosted workspace, matching the sidebar instead of adding a separate grey surface. Theme menus and solid accessibility surfaces too.

- Hide the native startup window until WebView2 loads the styled launch page.
- Keep the loading screen until navigation and controls are populated, then reveal the workspace with a restrained spring settle. Respect reduced motion without adding a splash delay.

- Replace the visible setup wizard with a native frosted interface, theme matching, real stage text and animated extraction progress.
- Add smooth button feedback and minimise/close transitions, respecting reduced motion, without a browser runtime.
- Preserve silent automatic app updates and the existing download link. Verify installed launcher hashes before reporting success.
- Support cancellation before version commit and default delayed startup without an installer checkbox.

- Allow uninstalling or disabling startup when the scheduled startup task has already been removed.

- Replace the portable ZIP contents with an offline per-user setup EXE, retaining the same public ZIP URL.
- Add a native theme-matched quick-actions popup, on-demand backend workers and results retained across popup navigation.
- Add delayed sign-in startup, quiet idle-only installer updates and Windows uninstall registration.
- Keep every existing full-app feature and bundled tool.

Frosted workspace and connection tests that survive navigation.

- Tint the frosted backdrop with the primary theme accent, replacing the pale cyan sidebar wash with the score ring's deeper blue.

- Make the theme backdrop more visible through the frosted workspace and capture screenshots with transparency enabled.
- Add short workspace transitions to window controls, respecting reduced motion and preserving close/save checks.

- Preserve all six themes and existing functionality with a static accent backdrop and one frosted workspace layer.
- Use solid fallback surfaces for reduced transparency and increased contrast; avoid idle animation loops.
- Start the Overview connection test directly, hide the redundant run button while testing, and retain progress/results across tab navigation.
- Add regression coverage for navigating away, completing off-screen and returning without duplicate tests.
- Preserve the existing download URL.

Fix the downloaded app showing an older cached interface.

- Give the packaged interface a content-versioned address and explicit no-store responses.
- Preserve the existing local origin and saved theme without clearing the WebView profile.
- Test upgrades with identical extraction timestamps and verify asset paths remain inside the web folder.
- Release an earlier NVIDIA window-region fallback when startup subsequently succeeds with DWM cloaking.
- Keep the revamped design, all features and the existing latest-download URL.
- Keep one restore-point shortcut at the top of Overview and remove the duplicate from Quick Actions.
- Prune excluded build folders during release scans; allow an explicit existing distribution ZIP as the bundled-resource input when local source folders are unavailable.

Fix the three review findings and reduce scrolling.

- Capture original tweak values before mutation and restore session changes without resetting untouched tweaks.
- Preserve registry value types and absence; verify restoration of non-registry tweak settings.
- Report bulk failures and unknown read-back states accurately across category, Networking and dashboard flows.
- Restrict cleanup to server-owned category IDs and skip links/junctions.
- Add regression coverage for custom values, partial failures, retry, mixed states and cleanup boundaries.
- Collapse navigation groups and compact headers/cards while retaining every tab, description and warning.
- Refresh screenshots, README and the 23-tab feature video.
- Preserve the existing latest-download URL.

Redesign the Tech Lounge Tweaks workspace while retaining all features.

- Retain all 23 sidebar tabs, the score ring and six accent themes.
- Add an inset workspace, redesigned overview, hardware tiles and grouped setup controls.
- Introduce quieter charcoal surfaces, clearer secondary text and more consistent controls.
- Remove continuous backdrop movement and cursor-following highlights.
- Add native keyboard navigation, accessible individual tweak switches and visible focus.
- Honour reduced-motion and Windows forced-colour preferences.
- Preserve compact app categories at the minimum supported window size.
- Refresh screenshots with isolated demonstration data.
- Include an 83-second practical video covering all 23 tabs.
- Fix a floating-tool movement race and add a regression test.
- Give asynchronous native movement checks a bounded outcome-based wait.

Make Install Apps icons consistently monochrome across all six themes.

- Use inline SVG shapes with the selected theme accent for every brand.
- Remove fixed Shiftd colours and replaced full-colour PNG assets.
- Verify live theme changes across every category and refresh screenshots.

Clean up Install Apps with compact category navigation and offline app icons.

- Keep each catalogue category on one screen at the supported window sizes.
- Preserve installation jobs across category changes and keep Store/Xbox in File tools.
- Refresh screenshots and check category layouts with and without winget.

Update Shiftd to the latest 11 October 2026 build (version 1.0.0).

- Pin the new installer and matching source archives to a separate revision release.
- Refresh installer size and SHA-256 verification.
- Document visual video trimming, preview controls, undo/redo, saving, cancellation and sharing.
- Preserve the existing TechLoungeTweaks download URL and prior pinned installers.

Replace the ConvtPersonal Apps card with Shiftd 1.0.0.

- Offer the supplied Shiftd Windows x64 installer under Install Apps > File tools.
- Download setup from a separate pinned release, verify its exact size and
  SHA-256, and run its per-user silent installer. Keep the matching source
  archives available alongside setup, outside the toolbox ZIP.
- Describe desktop conversion, compression, image resizing, media trimming,
  Explorer conversion, notifications, repair and uninstall in the README.
- Regenerate screenshots, including visible Shiftd download progress, and
  update regression coverage to reject the retired ConvtPersonal card.
- Preserve releases/latest/download/TechLoungeTweaks.zip and the existing updater.
- Existing ConvtPersonal installations are not automatically uninstalled.

Optimise hardware reads and repair concurrent installer handling after code review.

- Reuse the System Information section cache for the Home hardware summary.
  A read-only comparison retained the exact summary while reducing the startup
  hardware sequence from 31 PowerShell queries to 11 (12.56 s to 4.36 s on
  this development PC; not a total-launch benchmark).
- Give each installer job a separate temporary directory. Completion or failure
  cleans only that job's downloads and preserves other jobs and unrelated files.
- Discard unused direct-installer console output to prevent an unread-pipe stall.
- Add real concurrent-job, cleanup, refresh and verbose-process regressions.
- Document the Code Quality Trio review and validation limits.

Add ConvtPersonal to Install Apps; preserve the existing toolbox download URL.

- Add a File tools card for the personal ConvtPersonal 0.3.0 Windows x64 build.
- Download the standalone setup on demand from a pinned GitHub release, verify
  its exact size and SHA-256, then run its per-user silent installer.
- Include all six engines and Explorer integration through the existing setup;
  do not add the 351 MB installer to the toolbox ZIP.
- Refresh the Apps screenshots and document installation, repair and uninstall.
- Keep releases/latest/download/TechLoungeTweaks.zip unchanged.

Install and configure the latest OpenAsar nightly with Discord.

- Make the Discord card install Discord first, then find its highest numeric
  `%LOCALAPPDATA%\Discord\app-*` version and atomically replace that version's
  `resources\app.asar` with the current official OpenAsar nightly.
- Query the OpenAsar nightly release on GitHub each time, require its exact
  official `app.asar` asset URL, and verify the download against GitHub's
  SHA-256 digest and declared size before changing Discord.
- Keep Discord's original stock-sized `app.asar.backup` for recovery. Re-running
  the Discord card repairs OpenAsar after a Discord update replaces it.
- Preconfigure Performance focus, No Track, Disable Typing, Splash Theming and
  Quickstart on, with Multi Instance off. Preserve other Discord/OpenAsar
  settings and mark setup complete so the first-launch config window stays shut.
- Add numeric-version, settings-merge, digest-verification, post-install and
  atomic replacement regression tests. Refresh the Install Apps screenshot and
  documentation.

Fix Driver Booster and TreeSize window attachment.

- Clip duplicate custom window buttons while preserving tool menus. Keep these tools fitted to the host after custom movement or ownership resets.

Add personal Driver Booster and TreeSize integrations; tidy and compress the distribution.

- Verify TreeSize's About window as Professional 9.8.0.2301. Driver Booster is confirmed displaying 13.5 Pro with bundled executable 13.5.1.400.
- Let native smoke checks wait up to two seconds for asynchronous startup suppression and splash-region restoration instead of relying on short fixed delays.

- Preserve Driver Booster's supplied default settings: manual product updates, no automatic scans or driver downloads, and exit on close. Retain unrelated existing preferences and save a first backup. Verify the exact bundled executable hash and reject other running copies so an installed Free version cannot intercept Open.
- Add the supplied Driver Booster 13.5.1.400 and TreeSize Professional 9.8.0.2301 application folders to Extra Tools with host-owned floating windows, movement, hiding and reopening. Preserve their custom headers. Keep these versions separate from official managed updates.
- Exclude the repack launchers, registry-import wrappers, website shortcuts and encrypted thanks4dl.rar archive. The supplied main executables are modified and have invalid publisher signatures; window testing does not establish their safety.
- Move logs to LocalAppData/TechLoungeTweaks/Logs. Keep only TechLoungeTweaks.exe visible beside hidden runtime and resources folders, with hidden attributes stored in the ZIP and restored at startup.
- Use maximum Explorer-compatible ZIP Deflate compression. Keep required app components and help files.

Prevent nested update folders.

- Prepare replacement contents in a separate staging directory and use exact directory renames to install it. Keep the previous installation for rollback.
- Verify the actual PowerShell helper with disposable folders and a marker-only executable: replacement launches at the intended root and the previous installation remains intact.

Fix Restart and apply shutdown handoff.

- Post the native close on the WinForms UI thread instead of synchronously closing from a worker. Return close failures and stop starting update-status requests during shutdown.
- Exercise the Restart and apply API through a real WebView window in the native smoke test, with the disk-update operation mocked for safety.

Fix hosted-tool layout handling and retire the Nuitka experiment.

- Defer window fitting until native layout notifications return, avoiding re-entrant resizing during maximize/restore and scaling changes. Extend native smoke coverage with repeated NVPI maximize/restore and resize cycles.
- Remove Nuitka download links, candidate build/publish scripts and distributable. The two GitHub test releases and tags are removed; the main repository remains.
- Include the dedicated VRAM reporting fix in the standard package.

Fix dedicated VRAM reporting for graphics cards above 4 GB.

- Replace truncated WMI AdapterRAM with DXGI dedicated memory and PCI adapter matching. Preserve 8 GB and 16 GB variants without guessing from the model name, and report N/A if unavailable or ambiguous.

Show only the Nuitka launcher in Explorer by default.

- Mark _internal and resources as hidden support folders in the portable package and explicit ZIP directory entries. Windows Explorer extraction preserves these attributes.
- Restore only those folder attributes on launch if another extractor drops them, without changing Explorer settings or blocking startup when the folder is read-only.
- Preserve hidden support files during app replacement. Keep antivirus scanning unchanged; this presentation change does not resolve the reported bundled-component detections.

Smaller main x64 release and current test-download links.

- Apply the verified BCU architecture reduction to the main release: omit its separate ARM64 files while retaining the complete x64 runtime, official launcher, licences and all other offline tools.
- Add packaging identity metadata so existing main-release users can receive this smaller package through the updater.
- Keep the latest-download button on the main release and expose the cleaned, channel-isolated Nuitka prerelease separately in the README.

Cleaner, smaller Nuitka portable package.

- Put runtime DLLs, extension modules and the compiled backend inside _internal. A small Windows .NET Framework launcher remains at the top level beside _internal and resources.
- Preserve portable-root resolution for tool resources, NVIDIA files, cleanup exclusions and app replacement. Forward launcher arguments for diagnostics.
- Omit BCU's separate ARM64 payload from this Intel/AMD x64 package, retaining its official launcher, full x64 runtime, licences and other bundled tools. Do not remove required DLSS Swapper runtimes or make tools online-only.
- Combine this packaging change with the dedicated Nuitka update channel below.

Keep Nuitka app updates on Nuitka.

- Discover only explicitly marked Nuitka GitHub releases; never fall back to the standard update feed.
- Reject cross-channel metadata and packages at download staging, pending-update recovery and restart, including a final check in the replacement helper.
- Isolate the Nuitka update cache. Preserve official bundled-tool update sources.
- Generate channel metadata with the Nuitka ZIP and add a dedicated prerelease publisher which leaves the stable latest release unchanged.
- First-candidate users need one manual download to acquire the corrected updater. Fresh-Windows antivirus acceptance remains unverified.

Separate Nuitka packaging candidate.

- Add a reproducible Nuitka 4.2.1 standalone build of the existing interface and backend, with a dedicated ZIP and output folder. Keep the standard PyInstaller release and publishing workflow.
- Preserve the existing packaged resource and update layout through a dedicated entry point. End users do not install Python.
- Correct first-launch documentation: folder packaging is not a guarantee against quarantine; distinguish Windows reputation checks from antivirus detections.
- Add a read-only packaged runtime check and more diagnostic context for the intermittent floating-window foreground test. Full release preparation remains blocked when that desktop assertion fails.
- Fresh-Windows Defender acceptance remains unverified. No certificate purchase, review submission, security exclusion or protection change is part of this work.

Reliable publishing of an already-prepared release.

- The push script verifies and reuses an unchanged prepared release instead of rebuilding and repeating desktop focus tests on every upload. Changed or missing files still require full preparation; failed checks still stop publication.
- Supply the native close fixture's missing host-activation callback, matching the actual app's post-hide activation step. Retain the foreground, hidden-window and shutdown assertions.
- Verify both prepared-release reuse and rebuild/failure handling. No app window behaviour or NVPI settings changed.

NVPI startup presentation and feedback.

- Stage NVPI beneath a host-owned DWM-cloaked window while preparing its integrated frame, then transfer it to the main host. Use the previous region guard as fallback if staging is unavailable. Do not modify driver profiles or global graphics settings.
- Skip the extra fixed settling delay for staged NVPI windows. Show Opening… immediately and retain it until the tool is visible, preventing repeated launch clicks.
- Exercise region resets, resizing, uncloaking, temporary-owner cleanup and full host attachment in a separate-process native fixture. Preserve the working BCU close behaviour and verify its existing regression checks.
- Actual monitor flicker on the user's graphics hardware still requires live confirmation; native fixtures verify window presentation, not a display-driver response.
- Refresh README, screenshots and the personal ZIP.

NVPI launch encoding and BCU's exposed native close button.

- Read the actual bundled NVPI settings even when UTF-8 bytes declare UTF-16. Preserve settings and write a matching encoding. Regression checks use both the real bundled file and UTF-8/UTF-16 fixtures.
- Remove BCU's standard caption and system buttons entirely; reapply after publisher style changes and refit the body below the host controls. This addresses the red native X covering the themed X and bypassing the host close route.
- Limit late-title/location startup monitoring to NVPI, restoring the previous BCU/DLSS event range. Activate the host UI after hiding a closing tool.
- Preserve Windows' runtime minimized/maximized state when repairing publisher title-bar styles.
- Native fixtures restore BCU caption styles, verify their removal and body placement, and exercise slow close with a competing window. Publisher-specific live behaviour still needs confirmation.
- Keep Pause Windows Updates enabled by both dashboard apply presets. Refresh documentation, screenshots and the personal ZIP.

Verified update-pause presets, NVPI presentation and simpler Security status.

- Verify that Apply Recommended and Apply All enable Pause Windows Updates from an off state and return the live checked state as On. Browser checks verify the visible System switch and Applied badge after both dashboard actions, without changing this PC's registry.
- Match NVPI caption covers to its saved theme's original header colour, instead of a screenshot-derived grey. Normalize saved maximization, splash and backdrop settings before launch; catch late title and bounds changes during startup and stop forcing NVPI's DWM nonclient frame to reset.
- Native movement/closure checks pass. Elevated NVPI rendering and first-launch flashing still require live confirmation; automated fixtures do not establish publisher compatibility.
- Show **Not installed** when Windows Security app files are absent, including when a package registration remains. Keep underlying detection and removal behaviour unchanged.
- Refresh README, screenshots and the distribution package.

Tool close focus, NVPI corners and component-aware Defender removal.

- Transfer input from the active tool to the host before hiding it; hide without changing activation or owner z-order. Remove the timer that reopened a tool during slow shutdown. Test a separate-process delayed close with a competing window.
- Replace NVPI cross-process child caption covers with nonactivating owned windows, clipped to the tool's rounded outline and shell-panel exclusions. Normalize maximized startup styling while hidden.
- Distinguish Windows Security app files from residual provisioning records. Recommend file cleanup when Defender is absent; recommend the combined removal only when both apps are installed.
- Use an explicit Security-only worker mode so it cannot apply antivirus registry changes or remove SmartScreen, even if machine state changes after confirmation.
- Resolve package families from provisioned-only identities and check the DISM policy step before removal. Remove blind retries and exclude earlier AppX logon events from current-operation diagnostics.
- Refresh README and screenshot fixtures. System-removal execution remains mocked; actual removal and elevated publisher rendering require live verification.

Pause Windows Updates in both dashboard presets.

- Add a System toggle using Aetherinox's pause-date registry settings, with expiry 31 December 2051 and a current UTC start date.
- Include it in Apply All and Apply Recommended, with explicit dashboard copy, live registry checks and resume through toggle-off/Windows Defaults.
- Preserve service, active-hours, WSUS and driver policies. Bundle pinned source provenance and MIT licence.
- Test preset parity and pause/resume/partial registry states with fake registry storage; do not change this PC's update settings.

Tool input, host focus, NVPI caption covers and removal logs.

- Limit startup suppression to known tool windows and BCU splash surfaces. Do not suppress XAML input helpers or normal dialogs; release DLSS/NVPI guards after attachment.
- Return focus through the host WinForms UI thread when closing tools. Do not unminimize the host or activate it during shutdown.
- Replace NVPI's transparent caption cut-outs with solid client-area covers and remove the decorative drag line.
- Add Open log folder inside Log location; only opens the current job's folder.
- Correct the upstream Security-app script's stale/malformed package-family references and collect AppX deployment events. Windows refusal 0x80073CFA remains unverified until actual removal is tested on the affected machine.
- Add input-helper, focus-dispatch and log-folder regressions; fail the native smoke check on worker-thread exceptions. Refresh docs/screenshots and distribution.

BCU startup/close handling and compact Defender state panel.

- Keep the separate startup splash suppressed after attaching the main tool, including publisher region resets. Reapply main-window clipping when the publisher replaces it.
- Hide tools before requesting close and returning host focus; restore a still-running tool if closure is vetoed.
- Place Defender status beside removal choices, with expandable log paths and no scrolling at tested desktop viewport sizes.
- Retry remaining Windows Security provisioning once after the original installed-package removal stage, retaining HRESULT and DISM diagnostics on refusal. Actual removal remains unverified on the user's machine.
- Added native splash and viewport regressions. Refreshed README and screenshot fixtures.

Corrected tool movement classification and Defender removal sequencing.

- Programmatic tool movement and shutdown no longer move the host. Close teardown is excluded from movement handling, with focus returned after closure.
- NVPI filters out helper windows, waits for stable main-window bounds and normalizes saved maximized state. Placement uses per-monitor native coordinates.
- Defender now executes the unchanged upstream Security-app script and registry files with regedit /s, continuing the publisher's sequence when AppX reports errors. Full errors and warnings are retained.
- Added live antivirus, Security-app, remaining-folder and loaded-component status with a suggested next step for full removal. Unavailable checks remain Unknown.
- Added regressions for programmatic movement, original-script failure handling and state-based guidance. No actual removal was executed during validation.

Integrated tool-window fixes and in-app Defender removal.

- Startup visibility guard is armed before tool execution, covering BCU's launcher and child windows until attachment.
- Closing a tool hands focus to TechLoungeTweaks first. The close button uses a centred, rounded SVG icon.
- NVPI's client header is preserved; native caption and custom window buttons are masked separately.
- Main window centres on the pointer monitor's usable work area before showing.
- Added themed removal choices, explicit confirmation, in-app progress and failure reporting using a pinned Defender Remover adapter. No separate console, forced restart or logon task. Actual removal was not executed during validation.
- Refreshed README/screenshots and release workflow checks.

Refined the Windows edition chooser scrollbar.

- Replaced the bright system track and arrow buttons with a slim, rounded scrollbar that follows the selected accent theme.
- Added space between edition buttons and the scrollbar, with keyboard and mouse-wheel scrolling retained.
- Refreshed screenshots with the actual edition chooser using safe fixture data.

Fixed native window controls and BCU startup integration.

- Minimize and maximize/restore now run on the current window UI thread, alongside the corrected drag handoff.
- BCU skips its welcome wizard through the portable first-run setting, preserving other preferences.
- The BCU frame waits for the main application window and ignores startup/news/legend windows.
- Added real hidden-WebView checks for window states and UI-thread dispatch, plus BCU startup regressions.

Fixed the unresponsive tool-frame drag grip.

- Dragging now releases WebView mouse capture and starts native window movement on the owning UI thread.
- Window controls target this exact app instance instead of searching by window title.
- A quick released click does not start a sticky move gesture. Added regression coverage for dispatch, capture release and cursor coordinates.

Subapps now follow the host lifecycle.

- Closing TechLoungeTweaks closes all hosted tools, including backdrop-hidden sessions, instead of detaching and revealing them.
- Tool save/busy prompts keep the host open until resolved; shutdown does not force-kill active operations.
- Minimizing/restoring the host preserves tool sessions. Backdrop-hidden tools remain hidden until Open.

Updates and theme controls stay above integrated tools.

- Native tool surfaces now yield the popup area to Updates and the theme picker, including mouse input. The rest of the tool stays visible and running.
- Popup areas track panel size, window movement and display scaling, and restore when dismissed.
- Added browser and native-region regression checks for panel priority and restoration.

Integrated tool frames and a fix for movement flicker.

- Replaced the snap-back position loop with native movement events. Dragging the frame grip moves TechLoungeTweaks and the open tool together.
- Hidden native tool title bars, captions, window buttons and separate taskbar/Alt-Tab entries. Tool surfaces cannot be resized independently.
- Added a theme-matched frame and glowing close button. X requests closure of only the tool; clicking the blurred backdrop hides it without ending its session. Open restores hidden work.
- Added regression coverage for movement feedback, hidden launches, frame styles, taskbar suppression, close targeting and hide/restore.

A clearer update panel and integrated tool sessions.

- Redesigned Updates with a theme-accent button, readable version tiles and a prominent check action. Removed More options and misleading timestamps when checks fail.
- Mouse back/forward buttons and Alt+Left/Right navigate visited pages.
- Native tools stay inset with the host over a blurred backdrop. Clicking the backdrop hides the session without terminating work; Open restores it. Tool close controls affect only the tool.
- OpenMouse now opens directly at https://control.openmouse.app/ in the default browser.
- Bundled verified Defender Remover release13-rev1 with explicit confirmation and its official interactive controls. Its broader security-removal scope is explained before launch. No removal was executed during validation.

Bundled tools, a simpler update panel and clearer version status.

- Bundled the full official DLSS Swapper, BCU (with runtime) and NVIDIA Profile Inspector Revamped, ready to open without installation.
- All three open as floating owned windows above TechLoungeTweaks, retaining their native interfaces.
- Removed the introductory update card. Extra Tools offers Open and Update; a compact title-bar panel separates updates from regular modules.
- Hidden Win11Debloat and MAS from the update display. Older current versions are yellow, latest versions green, with explicit text labels.
- App and tool update notifications are distinct. Content-based app identity prevents unchanged rebuilds from appearing as new software.
- Fixed sidebar crowding with independent menu scrolling and a spaced, fixed-height status footer.
- The push batch publishes the larger bundled ZIP as a verified GitHub Release asset and commits updated source, README, release notes and screenshots together.

BIOS Info now reads its firmware fields in a single PowerShell process to reduce the wait on first open.
The standard-user tray can install a verified app release alongside an open window. The new version is used on next launch.
Setup now rejects invalid destinations before extraction and checks that the engine selected the requested install directory.
Existing installations need one manual upgrade to join the new tray update feed. The legacy feed stays pinned.
