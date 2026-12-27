# AutoHeal ML console

Start with the [local walkthrough](local-demo.md), [presentation guide](dashboard-guide.md) and [architecture](frontend-architecture.md).

The approved Linux toolchain is Node 24.24.0 with npm 11.21.3. The exact dependency list in [package.json](../frontend/package.json) includes React 19.3.1, React Router DOM 7.18.8, TypeScript 7.1.2, Vite 8.4.6, Tailwind 4.3.5, Recharts 3.11.3 and Lucide React 1.96.0. The version 3 lock pins registry tarballs by integrity. The ignored local toolchain and package directory are machine specific.

For a new authorized setup, download the Linux x64 archive and SHASUMS256.txt from the official nodejs.org/dist/v24.24.0 directory. Check the matching entry with sha256sum -c before unpacking inside frontend/.tools. Follow the environment exports and admission procedure in local-demo.md. Only for a fresh approved installation run `npm ci --ignore-scripts` from frontend. Keep strict engine and peer checks. No browser download is needed for unit tests.

Run sequentially in frontend after admission.

```bash
npm ls --all
npm run check
npm run lint
npm test
npm run build
```

Vite proxies /api/v1 and /health to loopback port 8000. VITE_API_BASE accepts a same-origin path if a matching proxy is configured. Never set secrets in Vite variables. A production bundle needs equivalent same-origin routing. It is not a production deployment.

## Further checks when admitted

The following scripts are unverified. Run only with the stated local processes and fresh resource checks.

- For the proxy smoke test, leave 5173 free. Start your own scenario I process on 8000 as in local-demo.md. In another Ubuntu console with the local Node PATH set, work in frontend. Confirm the backend identity before supplying a token. Run `read -rs token`, paste the new token and press Enter. Run `printf %s "$token" | node smoke.mjs` then `unset token`. The script creates its own temporary Vite server and closes it on completion.
- For visual review start the recorded dashboard alone, then run `node.exe "$(wslpath -w "$PWD/visual.cjs")"` from frontend using the existing Windows Node and Chrome. This checks loopback reachability and captures synthetic views under ignored .tools. If WSL forwarding or Chrome automation fails, use the address printed by Vite in Windows Chrome. Check 1366×768 and 390×844 in developer tools. Tab through controls, open and dismiss Connect with Escape, hover cohort bars, expand timeline records and check horizontal scroll stays inside tables. Verify the mobile drawer opens and closes. Never capture credentials.

## Recorded browser regression

Use the resource checks in local-demo.md first. With the existing local Vite
server running and the current directory set to frontend, the Windows Chrome
layout check uses the installed Windows Node and the project Playwright Core.

```bash
node.exe "$(wslpath -w "$PWD/layout.cjs")"
```

It launches an isolated profile, blocks API requests, checks document and table
widths, exercises navigation, themes and replay, then closes its own browser.
Only synthetic screenshots go under ignored .tools. No backend startup or
credentials are required. Use the [manual checklist](dashboard-guide.md) for
screen-reader, zoom, contrast and visual review beyond automated assertions.
