[Console]::InputEncoding = [System.Text.UTF8Encoding]::new($false)
$ErrorActionPreference = 'Stop'

try {
    $payload = [Console]::In.ReadToEnd() | ConvertFrom-Json
    $outlook = New-Object -ComObject Outlook.Application
    $accounts = $outlook.Session.Accounts
    $account = $null
    for ($i = 1; $i -le $accounts.Count; $i++) {
        $candidate = $accounts.Item($i)
        if ($candidate.SmtpAddress -eq $payload.account) {
            $account = $candidate
            break
        }
    }
} catch {
    exit 2
}

if ($null -eq $account) {
    exit 3
}

foreach ($email in $payload.emails) {
    try {
        $mail = $outlook.CreateItem(0)
        $mail.SendUsingAccount = $account
        if ($mail.SendUsingAccount.SmtpAddress -ne $payload.account) {
            throw 'No se pudo seleccionar la cuenta configurada.'
        }
        [void]$mail.Recipients.Add([string]$email.address)
        $mail.Subject = [string]$payload.subject
        $mail.HTMLBody = [string]$email.html
        $mail.Send()
        [Console]::WriteLine([string]$email.code)
    } catch {
        # The server retains only the codes Outlook accepted without throwing.
    }
}
