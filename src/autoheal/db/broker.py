"""Local WSL operator. No script files or policy changes. Input is an XML path only."""

import os
import re
import subprocess
import sys
from pathlib import Path

from .operator import admit, preflight

POWERSHELL = Path("/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe")
CHECK = r"""
$ErrorActionPreference='Stop'
$s=Get-AuthenticodeSignature -LiteralPath 'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe'
if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation,') { exit 9 }
[math]::Floor((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)
[math]::Floor((Get-PSDrive C).Free/1MB)
"""
# No caller-controlled values are parsed as PowerShell code.
DUMMY = """$secret="dummy!`$&'|<>:+=% example "+[char]0x3A9"""
READ = r"""
$file=[Console]::ReadLine()
if ([Console]::IsInputRedirected -ne $true -or $file -notmatch '^C:\\[^:]+\.xml$') {exit 7}
$item=Get-Item -LiteralPath $file
if ($item.PSIsContainer -or $item.Length -gt 65536 -or $item.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) {exit 7}
$secure=Microsoft.PowerShell.Utility\Import-Clixml -LiteralPath $item.FullName
if ($secure -is [pscredential] -and $secure.UserName -ceq 'autoheal') {$secure=$secure.Password}
if ($secure -isnot [Security.SecureString]) {exit 8}
$ptr=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
$secret=[Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
"""
SEND = r"""
if ($secret.Length -lt 16 -or $secret.Length -gt 511 -or $secret -match '[\x00-\x1F\x7F]' -or ![Console]::IsOutputRedirected) {exit 8}
$b=[Text.Encoding]::UTF8.GetBytes($secret+[char]10)
if ($b.Length -gt 512) {exit 8}
[Console]::OpenStandardOutput().Write($b,0,$b.Length)
} finally {
 if ($b) {[Array]::Clear($b,0,$b.Length)}
 if ($ptr -ne [IntPtr]::Zero) {[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)}
 if ($secure -is [Security.SecureString]) {$secure.Dispose()}
 $secret=$null
}
"""


def xml_path(value: str) -> bytes:
    if not re.fullmatch(
        r"C:\\(?:[A-Za-z0-9_ .()-]+\\)*[A-Za-z0-9_ .()-]+\.xml", value, re.I
    ) or any(p.endswith((".", " ")) for p in value.split("\\")):
        raise ValueError("invalid credential location")
    return (value + "\n").encode("ascii")


def command(code: str) -> list[str]:
    return [str(POWERSHELL), "-NoProfile", "-NonInteractive", "-Command", code]


def transport(mode: str, location: bytes, ram: int, disk: int, digest: str = "") -> None:
    if mode not in ("check", "inspect", "serve") or (
        mode != "check" and os.getenv("OPERATOR_AUTHORIZATION") != mode
    ):
        raise PermissionError
    script = (
        "$ErrorActionPreference='Stop';$ptr=[IntPtr]::Zero;try {\n"
        + (DUMMY if mode == "check" else READ)
        + SEND
    )
    target = [sys.executable, "-I", "-B", "-m", "autoheal.db.operator", mode, str(ram), str(disk)]
    if mode == "serve":
        target.append(digest)
    with subprocess.Popen(
        command(script), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    ) as source:
        assert source.stdout and source.stdin
        source.stdin.write(location)
        source.stdin.close()
        # The parent never reads secret bytes. The Windows writer has a strict 512 byte cap.
        try:
            source.wait(timeout=12)
        except subprocess.TimeoutExpired:
            source.kill()
            raise
        if source.returncode:
            raise PermissionError
        result = subprocess.run(
            target,
            stdin=source.stdout,
            timeout=None if mode == "serve" else 30,
            stderr=subprocess.DEVNULL,
        )
        if result.returncode:
            raise PermissionError


def main() -> int:
    try:
        preflight()
        if (
            POWERSHELL.resolve() != POWERSHELL
            or os.environ.get("WSL_DISTRO_NAME") != "Ubuntu-24.04"
        ):
            raise PermissionError
        (mode,) = sys.argv[1:]
        if mode not in ("check", "inspect", "serve"):
            raise PermissionError
        args = subprocess.check_output(
            command(CHECK), stderr=subprocess.DEVNULL, timeout=15
        ).split()
        ram, disk = map(int, args)
        admit(ram, disk)
        transport("check", b"", ram, disk)
        if mode != "check":
            if os.getenv("OPERATOR_AUTHORIZATION") != mode:
                raise PermissionError
            path = xml_path(sys.stdin.readline(512).rstrip("\r\n"))
            digest = sys.stdin.readline(66).strip() if mode == "serve" else ""
            if mode == "serve" and not re.fullmatch("[0-9a-f]{64}", digest):
                raise PermissionError
            ram, disk = map(
                int,
                subprocess.check_output(
                    command(CHECK), stderr=subprocess.DEVNULL, timeout=15
                ).split(),
            )
            admit(ram, disk)
            transport(mode, path, ram, disk, digest)
        return 0
    except Exception:
        print("Operator transport unavailable or target refused.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
