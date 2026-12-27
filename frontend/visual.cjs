// Existing Windows Chrome only. No downloads or persistent browser profile.
const { chromium }=require("playwright-core")
const assert=require("node:assert/strict")
async function inspect(){
 const browser=await chromium.launch({executablePath:"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",chromiumSandbox:true,headless:true})
 try{
 const page=await browser.newPage()
 const errors=[]
 page.on("pageerror",()=>errors.push("render error"))
 await page.route("**/*",route=>new URL(route.request().url()).origin==="http://127.0.0.1:5173"?route.continue():route.abort())
 await page.goto("http://127.0.0.1:5173/")
 await page.getByText("Recorded evidence").waitFor({timeout:15000})
 for(const width of [1366,390]){
 await page.setViewportSize({width,height:width===390?844:768})
 for(const name of ["Overview","Self-healing","Deployments","Rollback & replay","Simulation lab","Predictions"]){
 if(width===390)await page.getByLabel("Toggle navigation").click()
 await page.getByRole("link",{name,exact:true}).click()
 await page.getByRole("heading",{level:1,name:name==="Overview"?"AutoHeal ML":name}).waitFor()
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 await page.screenshot({path:require("node:path").join(__dirname,".tools",width+"-"+name+".png")})
 }
 await page.getByRole("button",{name:"Connect"}).click()
 await page.getByLabel("Bearer token").waitFor()
 await page.keyboard.press("Escape")
 }
 assert.deepEqual(errors,[])
 }finally{await browser.close()}
}
inspect().catch(e=>{console.error(e.message);process.exitCode=1})
