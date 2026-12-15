# Private pipe protocol. No user-provided command, download address or file path.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)

function Send-Result($value) {
    [Console]::WriteLine(($value | ConvertTo-Json -Depth 5 -Compress))
    [Console]::Out.Flush()
}

function Wait-ForInstaller($installer) {
    foreach ($delay in 250, 750, 1500, 2500) {
        if ($installer.RebootRequiredBeforeInstallation -or !$installer.IsBusy) { return }
        Start-Sleep -Milliseconds $delay
    }
}

try {
    $mode = [Console]::ReadLine()
    if ($mode -notin @('scan','offline','install')) { exit 1 }
    $session = New-Object -ComObject Microsoft.Update.Session
    $session.ClientApplicationID = 'Tech Lounge Tweaks'
    $searcher = $session.CreateUpdateSearcher()
    # Honour managed sources. Only read-only repeat checks can use local results.
    $searcher.Online = ($mode -ne 'offline')
    $result = $searcher.Search('IsInstalled=0 and IsHidden=0 and Type=''Driver''')
    if ($result.ResultCode -ne 2 -or $result.Warnings.Count) {
        Send-Result @{error='Windows returned an incomplete scan. Check Windows Update and try again.'}
        exit
    }
    $offers = @(foreach ($u in $result.Updates) {
        $entries = @($u.WindowsDriverUpdateEntries | ForEach-Object { $_.DriverHardwareID })
        $keys = @((@($u.DriverHardwareID) + $entries) | Where-Object { $_ } | Sort-Object -Unique)
        $eligible = ($u.Type -eq 2 -and !$u.IsHidden -and !$u.IsInstalled -and !$u.IsBeta -and
                     $u.EulaAccepted -and $u.WindowsDriverUpdateEntries.Count -le 1)
        [ordered]@{
            id = $u.Identity.UpdateID
            revision = $u.Identity.RevisionNumber
            title = $u.Title
            provider = $u.DriverProvider
            class = $u.DriverClass
            model = $u.DriverModel
            date = $(if ($u.DriverVerDate) { $u.DriverVerDate.ToString('yyyy-MM-dd') })
            hardware = $keys
            eligible = [bool]$eligible
        }
    })
    if ($mode -ne 'install') {
        Send-Result @{offers=$offers}
        exit
    }
    $cached = @(for ($i=0; $i -lt $offers.Count; $i++) {
        if ($result.Updates.Item($i).IsDownloaded) { $i }
    })
    Send-Result @{offers=$offers; cached=$cached}

    # The host checks the previous offer, its revision and the present device
    # against this new search. EOF or any unexpected reply means stop.
    $answer = [Console]::ReadLine()
    if ($answer -notmatch '^select ([0-9]+)$') { exit 1 }
    $index = [int]$Matches[1]
    if ($index -ge $offers.Count -or !$offers[$index].eligible) { exit 1 }
    $update = $result.Updates.Item($index)
    $collection = New-Object -ComObject Microsoft.Update.UpdateColl
    [void]$collection.Add($update)
    $installer = $session.CreateUpdateInstaller()
    $installer.Updates = $collection
    Wait-ForInstaller $installer
    if ($installer.RebootRequiredBeforeInstallation) {
        Send-Result @{reboot=$true; message='Windows requires a restart before installing this driver.'}
        exit
    }
    if ($installer.IsBusy) {
        Send-Result @{error='Windows is installing another update. Try again when it finishes.'}
        exit
    }
    $saved = $update.IsDownloaded
    if (!$update.IsDownloaded) {
        $downloader = $session.CreateUpdateDownloader()
        $downloader.Updates = $collection
        $download = $downloader.Download()
        if ($download.ResultCode -ne 2 -or $download.GetUpdateResult(0).ResultCode -ne 2 -or !$update.IsDownloaded) {
            Send-Result @{error='Windows could not download this driver. Check Windows Update.'}
            exit
        }
    }
    # Allow a competing update to finish before the host's last device check.
    Wait-ForInstaller $installer
    Send-Result @{ready=$true; reused=[bool]$saved}
    if ([Console]::ReadLine() -cne 'install') { exit 1 }
    if ($installer.RebootRequiredBeforeInstallation) {
        Send-Result @{reboot=$true; message='Windows requires a restart before installing this driver.'}
        exit
    }
    if ($installer.IsBusy -or $update.IsInstalled -or
        $update.IsHidden -or !$update.EulaAccepted -or !$update.IsDownloaded) {
        Send-Result @{error='Windows Update changed while downloading. Check again.'}
        exit
    }
    $installed = $installer.Install()
    $item = $installed.GetUpdateResult(0)
    Send-Result @{
        installed = ($installed.ResultCode -eq 2 -and $item.ResultCode -eq 2)
        reboot = [bool]($installed.RebootRequired -or $item.RebootRequired)
        code = ('0x{0:X8}' -f $item.HResult)
    }
} catch {
    Send-Result @{error=('Windows Update could not finish (0x{0:X8}). Check Windows Update and try again.' -f $_.Exception.HResult)}
    exit 1
}

