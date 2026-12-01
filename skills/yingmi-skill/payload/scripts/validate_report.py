#!/usr/bin/env python3
"""Validate source links and structure; browser/PDF visual review is still required."""
import argparse,json,re,sys
sys.dont_write_bytecode=True  # keep the delivered package free of a __pycache__ directory
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlparse, unquote
from build_report import validate_report, report_warnings, prepare_report, KIT

class Audit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.errors=[];self.ids=[];self.internal_links=[];self.chart_ids=[];self.static_svgs=0;self.scripts=0
        self.citation_links=0;self.section_count=0;self.meta={}
        self.paragraphs=[];self.pieces=None;self.skipped=0
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:self.ids.append(a['id'])
        if tag=='meta' and a.get('name'):self.meta[a['name']]=a.get('content','')
        if tag in {'script','style','template'}:self.skipped+=1
        if tag=='script':self.scripts+=1
        classes=a.get('class','').split()
        if 'chart' in classes:self.chart_ids.append(a.get('id'))
        if tag=='svg' and 'chart-svg' in classes:self.static_svgs+=1
        if 'section' in classes:self.section_count+=1
        if tag=='p' and not self.skipped:self.pieces=[]
        if tag=='a':
            href=a.get('href','')
            if href.startswith('#'):
                self.internal_links.append(unquote(href[1:]))
                if href.startswith('#source-'):self.citation_links+=1
            else:
                u=urlparse(href)
                if u.scheme not in {'http','https'} or not u.netloc or u.username or u.password:
                    self.errors.append('invalid external source link')
        if tag in {'img','script','iframe','object','embed','link','source','video','audio'}:
            for k in ('src','href','data','srcset'):
                if a.get(k) and not a[k].startswith('data:'):self.errors.append(f'non-embedded resource: {tag}.{k}')
        if tag in {'iframe','object','embed','form'}:self.errors.append('unsupported active element: '+tag)
        if any(k.lower().startswith('on') for k in a):self.errors.append('inline event handler')
    def handle_endtag(self,tag):
        if tag=='p' and self.pieces is not None:
            self.paragraphs.append(''.join(self.pieces));self.pieces=None
        if tag in {'script','style','template'}:self.skipped=max(0,self.skipped-1)
    def handle_data(self,value):
        if not self.skipped and self.pieces is not None:self.pieces.append(value)

def check_html(content):
    p=Audit();p.feed(content);errors=p.errors;warnings=[]
    if len(p.ids)!=len(set(p.ids)):errors.append('duplicate element ids')
    for target in set(p.internal_links):
        if not target or target not in p.ids:errors.append('missing internal citation target: '+target)
    source_style=p.meta.get('yingmi-source-style','detailed')
    if source_style not in {'compact','detailed'}:errors.append('unsupported source style')
    if source_style=='detailed' and not p.citation_links:errors.append('detailed source style requires clickable citations')
    if 'yingmi-report-version' not in p.meta:errors.append('missing report version')
    if p.meta.get('yingmi-chart-rendering')!='static-svg':errors.append('report must declare static SVG chart rendering')
    interaction=p.meta.get('yingmi-chart-interaction')
    if interaction not in {None,'progressive'}:errors.append('unsupported chart interaction mode')
    # Charts stay readable without scripts, so the one inline enhancement layer is allowed only
    # when the report declares it; anything else still counts as depending on runtime JavaScript.
    if p.scripts and interaction!='progressive':errors.append('public report must not require runtime JavaScript')
    scripts=re.findall(r'<script[^>]*>(.*?)</script>',content,re.S|re.I)
    trusted=(KIT/'templates/chart-interaction.js').read_text(encoding='utf-8').strip()
    if any(script.strip()!=trusted for script in scripts):errors.append('untrusted inline script')
    if p.scripts>1:errors.append('report must carry only the built-in inline interaction script')
    if re.search(r'<(?:summary|p|div)[^>]*>\s*组件与字体许可',content):
        errors.append('technical notices are exposed in the report reading area')
    styles='\n'.join(re.findall(r'<style[^>]*>(.*?)</style>',content,re.S|re.I))
    if '@import' in styles:errors.append('external CSS import')
    for url in re.findall(r'url\((.*?)\)',styles,re.S|re.I):
        if not url.strip(' \"\'').startswith('data:'):errors.append('non-embedded CSS resource')
    if len(p.chart_ids)!=p.static_svgs:errors.append('chart container/static SVG mismatch')
    for i,paragraph in enumerate(p.paragraphs,1):
        if len(paragraph)>240:warnings.append(f'long visible paragraph #{i}; review readability')
    if not p.chart_ids and p.section_count>=4 and not p.meta.get('visualization-note'):
        warnings.append('multi-section report has no chart; review usefulness of visualization, not a mandatory chart quota')
    return {'ok':not errors,'errors':errors,'warnings':warnings,'chart_count':len(p.chart_ids),'static_svg_count':p.static_svgs,
            'clickable_citations':p.citation_links,
            'scope':'static links, structure and readability prompts only; inspect actual charts, narrow screen and PDF'}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('path');args=ap.parse_args()
    try:
        p=Path(args.path);data=p.read_text(encoding='utf-8-sig')
        if p.suffix.lower()=='.json':
            report=prepare_report(json.loads(data));validate_report(report)
            result={'ok':True,'warnings':report_warnings(report),'scope':'input contract, not source truth validation'}
        else:result=check_html(data)
    except Exception as e:result={'ok':False,'errors':[str(e)]}
    print(json.dumps(result,ensure_ascii=False));return 0 if result['ok'] else 1
if __name__=='__main__':sys.exit(main())
