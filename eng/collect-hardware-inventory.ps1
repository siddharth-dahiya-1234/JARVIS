$ErrorActionPreference = "Stop"

$os = Get-CimInstance Win32_OperatingSystem
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$computer = Get-CimInstance Win32_ComputerSystem
$gpus = @(Get-CimInstance Win32_VideoController | ForEach-Object {
    [pscustomobject]@{
        Name = $_.Name
        DriverVersion = $_.DriverVersion
        AdapterRAMBytes = if ($_.AdapterRAM) { [uint64]$_.AdapterRAM } else { $null }
        VideoMode = $_.VideoModeDescription
    }
})
$drives = @(Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" | ForEach-Object {
    [pscustomobject]@{
        Drive = $_.DeviceID
        FileSystem = $_.FileSystem
        SizeBytes = if ($_.Size) { [uint64]$_.Size } else { $null }
        FreeBytes = if ($_.FreeSpace) { [uint64]$_.FreeSpace } else { $null }
    }
})
$audio = @(Get-CimInstance Win32_SoundDevice | ForEach-Object {
    [pscustomobject]@{
        Name = $_.Name
        Manufacturer = $_.Manufacturer
        Status = $_.Status
    }
})

$inventory = [pscustomobject]@{
    CollectedAtUtc = (Get-Date).ToUniversalTime().ToString("o")
    Windows = [pscustomobject]@{
        Caption = $os.Caption
        Version = $os.Version
        BuildNumber = $os.BuildNumber
        OSArchitecture = $os.OSArchitecture
    }
    CPU = [pscustomobject]@{
        Name = $cpu.Name
        Cores = $cpu.NumberOfCores
        LogicalProcessors = $cpu.NumberOfLogicalProcessors
        MaxClockMHz = $cpu.MaxClockSpeed
    }
    Memory = [pscustomobject]@{
        InstalledBytes = [uint64]$computer.TotalPhysicalMemory
    }
    GPUs = $gpus
    FixedDrives = $drives
    AudioDevices = $audio
}

$destination = Join-Path (Get-Location) "jarvis-hardware-inventory.json"
$inventory | ConvertTo-Json -Depth 6 | Set-Content -Path $destination -Encoding UTF8
Write-Host "Sanitized hardware inventory saved to: $destination"
Write-Host "The report omits computer name, user name, serial numbers, device IDs and network identifiers."
