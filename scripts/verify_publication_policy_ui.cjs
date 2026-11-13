/* Exercise the UI with an actual backend response from the isolated policy test.
   The analysis request is explicitly intercepted; it does not retract real data. */
const fs=require('fs'),path=require('path'),assert=require('assert');
let chromium;try{({chromium}=require('playwright-core'));}catch{({chromium}=require('../.runtime/browser/node_modules/playwright-core'));}
const arg=name=>{const i=process.argv.indexOf(name);return i<0?null:process.argv[i+1];};
const fixture=arg('--fixture'),folder=path.resolve(arg('--output')||'reports/local/new-publication-ui'),base=arg('--url')||'http://127.0.0.1:8015';
assert(fixture,'Supply the backend verification browser fixture');assert(!fs.existsSync(path.join(folder,'verification.json')),'Preserve prior reports');fs.mkdirSync(folder,{recursive:true});
const input=JSON.parse(fs.readFileSync(fixture,'utf8')),record=input.response,checks=[],errors=[];let browser;
function check(name,passed){checks.push({name,passed:!!passed});assert(passed,name);}
(async()=>{
 browser=await chromium.launch({headless:true,channel:'msedge'});const p=await browser.newPage({viewport:{width:1440,height:900}});p.on('pageerror',e=>errors.push(e.message));
 await p.route('**/api/analyses',route=>route.request().method()==='POST'?route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(record)}):route.continue());
 await p.goto(base+'/#workspace');await p.waitForFunction(id=>document.querySelector('#question-desk')?.dataset.run===id,record.run_id,{timeout:180000});
 check('current policy notice is visible',await p.locator('#case-version').isVisible());
 check('notice identifies the removed study and retained notes',/withdrawn stud(?:y|ies) hidden\. Saved notes retained\./.test(await p.locator('#case-version').innerText()));
 await p.locator('#tab-evidence').click();await p.waitForTimeout(200);check('filtered studies task opens',await p.locator('#panel-evidence').isVisible());
 check('excluded title does not appear in active study cards',!(await p.locator('#panel-evidence').innerText()).includes('Medicinal Plants in Food Supplements for Gastrointestinal Disorders'));
 await p.screenshot({path:path.join(folder,'active-studies.png')});
 await p.locator('#tab-review').click();await p.waitForTimeout(200);check('saved conclusion remains visible',await p.locator('#case-note-preview').isVisible());
 check('saved conclusion wording is retained in the notebook',(await p.locator('#case-note-preview').innerText()).includes(record.case_note.reason));
 check('the notebook shows that its references need rechecking',/references need rechecking/i.test(await p.locator('#case-note-preview').innerText()));
 await p.screenshot({path:path.join(folder,'retained-conclusion.png')});
 await p.setViewportSize({width:390,height:844});await p.waitForTimeout(250);await p.locator('#case-version').scrollIntoViewIfNeeded();
 check('phone policy notice remains readable',await p.locator('#case-version').isVisible());
 check('phone notice does not create page overflow',await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await p.screenshot({path:path.join(folder,'phone.png')});check('no page script errors',!errors.length);
})().catch(e=>{errors.push(String(e.stack));process.exitCode=1;console.error(e);}).finally(async()=>{
 fs.writeFileSync(path.join(folder,'verification.json'),JSON.stringify({status:errors.length?'FAILED':'COMPLETE',scope:input.scope,fixture_sha256:require('crypto').createHash('sha256').update(fs.readFileSync(fixture)).digest('hex'),checks,errors},null,2));if(browser)await browser.close();console.log(JSON.stringify({passed:checks.filter(c=>c.passed).length,total:checks.length}));
});
