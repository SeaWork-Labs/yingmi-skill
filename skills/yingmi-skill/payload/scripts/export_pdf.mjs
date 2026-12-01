#!/usr/bin/env node
/** Offline PDF export. Playwright is preferred; installed Edge/Chrome is a supported fallback. */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {spawnSync} from 'node:child_process';
import {createRequire} from 'node:module';
import {pathToFileURL,fileURLToPath} from 'node:url';
const require=createRequire(import.meta.url);
const tokens=JSON.parse(fs.readFileSync(fileURLToPath(new URL('../templates/tokens.json',import.meta.url)),'utf8'));
const args=process.argv.slice(2);
function arg(key,fallback){const i=args.indexOf(key);return i>=0?args[i+1]:fallback;}
function pdfBytes(file){const bytes=fs.readFileSync(file);if(bytes.subarray(0,5).toString()!=='%PDF-')throw new Error('Renderer returned invalid PDF');return bytes;}
function waitForFile(file,timeoutMs=10000){const lock=new Int32Array(new SharedArrayBuffer(4));const end=Date.now()+timeoutMs;while(Date.now()<end){if(fs.existsSync(file)&&fs.statSync(file).size>4)return true;Atomics.wait(lock,0,0,150);}return false;}
function browserCandidates(explicit){
  const env=process.env;
  return [explicit,env.YINGMI_BROWSER_PATH,
    env.PROGRAMFILES&&path.join(env.PROGRAMFILES,'Microsoft','Edge','Application','msedge.exe'),
    env['PROGRAMFILES(X86)']&&path.join(env['PROGRAMFILES(X86)'],'Microsoft','Edge','Application','msedge.exe'),
    env.LOCALAPPDATA&&path.join(env.LOCALAPPDATA,'Google','Chrome','Application','chrome.exe'),
    env.PROGRAMFILES&&path.join(env.PROGRAMFILES,'Google','Chrome','Application','chrome.exe'),
    '/usr/bin/google-chrome','/usr/bin/chromium','/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
  ].filter(Boolean);
}
const input=arg('--input'),output=arg('--output');
let browser;let fallbackProfile;
try{
  if(!input||!output)throw new Error('Usage: node export_pdf.mjs --input report.html --output report.pdf [--browser /path/to/browser] [--force]');
  const sourcePath=path.resolve(input),dest=path.resolve(output),tmp=dest+'.partial';
  if(fs.existsSync(dest)&&!args.includes('--force'))throw new Error('Output exists; use a new filename or --force');
  const source=fs.readFileSync(sourcePath,'utf8');
  if(!source.includes('name="yingmi-report-version"'))throw new Error('Expected HTML produced by this report kit');
  if(!source.includes('name="yingmi-font-mode" content="system"'))throw new Error('Expected public-package HTML using the system font stack');
  if(!source.includes('name="yingmi-chart-rendering" content="static-svg"'))throw new Error('Expected static-SVG report HTML');
  fs.mkdirSync(path.dirname(dest),{recursive:true});
  if(fs.existsSync(tmp))fs.unlinkSync(tmp);
  const python=arg('--python',process.env.YINGMI_PYTHON||'python');
  const validator=fileURLToPath(new URL('validate_report.py',import.meta.url));
  const checked=spawnSync(python,[validator,sourcePath],{encoding:'utf8',windowsHide:true,timeout:30000});
  if(checked.error||checked.status!==0)throw new Error('HTML preflight failed: '+String(checked.error?.message||checked.stdout||checked.stderr));
  let mode='playwright',audit=null,fallbackReason=null,contractError=null,contentPhase=false;
  try{
    const moduleRoot=arg('--playwright',process.env.YINGMI_PLAYWRIGHT);
    const {chromium}=require(moduleRoot?path.join(path.resolve(moduleRoot),'playwright'):'playwright');
    const opts={headless:true};const executablePath=arg('--browser',process.env.YINGMI_BROWSER_PATH);
    if(executablePath)opts.executablePath=executablePath;else if(process.platform==='win32')opts.channel='msedge';
    browser=await chromium.launch(opts);contentPhase=true;
    const page=await browser.newPage({viewport:{width:1000,height:900}});const errors=[];const blocked=[];
    page.on('pageerror',e=>errors.push(e.message));
    await page.route('**/*',route=>{
      const url=route.request().url();
      if(url===pathToFileURL(sourcePath).href||url.startsWith('data:')||url.startsWith('about:'))return route.continue();
      blocked.push(url);return route.abort();
    });
    await page.goto(pathToFileURL(sourcePath).href,{waitUntil:'load',timeout:45000});
    await page.emulateMedia({media:'print'});await page.evaluate(async()=>{await document.fonts.ready;});
    audit=await page.evaluate(()=>{
      // Which font actually rendered is invisible in the PDF, so measure it: a missing family
      // falls back to monospace and yields an identical width.
      const width=family=>{const ctx=document.createElement('canvas').getContext('2d');ctx.font=`72px ${family}`;return ctx.measureText('中文数字0123财富').width;};
      const generic=['system-ui','-apple-system','sans-serif','serif','monospace'];
      const installed=name=>generic.includes(name)||width(`"${name}", monospace`)!==width('monospace');
      const resolve=value=>{
        const names=value.split(',').map(part=>part.trim().replace(/^["']|["']$/g,'')).filter(Boolean);
        const hit=names.find(installed);
        return {stack:names,resolved:hit||null,index:hit?names.indexOf(hit):-1};
      };
      const root=getComputedStyle(document.documentElement);
      return {charts:document.querySelectorAll('.chart').length,staticSvg:document.querySelectorAll('.chart .chart-svg').length,
        fontFamily:getComputedStyle(document.body).fontFamily,
        sansFont:resolve(root.getPropertyValue('--font-sans')),numberFont:resolve(root.getPropertyValue('--font-number')),
        heavyWeightNodes:[...document.querySelectorAll('body *')].filter(el=>Number(getComputedStyle(el).fontWeight)>600).length,
        svgMissingFontFamily:[...document.querySelectorAll('svg.chart-svg')].filter(el=>!el.getAttribute('font-family')).length,
        replacementCharacters:(document.body.innerText.match(/�/g)||[]).length};
    });
    if(errors.length||blocked.length||audit.replacementCharacters||audit.charts!==audit.staticSvg)throw new Error(JSON.stringify({errors,blocked,audit}));
    if(audit.heavyWeightNodes||audit.svgMissingFontFamily){
      // A hand-edited stylesheet is not an environment problem, so retrying in another browser
      // would only hide it.
      contractError=new Error('Design contract violation: '+JSON.stringify({heavyWeightNodes:audit.heavyWeightNodes,svgMissingFontFamily:audit.svgMissingFontFamily})+'. Rebuild the HTML with build_report.py instead of hand-editing it.');
      throw contractError;
    }
    await page.pdf({path:tmp,format:'A4',preferCSSPageSize:true,printBackground:true,displayHeaderFooter:true,headerTemplate:'<span></span>',footerTemplate:`<div style="font-size:8px;color:${tokens.inkTertiary};width:100%;text-align:center"><span class="pageNumber"></span> / <span class="totalPages"></span></div>`});
  }catch(error){
    if(contractError||contentPhase)throw contractError||error;
    fallbackReason=String(error.message||error);mode='browser-cli';if(browser){await browser.close();browser=null;}
    const executable=browserCandidates(arg('--browser')).find(fs.existsSync);
    if(!executable)throw new Error('Playwright export failed and no local Edge/Chrome fallback was found: '+fallbackReason);
    fallbackProfile=fs.mkdtempSync(path.join(os.tmpdir(),'yingmi-pdf-'));
    const result=spawnSync(executable,[`--user-data-dir=${fallbackProfile}`,'--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND','--headless=new','--disable-gpu','--disable-extensions','--no-first-run','--no-default-browser-check','--no-pdf-header-footer',`--print-to-pdf=${tmp}`,pathToFileURL(sourcePath).href],{encoding:'utf8',timeout:90000,windowsHide:true});
    if(result.error||result.status!==0||!waitForFile(tmp))throw new Error('Browser fallback failed: '+String(result.error?.message||result.stderr||result.status));
  }
  const bytes=pdfBytes(tmp);if(fs.existsSync(dest))fs.unlinkSync(dest);fs.renameSync(tmp,dest);
  const warnings=[];
  if(fallbackReason)warnings.push(`Playwright unavailable; used installed browser fallback. ${fallbackReason}`);
  if(!audit)warnings.push('Browser fallback: font audit and page numbers unavailable; inspect PDF before delivery.');
  else{
    if(!audit.sansFont.resolved)warnings.push('No font from the body stack is installed; text fell back to a generic sans-serif.');
    else if(audit.sansFont.index>1)warnings.push(`Body text rendered with ${audit.sansFont.resolved}: neither PingFang SC nor Microsoft YaHei is installed here, so glyph shapes differ from a Windows/macOS export.`);
    if(!audit.numberFont.resolved)warnings.push('No font from the number stack is installed; figures fell back to a generic sans-serif.');
  }
  console.log(JSON.stringify({ok:true,file:dest,bytes:bytes.length,mode,audit,warnings}));
}catch(error){console.error(JSON.stringify({ok:false,error:String(error.message||error)}));process.exitCode=1;}
finally{if(browser)await browser.close();if(fallbackProfile)fs.rmSync(fallbackProfile,{recursive:true,force:true,maxRetries:4,retryDelay:200});}
