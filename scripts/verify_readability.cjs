const fs=require('fs'),path=require('path'),assert=require('assert');let chromium;try{({chromium}=require('playwright-core'));}catch{({chromium}=require('../.runtime/browser/node_modules/playwright-core'));}const arg=name=>{const i=process.argv.indexOf(name);return i<0?null:process.argv[i+1];};const base=arg('--url')||'http://127.0.0.1:8015';const folder=path.resolve(arg('--output')||'reports/local/new-readability-check');assert(!fs.existsSync(path.join(folder,'verification.json')),'Choose a fresh output folder');fs.mkdirSync(folder,{recursive:true});const rows=[],errors=[];let browser;
async function fonts(page){return page.evaluate(()=>{
 const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let node;const small=[];let count=0,min=Infinity;
 while(node=walker.nextNode()){
  if(!node.textContent.trim()||/^(SCRIPT|STYLE|OPTION)$/.test(node.parentElement.tagName))continue;
  const el=node.parentElement;if(!el.checkVisibility({visibilityProperty:true,opacityProperty:true,contentVisibilityAuto:true}))continue;
  const range=document.createRange();range.selectNodeContents(node);const rect=range.getBoundingClientRect();if(rect.width<1||rect.height<1||rect.bottom<0||rect.top>innerHeight||rect.right<0||rect.left>innerWidth)continue;
  const style=getComputedStyle(el);let px=parseFloat(style.fontSize);if(el instanceof SVGTextElement)px*=el.getScreenCTM().a;
  count++;min=Math.min(min,px);if(px<12.9)small.push({tag:el.tagName,cls:el.className.baseVal||el.className,text:node.textContent.trim().slice(0,100),px});
 }
 return {count,min,small,overflow:document.documentElement.scrollWidth>innerWidth,statusError:document.querySelector('#status').classList.contains('error')};
});}
async function view(page,name){if(await page.locator('#app-sidebar').evaluate(e=>e.inert))await page.locator('#menu-toggle').click();await page.locator(`.view-tab[data-view=${name}]`).click();await page.waitForTimeout(350);}
(async()=>{browser=await chromium.launch({headless:true,channel:'msedge'});const page=await browser.newPage({viewport:{width:1440,height:960}});page.on('pageerror',e=>errors.push(e.message));await page.goto(base+'/#library');await page.waitForFunction(()=>document.querySelector('#question-desk')?.dataset.run,{timeout:180000});await page.waitForTimeout(300);
 for(const [width,height] of [[1440,960],[1280,600],[390,844]]){await page.setViewportSize({width,height});await page.waitForTimeout(250);
  for(const name of ['library','workspace','map','graph','chemistry','evaluation']){await view(page,name);if(name==='workspace')await page.locator('#tab-source').click();const result=await fonts(page);rows.push({width,height,view:name,...result});assert(!result.small.length,JSON.stringify({width,name,small:result.small}));assert(!result.overflow,'Page overflows');assert(!result.statusError,'App reports an error');}
  await view(page,'workspace');for(const stage of ['identity','question','evidence','review']){await page.locator('#tab-'+stage).click();await page.waitForTimeout(100);const result=await fonts(page);rows.push({width,height,view:stage,...result});assert(!result.small.length,JSON.stringify({width,stage,small:result.small}));assert(!result.overflow,'Task overflows');}
 }
 assert(!errors.length);console.log(JSON.stringify({states:rows.length,smallText:rows.flatMap(r=>r.small).length,minimumVisiblePx:Math.min(...rows.map(r=>r.min))}));
})().catch(e=>{errors.push(String(e.stack));console.error(e);process.exitCode=1;}).finally(async()=>{fs.writeFileSync(path.join(folder,'verification.json'),JSON.stringify({status:errors.length?'FAILED':'COMPLETE',scope:'Actual Edge text-node measurements for visible text in three CSS viewports and ten view/task states each. Source text and SVG labels included; icon-only glyphs and hidden content excluded. Not an optical acuity or human reading study.',rows,errors},null,2));if(browser)await browser.close();});
