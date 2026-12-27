// Run against an already admitted local scenario I, with its bearer on stdin.
import assert from "node:assert/strict";
import { createServer } from "vite";
import {stdin} from "node:process";
if (stdin.isTTY) throw Error("Pipe a session token via stdin");
let token = "";
for await (const chunk of stdin) token += chunk;
token=token.trim();
if(!/^[A-Za-z0-9_-]{43}$/.test(token))throw Error("Expected local demo token");
const server=await createServer();
try {
 await server.listen();
 const root="http://127.0.0.1:5173";
 const get=async(path,authenticated=true,expected=200)=>{
 const response=await fetch(root+path,{redirect:"error",signal:AbortSignal.timeout(5500),headers:authenticated?{Authorization:"Bearer "+token}:{}});
 assert.equal(response.status,expected,path);
 console.log(path.split("?")[0],response.status);
 return response.json()
 };
 assert.ok((await (await fetch(root,{redirect:"error"})).text()).includes("/src/main.tsx"));
 await get("/health/live",false);
 await get("/health/ready",false);
 await get("/api/v1/system/status",false,401);
 const status=await get("/api/v1/system/status");
 assert.equal(status.demo,true);
 assert.deepEqual(status.scopes,["read"]);
 const s=(await get("/api/v1/simulations")).records.at(-1);
 assert.equal(s.scenario,"I");
 for(const path of ["incidents","monitoring/summary","releases/current","deployment/canary","rollback/history","models","experiments","audit-events"])await get("/api/v1/"+path);
 const cutoff=s.timeline.at(-1).at;
 const replay=await get("/api/v1/recovery/replay/"+s.incident_id+"?at="+encodeURIComponent(cutoff));
 assert.equal(replay.routing.state,s.state);
}finally{
 token="";
 await server.close()
}
