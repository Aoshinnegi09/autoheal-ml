# Run the console in Ubuntu WSL2

Open this repository in VS Code using WSL. Use two Ubuntu terminals at the project root.
Keep Docker and PostgreSQL stopped. Check Windows in PowerShell before installation, testing or each service start.

```powershell
[math]::Floor((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024)
[math]::Floor((Get-PSDrive C).Free / 1MB)
```

Check Ubuntu with `free -m` and `df -m .`. Stop below 1536 MiB available RAM or 2048 MiB disk on either system. Prefer 2048 MiB RAM. Use `ss -ltn` to confirm ports 8000 and 5173 are unused. Never stop another project's listener.

## Guarded startup

In the first Ubuntu terminal run the following from the project root. Skip this
step if your own AutoHeal Vite server is already on port 5173.

```bash
bash local-demo.sh frontend
```

Open http://127.0.0.1:5173 in Windows Chrome. Recorded scenarios work independently.
The helper checks Windows and Ubuntu RAM and disk and refuses occupied ports.
Use only the trusted local dashboard. Never paste credentials into other pages.

In another Ubuntu terminal at the same project root, start the writable demo.
This opt-in command replaces the Windows clipboard without reading it. Use only
on a private machine with clipboard history and synchronization off. Answer
`n` if this is unsuitable. It never prints the credential.

```bash
bash local-demo.sh backend-copy
```

1. Confirm with `y`. Leave the terminal open. Wait for Uvicorn application startup.
2. Check http://127.0.0.1:5173/health/ready for JSON with ready and demo true.
3. On the dashboard select Connect. Paste once into Bearer token without a Bearer
   prefix. Select Start session. Clear the clipboard by copying harmless text.
4. Look for Connected and Backend · Prediction demo. Inspect Model registry and
   Experiments. Predictions accepts the synthetic example. Monitoring can be
   empty until a simulation is loaded.
5. Sign out or reload to clear the browser session. The grant expires after 30
   minutes. To issue another, stop only your own backend with Ctrl+C and repeat.
   Closing its terminal discards the in-memory store and makes Vite return 502.

For read-only release evidence use `bash local-demo.sh backend-copy I` instead
of the writable command. Allow time for the simulation to finish. Never run
both commands on the same port. Switching the scenario selector to a letter
opens recorded evidence. Select Backend again for authenticated pages.

A 502 on system/status means the gateway failed. Compare /health/live on
ports 8000 and 5173. If 8000 refuses connections, restart your demo. If only
5173 fails, check the Vite proxy. HTML instead of JSON suggests a wrong path.
A 401 means the token is missing, expired or invalid for this process.
A 403 means the requested permission was not granted.

If Windows cannot reach the printed address, check WSL localhost forwarding. Do not switch to a public bind. A 401 requires a fresh session. A 403 indicates scope denial. A 404 on monitoring can mean no evaluation exists. A 503 in case L can be expected. After a write timeout inspect history before trying again.
