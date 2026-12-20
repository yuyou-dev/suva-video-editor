// Project-only headless tests. No browser profile or user tabs.
const {chromium}=require("playwright"),fs=require('node:fs'),assert=require('node:assert/strict')
const [url,dir,mode]=process.argv.slice(2)
;(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
 try{
   const page=await browser.newPage({viewport:{width:1440,height:910}})
   const errors=[]
   page.on('pageerror',e=>errors.push(e.message))
   page.on('response',r=>{if(r.status()>=400)errors.push(r.status()+' '+r.url())})
   await page.goto(url)
   await page.waitForSelector('#films .film')
   const ready=async d=>page.waitForFunction(d=>document.querySelector('#video').duration===d&&document.querySelector('#video').readyState>=1,d)
   if(mode==='history'){
     for (const [name,version,duration] of [['海边日记','第 1 版',20],['海边日记','导出 · 第 2 版',21],['开场','第 1 版',10],['晨光','第 1 版',2]]){
       const item=page.locator('#films .film').filter({hasText:name})
       if(name==='晨光'&&!await item.count())continue
       await item.click()
       await page.waitForFunction(t=>document.querySelector('#title').innerText===t,name)
       await page.locator('#cuts').getByRole('button',{name:version,exact:true}).click()
       await ready(duration)
       await page.evaluate(()=>{document.querySelector('#video').currentTime=.5})
       await page.waitForFunction(()=>document.querySelector('#video').readyState>=2&&!document.querySelector('#video').seeking)
     }
     await page.screenshot({path:dir+'/history.png'})
     assert.deepEqual(errors,[])
     return
   }
   assert.match(await page.innerText('#phase'),/编排中/)
   fs.writeFileSync(dir+'/ready','1')
   await page.waitForSelector('progress',{timeout:60000})
   const visible=await page.innerText('#phase')
   await page.screenshot({path:dir+'/progress.png'})
   const ticks=[visible]
   for(let i=0;i<180;i++){
     const line=await page.innerText('#phase')
     if(line!==ticks.at(-1))ticks.push(line)
     if(!await page.locator('progress').count())break
     await page.waitForTimeout(180)
   }
   await ready(20)
   await page.locator('#play').click()
   await page.waitForFunction(()=>document.querySelector('#video').currentTime>.2)
   await page.locator('#play').click()
   const meta=await page.evaluate(()=>{
      const v=document.querySelector('#video')
      return [v.videoWidth,v.videoHeight,v.duration,v.currentTime,v.getVideoPlaybackQuality().totalVideoFrames]
   })
   assert.deepEqual(meta.slice(0,3),[1280,720,20])
   assert(meta[4]>1)
   await page.screenshot({path:dir+'/video.png'})
   assert.equal(await page.locator('#tracks .segments').count(),3)
   assert.equal(await page.locator('#tracks .lines').count(),2)
   await page.locator('#tracks .segments').nth(1).click()
   await page.waitForFunction(()=>document.querySelector('#tc-frame').innerText==='180')
   await page.locator('#fwd').click()
   await page.waitForFunction(()=>document.querySelector('#tc-frame').innerText==='181')
   await page.locator('#back').click()
   await page.locator('#zoom-in').click()
   await page.locator('#rate').selectOption('1.5')
   await page.locator('#text').fill('这里停一帧 <b>保留原声</b>')
   await page.locator('#send').click()
   await page.waitForSelector('.pin')
   assert.equal(await page.locator('#notes b').count(),0)
   await page.screenshot({path:dir+'/note.png'})
   await page.reload()
   await ready(20)
   await page.waitForSelector('.pin')
   await page.locator('[data-view=media]').click()
   assert.equal(await page.locator('table.media tr').count(),4)
   await page.locator('table.media tr').nth(2).click()
   await page.waitForFunction(()=>document.querySelector('#pv').currentTime>=6)
   await page.locator('[data-view=takes]').click()
   await page.locator('.chip.pick').last().click()
   await page.waitForFunction(()=>document.querySelector('#pv').currentTime>=13)
   await page.locator('[data-view=review]').click()
   assert(await page.locator('#pv').evaluate(v=>v.paused))
   await page.close()
   const mobile=await browser.newPage({viewport:{width:390,height:844}})
   await mobile.goto(url)
   await mobile.waitForFunction(()=>document.querySelector('#video')?.readyState>=1)
   assert(await mobile.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
   await mobile.screenshot({path:dir+'/mobile.png',fullPage:true})
   assert.equal(await mobile.locator('#links a').count(),3)
   assert.deepEqual(errors,[])
   fs.writeFileSync(dir+'/browser.json',JSON.stringify({version:browser.version(),ticks,meta,errors},null,2))
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
