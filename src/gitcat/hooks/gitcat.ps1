# gitcat terminal hook for PowerShell (dot-sourced from your profile).
# Tells the local gitcat agent which folder the terminal is in. Sends nothing else.
# If the agent is not running, this does nothing and prints nothing.

if (-not (Get-Variable -Scope Global -Name __gitcat_prompt -ErrorAction SilentlyContinue)) {
    $global:__gitcat_key = ''
    $global:__gitcat_prompt = $function:prompt

    function global:__gitcat_report {
        try {
            $base = $env:GITCAT_HOME
            if (-not $base) {
                if ($env:LOCALAPPDATA) { $base = Join-Path $env:LOCALAPPDATA 'gitcat' }
                elseif ($env:XDG_DATA_HOME) { $base = Join-Path $env:XDG_DATA_HOME 'gitcat' }
                else { $base = Join-Path $HOME '.local/share/gitcat' }
            }
            $info = Join-Path $base 'server.info'
            if (-not (Test-Path -LiteralPath $info)) { return }
            if ($PWD.Provider.Name -ne 'FileSystem') { return }

            $parts = (Get-Content -LiteralPath $info -TotalCount 1) -split ' '
            if ($parts.Count -lt 2) { return }

            # send only when the folder (or the agent) changed
            $dir = $PWD.ProviderPath
            $key = "$dir $($parts[0]) $($parts[1])"
            if ($key -eq $global:__gitcat_key) { return }
            $global:__gitcat_key = $key

            # asynchronous upload: the prompt never waits for the agent
            $bytes = [System.Text.Encoding]::UTF8.GetBytes($dir)
            $wc = New-Object System.Net.WebClient
            $wc.Proxy = $null
            $wc.Headers.Add('X-Gitcat-Token', $parts[1])
            $wc.Headers.Add('Content-Type', 'text/plain; charset=utf-8')
            $wc.UploadDataAsync([Uri]"http://127.0.0.1:$($parts[0])/cwd", 'POST', $bytes)
        } catch { }
    }

    function global:prompt {
        __gitcat_report
        & $global:__gitcat_prompt
    }
}
