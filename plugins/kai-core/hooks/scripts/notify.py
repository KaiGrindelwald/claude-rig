"""Notification hook: Windows toast when Claude is waiting on you.

Uses the WinRT toast API through Windows PowerShell 5.1 (no extra modules).
Falls back to a terminal bell on other platforms or on failure.
"""
import json
import platform
import subprocess
import sys

PS_TEMPLATE = r"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] > $null
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml('<toast><visual><binding template="ToastGeneric"><text>Claude Code</text><text>{msg}</text></binding></visual></toast>')
$toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
$app = '{{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show($toast)
"""


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}
    kind = data.get("notification_type") or data.get("matcher") or ""
    msg = data.get("message") or ("Needs your approval" if "permission" in kind else "Waiting for you")
    msg = "".join(c for c in msg if c not in "<>&'\"")[:120]
    project = (data.get("cwd") or "").replace("\\", "/").rstrip("/").split("/")[-1]
    if project:
        msg = f"[{project}] {msg}"
    if platform.system() == "Windows":
        try:
            subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", PS_TEMPLATE.replace("{msg}", msg)],
                capture_output=True, timeout=10,
            )
            return 0
        except Exception:
            pass
    sys.stderr.write("\a")
    return 0


if __name__ == "__main__":
    sys.exit(main())
