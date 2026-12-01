#!/usr/bin/env python3
"""Build matching MD/standalone HTML from source-attributed report data. No network."""
from __future__ import annotations
import argparse, base64, html, json, math, re, sys
sys.dont_write_bytecode = True
from pathlib import Path
from urllib.parse import urlparse, quote
sys.path.insert(0,str(Path(__file__).resolve().parent))
from report_integrity import prepare_report, editorial_warnings, client_evidence_errors

KIT = Path(__file__).resolve().parent.parent
REPORT_VERSION = '3.3.0'
DISCLAIMER_VERSION = '2026-09-04'
DISCLAIMERS = {
    'research': '本材料基于公开信息和文中所示日期，仅用于一般研究与信息参考，不构成针对任何个人的投资建议；历史表现不代表未来。',
    'planning': '本规划基于用户提供的信息、已核验数据及文中假设，仅供规划参考，不构成投资、保险、税务或法律建议；结果会随信息和假设变化。',
    'allocation': '本方案基于已确认的目标、期限、流动性、风险测评和损失承受约束，仅供配置讨论，不构成交易指令；历史表现和模拟结果不代表未来，实施前仍须完成组织规定的适当性与交易规则核验。',
    'product': '本材料仅用于说明产品事实、规则与风险，不构成产品推荐或交易建议；历史业绩和产品目标不代表未来，具体适配与交易结果以完整客户信息、适当性流程及实际交易时点规则为准。',
}
LEGACY_DISCLAIMERS_BY_SKILL = {
    'family-wealth-planning': 'planning',
    'advisor-allocation': 'allocation',
    'advisor-product-communication': 'product',
}
UNITS = {
    'percent':'%', 'yuan':'元', 'wan_yuan':'万元',
    'currency_cny':'元', 'currency_usd':'美元', 'currency_hkd':'港元',
    'shares':'份', 'calendar_days':'个自然日', 'trading_days':'个交易日',
    'index_points':'点', 'people':'人', 'number':'', 'months':'个月',
    'years':'年', 'score':'分', 'ratio':'', 'level':'级'
}
CLAIM_TYPES = {'fact','attributed_view','analysis','scenario','illustration','unknown','limitation'}
EVIDENCE_STATUSES = {'confirmed','observed','attributed','analysis','hypothesis','conflict','insufficient'}
BRANDS = {'yingmi':'盈米', 'qieman':'且慢', 'co-brand':'盈米 · 且慢'}
SOURCE_KINDS = {'api':'接口数据', 'web':'公开资料', 'user':'用户提供', 'derived':'派生计算', 'other':'资料来源'}
SKILL_EYEBROWS = {
    'fund-analysis': '基金研究',
    'strategy-analysis': '策略研究',
    'portfolio-analysis': '组合分析',
    'market-analysis': '市场研究',
    'fund-screener': '基金筛选',
    'family-wealth-planning': '家庭财富规划',
    'advisor-allocation': '资产配置',
    'advisor-client-insights': '客户服务',
    'advisor-content-studio': '投教与内容',
    'advisor-product-communication': '产品说明',
}

def require(condition, message):
    if not condition: raise ValueError(message)

def text(value, label):
    require(isinstance(value, str) and bool(value.strip()), f'{label} must be non-empty text')
    return value

def finite(value):
    return not isinstance(value, bool) and isinstance(value, (int,float)) and math.isfinite(value)

def disclaimer_id_for_build(data):
    configured=data.get('disclaimer_id')
    if configured: return configured
    if data.get('schema_version') in {'1.0','1.1'} and data.get('audience','client')=='client':
        return LEGACY_DISCLAIMERS_BY_SKILL.get(data.get('skill'),'research')
    return None

def reject_client_internal_content(value,path='report'):
    """Reject internal implementation details anywhere in a client report input."""
    tool_name=re.compile(r'\b(?:BatchGet|Get|Search|Analyze|Render|Filter|Guess|MonteCarlo|MeetController)[A-Z][A-Za-z0-9]*\b')
    lower_camel_tool=re.compile(r'\b(?:get|search|filter|analyze|render|guess)[A-Z][A-Za-z0-9]*\b')
    hyphen_tool=re.compile(r'\b(?:fund-recovery-ability|fund-equity-position|fund-sector-preference)\b',re.I)
    schema_field=re.compile(r'\b(?:schema_version|source_ids|claim_type|evidence_status|disclaimer_id|source_style|based_on|risk_notes|metrics|risk_mapping_code)\b')
    sensitive_key=re.compile(r'credential|token|secret|password',re.I)
    internal_key=re.compile(r'^(?:debug_retry_log|internal_account_id|risk_mapping_code)$',re.I)
    if isinstance(value,dict):
        for key,item in value.items():
            key_text=str(key)
            key_tool=tool_name.search(key_text)
            require(key_tool is None,f'client content contains MCP tool name {key_tool.group(0) if key_tool else ""}: {path}')
            require(not sensitive_key.search(key_text),f'client content contains credential field: {path}.{key_text}')
            require(not internal_key.search(key_text),f'client content contains internal field {key_text}: {path}.{key_text}')
            require(key_text.lower()!='operationid',f'client content contains operationId: {path}.{key_text}')
            require('/api/' not in key_text.lower(),f'client content contains /api/: {path}.{key_text}')
            reject_client_internal_content(item,path+'.'+key_text)
    elif isinstance(value,list):
        for index,item in enumerate(value):
            reject_client_internal_content(item,f'{path}[{index}]')
    elif isinstance(value,str):
        require(not re.search(r'已注入.{0,30}声明|内部接口名称不在|公开资料仅在存在真实链接|不混入本图|同一组柱子只比较|先看清楚.{0,60}再讨论',value),'client content contains production instructions: '+path)
        match=tool_name.search(value) or lower_camel_tool.search(value) or hyphen_tool.search(value)
        require(match is None,f'client content contains MCP tool name {match.group(0) if match else ""}: {path}')
        field=schema_field.search(value)
        require(field is None,f'client content contains schema field {field.group(0) if field else ""}: {path}')
        require(re.search(r'\boperation\s*id\b|\boperationId\b',value,re.I) is None,f'client content contains operationId: {path}')
        require('/api/' not in value.lower(),f'client content contains /api/: {path}')

def bar_semantics_are_comparable(chart):
    """Conservatively detect bars that mix distinct financial measurement meanings."""
    content=' '.join(chart.get('labels',[])+[series.get('name','') for series in chart.get('series',[])])
    categories=set()
    patterns={
        'drawdown':r'最大回撤|回撤',
        'volatility':r'年化波动率|波动率|波动',
        'sharpe':r'夏普比率|夏普',
        'annual_return':r'年化收益|年收益率',
        'cumulative_return':r'累计收益|区间收益',
        'short_return':r'(?:日|周|月|季度)收益',
    }
    for category,pattern in patterns.items():
        if re.search(pattern,content,re.I): categories.add(category)
    for match in re.finditer(r'近\s*(\d+)\s*(日|周|月|季度|年)收益',content,re.I):
        categories.add('period_return:'+match.group(1)+match.group(2))
    return len(categories)<=1

def validate_report(data):
    require(isinstance(data, dict), 'report must be one object')
    require(data.get('schema_version') in {'1.0','1.1','1.2','1.3'}, 'schema_version must be 1.0, 1.1, 1.2 or 1.3')
    schema_12=data['schema_version'] in {'1.2','1.3'}
    for key in ('title','as_of'): text(data.get(key),key)
    for key in ('generated_at','visualization_note'):
        if key in data: text(data[key],key)
    require(data.get('brand','yingmi') in BRANDS, 'unsupported brand')
    require(data.get('audience','client') in {'client','advisor'}, 'audience must be client/advisor')
    require(data.get('source_style','compact') in {'compact','detailed'}, 'source_style must be compact/detailed')
    if 'disclaimer_id' in data:
        require(data['disclaimer_id'] in DISCLAIMERS, 'disclaimer_id must be research, planning, allocation or product')
    if schema_12 and data.get('audience','client')=='client':
        require(data.get('disclaimer_id') in DISCLAIMERS, 'schema 1.2 client report requires disclaimer_id')
    if 'skill' in data: require(data['skill'] in SKILL_EYEBROWS, 'unsupported report skill')
    if 'eyebrow' in data: text(data['eyebrow'], 'eyebrow')
    require(isinstance(data.get('demo',False),bool), 'demo must be boolean')
    require(isinstance(data.get('confidential',False),bool), 'confidential must be boolean')
    require(isinstance(data.get('sources'),list) and data['sources'], 'sources are required')
    ids=set()
    for s in data['sources']:
        require(isinstance(s,dict),'source must be an object')
        for k in ('id','label','as_of'): text(s.get(k),'source.'+k)
        require(s['id'] not in ids,'duplicate source id'); ids.add(s['id'])
        require(s.get('kind','other') in SOURCE_KINDS,'unsupported source.kind')
        if s.get('url'):
            u=urlparse(s['url']);require(u.scheme in {'http','https'} and bool(u.netloc),'source url must be http(s)')
            require(not u.username and not u.password,'source url must not contain credentials')
        if 'method' in s: text(s['method'],'source.method')
    for s in data['sources']:
        if 'based_on' in s or s.get('kind') == 'derived':
            refs=s.get('based_on')
            require(isinstance(refs,list) and refs and all(isinstance(x,str) and x in ids and x!=s['id'] for x in refs),'source.based_on requires other existing source ids')
        if s.get('kind') == 'derived': text(s.get('method'),'derived source.method')
    def sourced(obj,label):
        require(isinstance(obj,dict),label+' must be an object')
        refs=obj.get('source_ids')
        require(isinstance(refs,list) and refs and all(isinstance(x,str) and x in ids for x in refs),label+' requires existing source_ids')
    def claim_metadata(obj,label,required=schema_12):
        for field,allowed in (('claim_type',CLAIM_TYPES),('evidence_status',EVIDENCE_STATUSES)):
            if required or field in obj:
                require(obj.get(field) in allowed,label+'.'+field+' is required and must be valid')
    def sourced_text(obj,label):
        sourced(obj,label);text(obj.get('text'),label+'.text');claim_metadata(obj,label)
    def items(value,label):
        require(isinstance(value,list),label+' must be a list')
        for item in value:
            sourced_text(item,label+' item')
    audience=data.get('audience','client')
    summary=data.get('summary')
    require(isinstance(summary,dict),'summary is required');sourced_text(summary,'summary')
    items(summary.get('points',[]),'summary.points')
    require(isinstance(data.get('risk_notes'),list) and data['risk_notes'],'risk_notes must be non-empty')
    for r in data['risk_notes']:
        if schema_12:
            require(isinstance(r,dict),'schema 1.2 risk note must be an object')
            text(r.get('text'),'risk note.text');claim_metadata(r,'risk note')
            if 'source_ids' in r: sourced(r,'risk note')
            if r.get('claim_type') in {'fact','attributed_view','analysis','scenario','limitation'}:
                sourced(r,r.get('claim_type')+' risk note');text(r.get('as_of'),r.get('claim_type')+' risk note.as_of')
            elif 'as_of' in r:
                text(r.get('as_of'),'risk note.as_of')
        else:
            text(r,'risk note')
    metrics=data.get('metrics',[]);require(isinstance(metrics,list),'metrics must be a list')
    for m in metrics:
        require(isinstance(m,dict),'metric must be object');text(m.get('label'),'metric.label');sourced(m,'metric');text(m.get('as_of'),'metric.as_of')
        require(m.get('priority','primary') in {'primary','secondary'},'metric.priority must be primary/secondary')
        if 'group' in m: text(m['group'],'metric.group')
        require(m.get('unit') in UNITS,'metric has unsupported unit')
        if '夏普' in m['label']: require(m.get('unit')=='ratio','Sharpe ratio must use unit=ratio, not score')
        if '风险等级' in m['label']: require(m.get('unit')=='level','risk grade must use unit=level')
        d=m.get('decimals',2);require(isinstance(d,int) and not isinstance(d,bool) and 0<=d<=6,'decimals must be 0..6')
        require('value' in m,'metric.value is required')
        if m['value'] is None: text(m.get('missing_reason'),'missing_reason')
        else: require(finite(m['value']),'metric.value must be finite number or null')
    sections=data.get('sections',[]);require(isinstance(sections,list),'sections must be a list')
    for i,s in enumerate(sections):
        require(isinstance(s,dict),'section must be object');text(s.get('title'),'section.title')
        require(s.get('role','main') in {'main','appendix'},'section.role must be main/appendix')
        items(s.get('bullets',[]),'section.bullets')
        if 'takeaway' in s:
            sourced_text(s['takeaway'],'takeaway')
        if 'comparison' in s:
            columns=s['comparison']
            require(isinstance(columns,list) and 2<=len(columns)<=3,'comparison requires 2 or 3 columns')
            for col in columns:
                require(isinstance(col,dict),'comparison column must be object');text(col.get('title'),'comparison.title')
                items(col.get('items'),'comparison.items');require(col['items'],'comparison.items must not be empty')
        paragraphs=s.get('paragraphs',[]);require(isinstance(paragraphs,list),'paragraphs must be a list')
        for p in paragraphs:
            sourced_text(p,'paragraph')
        if 'table' in s:
            t=s['table'];require(isinstance(t,dict),'table must be object');sourced(t,'table');text(t.get('as_of'),'table.as_of')
            cols=t.get('columns');require(isinstance(cols,list) and cols and all(isinstance(c,str) and c for c in cols),'table columns required')
            require(isinstance(t.get('rows'),list) and t['rows'],'table rows required')
            for row in t['rows']:
                require(isinstance(row,list) and len(row)==len(cols),'table row width mismatch')
                require(all(v is None or isinstance(v,str) or finite(v) for v in row),'table cell must be text/number/null')
                if audience=='client':
                    require(not any(isinstance(v,str) and re.search(r'https?://',v,re.I) for v in row),'do not place raw URLs in client-facing table cells; use a source URL instead')
        if 'chart' in s:
            c=s['chart'];require(isinstance(c,dict),'chart must be object');sourced(c,'chart');text(c.get('as_of'),'chart.as_of');text(c.get('title'),'chart.title')
            require(c.get('type') in {'line','bar','donut','heatmap'},'unsupported chart type')
            if c.get('type')=='bar':
                require(bar_semantics_are_comparable(c),'bar chart contains semantically incomparable measures')
            if 'y_axis_scale' in c:
                require(c['type']=='line' and c['y_axis_scale'] in {'zero','data','drawdown'},'y_axis_scale is only supported for line charts')
                if c['y_axis_scale']=='data': text(c.get('note'),'data-scaled line chart requires an explicit axis note')
            require(c.get('unit') in UNITS,'chart.unit is required')
            labels=c.get('labels');require(isinstance(labels,list) and labels and all(isinstance(x,str) and x for x in labels),'chart labels required')
            require(len(labels)==len(set(labels)),'chart labels must be unique')
            series=c.get('series');require(isinstance(series,list) and series,'chart series required')
            for row in series:
                text(row.get('name'),'series.name');vals=row.get('values');require(isinstance(vals,list) and len(vals)==len(labels),'chart series length mismatch')
                require(all(v is None or finite(v) for v in vals),'chart values must be finite or null')
                require(any(v is not None for v in vals),'empty series has no evidence to chart')
            if c.get('y_axis_scale')=='drawdown':
                require(c['unit']=='percent' and all(v is None or -1<=v<=0 for row in series for v in row['values']),'drawdown must contain values in [-1,0]')
            if c['type']=='donut':
                require(len(series)==1,'donut requires one series')
                vals=series[0]['values'];require(all(v is not None and v>=0 for v in vals) and sum(vals)>0,'donut requires nonnegative complete data')
                if c['unit']=='percent': require(abs(sum(vals)-1)<1e-6,'donut percentages must sum to 1; do not silently normalize')
            if c['type']=='heatmap':
                require(c['unit']=='number','correlation heatmap unit must be number')
                require(len(series)==len(labels) and [x['name'] for x in series]==labels,'heatmap must be a square correlation matrix with matching labels')
                for y,row in enumerate(series):
                    for x,v in enumerate(row['values']):
                        require(v is None or -1<=v<=1,'correlation out of range')
                        other=series[x]['values'][y]
                        require((v is None and other is None) or (v is not None and other is not None and abs(v-other)<1e-6),'correlation matrix must be symmetric')
            if 'asset_keys' in c:
                allowed={'equity','fixedIncome','overseasEquity','overseasFixedIncome','commodity','cash'}
                require(len(c['asset_keys'])==len(labels) and all(k in allowed for k in c['asset_keys']),'invalid asset color keys')
        if 'image' in s:
            im=s['image'];require(isinstance(im,dict),'image must be object');text(im.get('path'),'image.path');text(im.get('caption'),'image.caption');sourced(im,'image');text(im.get('as_of'),'image.as_of')
    if audience=='client':
        reject_client_internal_content(data)
        errors=client_evidence_errors(data)
        require(not errors,' | '.join(errors))
    require(isinstance(data.get('chart_interaction',True),bool),'chart_interaction must be boolean')
    require(isinstance(data.get('data_scopes',[]),list),'data_scopes must be a list')
    for scope in data.get('data_scopes',[]):
        text(scope.get('label'),'data scope.label');text(scope.get('as_of'),'data scope.as_of')
    return data

def report_warnings(data):
    """Editorial prompts, not factual judgements or mandatory chart quotas."""
    warnings=[]
    if data.get('schema_version') in {'1.0','1.1'}:
        warnings.append('旧版报告输入仍可读取；请迁移到1.3以启用完整内容治理。')
    if len(data['summary']['text'])>160:
        warnings.append('summary.text is long; use a short conclusion and sourced summary.points')
    if len(data['summary'].get('points',[]))>3:
        warnings.append('summary has more than 3 points; review first-screen priorities')
    primary=[m for m in data.get('metrics',[]) if m.get('priority','primary')=='primary']
    if len(primary)>6:
        warnings.append('more than 6 primary metrics; review grouping or secondary priority')
    if len(data.get('metrics',[]))>10:
        warnings.append('more than 10 metrics; review whether each one changes a judgement')
    main_sections=[s for s in data.get('sections',[]) if s.get('role','main')=='main']
    if len(main_sections)>6:
        warnings.append('more than 6 main sections; review whether detail belongs in appendices')
    for section in data.get('sections',[]):
        table=section.get('table')
        if table and len(table.get('rows',[]))>12 and section.get('role','main')=='main':
            warnings.append('long table in '+section['title']+'; consider an appendix for the complete list')
        for p in section.get('paragraphs',[]):
            if len(p['text'])>240:
                warnings.append('long paragraph in '+section['title']+'; consider sourced bullets, a table or comparison')
    chart_count=sum('chart' in s for s in data.get('sections',[]))
    if not chart_count and len(data.get('sections',[]))>=4 and not data.get('visualization_note'):
        warnings.append('multi-section report has no chart; review whether available data supports a useful chart, or record visualization_note')
    if data.get('generated_at') and data['generated_at']==data['as_of']:
        warnings.append('generated_at equals as_of; confirm this is the actual data date, not a copied generation date')
    def strings(value):
        if isinstance(value,str): yield value
        elif isinstance(value,list):
            for item in value: yield from strings(item)
        elif isinstance(value,dict):
            for key,item in value.items():
                if key not in {'url','id','source_ids','based_on','method','path'}: yield from strings(item)
    all_text='\n'.join(strings({'summary':data.get('summary',{}),'sections':data.get('sections',[])}))
    promotional=('稳健收益','收益可观','回撤可控','安全垫充足','集中度适中','优质资产','放心持有')
    hit=[word for word in promotional if word in all_text]
    if hit: warnings.append('review potentially promotional wording: '+', '.join(hit))
    if re.search(r'(因此|从而|导致|源于|主要因为|得益于)',all_text):
        warnings.append('causal language detected; retain only when the cited evidence directly supports the causal claim')
    comparison='\n'.join(strings([s.get('comparison',[]) for s in data.get('sections',[])]))
    if re.search(r'\d+(?:\.\d+)?\s*%|年化\s*\d|回撤\s*\d',comparison):
        warnings.append('numeric suitability threshold detected; remove it unless the threshold is an explicit sourced rule')
    if data.get('audience','client')=='client' and sum(s.get('kind')=='web' for s in data.get('sources',[]))>3:
        warnings.append('more than 3 web sources in a client report; keep only representative, decision-useful public materials')
    warnings.extend(editorial_warnings(data))
    return list(dict.fromkeys(warnings))

def fmt(value,unit='number',decimals=2):
    if value is None: return '暂无数据'
    value=value*100 if unit=='percent' else value
    return f'{value:,.{decimals}f}'+UNITS[unit]

def esc(v): return html.escape(str(v),quote=True)
def md(v):
    value=html.escape(str(v),quote=False)
    return re.sub(r'([\\`*{}\[\]()#+!|])',r'\\\1',value).replace('\n','<br>')

def safe_json(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026').replace('\u2028','\\u2028').replace('\u2029','\\u2029')

def citation(obj,sources,html_mode=False,enabled=True):
    if not enabled: return ''
    numbers={key:i for i,key in enumerate(sources,1)}
    refs=[]
    for key in dict.fromkeys(obj['source_ids']):
        n=numbers[key]
        if html_mode:
            label=f'来源 {n}：{sources[key]["label"]}'
            refs.append(f'<a href="#source-{n}" aria-label="{esc(label)}" title="{esc(label)}">[{n}]</a>')
        else: refs.append(f'[[{n}]](#source-{n})')
    return '<sup class="citation">'+''.join(refs)+'</sup>' if html_mode else ' '.join(refs)

def dated_citation(obj,sources,html_mode=False,enabled=True):
    date='数据截至 '+obj['as_of']+' ' if obj.get('as_of') else ''
    return (esc(date) if html_mode else date)+citation(obj,sources,html_mode,enabled)

def sourced_html(obj,sources,show_citations=True):
    value=obj['text']
    if not show_citations: return esc(value)
    # Keep the last characters with their footnotes, rather than leaving a footnote-only line.
    split=max(0,len(value)-2)
    return esc(value[:split])+'<span class="citation-tail">'+esc(value[split:])+citation(obj,sources,True)+'</span>'

def chart_table(c):
    return {'columns':['时间 / 类别']+[s['name'] for s in c['series']], 'rows':[[x]+[fmt(s['values'][i],c['unit']) for s in c['series']] for i,x in enumerate(c['labels'])]}

def chart_number(value,unit):
    return value*100 if unit=='percent' else value

def svg_text(x,y,value,fill,size=12,anchor='middle',weight=400,rotate=None,numeric=False,extra=''):
    """Numeric labels carry class="num" so the report number font stack applies inside charts."""
    transform=f' transform="rotate({rotate} {x} {y})"' if rotate is not None else ''
    cls=' class="num"' if numeric else ''
    return f'<text{cls} x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{size}" font-weight="{weight}" fill="{fill}"{transform}{extra}>{esc(value)}</text>'

def nice_range(values,include_zero=False,upper_zero=False):
    lo=min(values);hi=max(values)
    if include_zero: lo=min(lo,0);hi=max(hi,0)
    if upper_zero: hi=0
    span=hi-lo
    if span<1e-12:
        if upper_zero:return -1,0
        span=max(abs(hi)*.2,1);lo-=span/2;hi+=span/2
    rough=span/4
    power=10**math.floor(math.log10(rough))
    step=next(x*power for x in (1,2,2.5,5,10) if x*power>=rough)
    low=math.floor(lo/step+1e-10)*step
    high=math.ceil(hi/step-1e-10)*step
    if include_zero and min(values)>=0:low=0
    if include_zero and max(values)<=0:high=0
    if upper_zero:high=0
    if high <= low: return (0,1) if include_zero else (-1,0)
    return low,high

def axis_ticks(lo,hi):
    rough=(hi-lo)/4; power=10**math.floor(math.log10(rough))
    step=next(x*power for x in (1,2,2.5,5,10) if x*power>=rough)
    ticks=[];value=math.ceil(lo/step-1e-9)*step
    while value<=hi+step*1e-9:
        ticks.append(0.0 if abs(value)<step*1e-9 else value);value+=step
    return ticks

def tint(hex_color,strength):
    raw=hex_color.lstrip('#');rgb=[int(raw[i:i+2],16) for i in (0,2,4)];strength=max(0,min(1,strength))
    return '#'+''.join(f'{round(255+(channel-255)*strength):02X}' for channel in rgb)

MAX_TICK_POOL=120

def render_chart_svg(c,tokens):
    """Render deterministic, script-free SVG so HTML and PDF share one layout.

    Every colour comes from tokens.json (or a token-to-white tint) and the SVG root keeps a
    font-family attribute, so an extracted chart still renders with the report font stack.

    Returns the SVG plus the payload the browser interaction layer reads. The payload carries
    pre-formatted labels and the plot geometry, so the overlay never re-derives a number or a
    coordinate that this renderer already decided.
    """
    width,height=800,310
    geometry=None
    colors=tokens['chart'];asset_colors=tokens['assetColors']
    ink_title=tokens['inkTitle'];ink=tokens['ink'];ink_soft=tokens['inkSecondary'];card=tokens['card']
    palette=[asset_colors.get(k,colors[i%len(colors)]) for i,k in enumerate(c.get('asset_keys',[]))] or colors
    title=esc(c['title']);desc=esc('；'.join(c['labels'][:12]))
    font_stack=tokens['fonts']['sans'].replace('"',"'")
    parts=[f'<svg class="chart-svg" font-family="{font_stack}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="{c["id"]}-title {c["id"]}-desc" xmlns="http://www.w3.org/2000/svg">',f'<title id="{c["id"]}-title">{title}</title><desc id="{c["id"]}-desc">{desc}</desc>']
    if c['type']=='donut':
        vals=[chart_number(v,c['unit']) for v in c['series'][0]['values']]
        total=sum(vals);cx,cy,r,stroke=250,140,92,34;boundary_stroke=stroke+8;circ=2*math.pi*r;offset=0
        parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{tokens["dividerBlueSoft"]}" stroke-width="{boundary_stroke}"/>')
        for i,(label,value) in enumerate(zip(c['labels'],vals)):
            dash=circ*value/total
            slice_attrs=f'stroke-dasharray="{dash:.2f} {circ-dash:.2f}" stroke-dashoffset="{-offset:.2f}" transform="rotate(-90 {cx} {cy})"'
            parts.append(f'<circle data-slice="{i}" cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{palette[i%len(palette)]}" stroke-width="{stroke}" {slice_attrs}/>')
            offset+=dash
        parts.append(svg_text(cx,cy-2,'资产结构',ink_title,size=15,weight=600))
        parts.append(svg_text(cx,cy+22,fmt(sum(c['series'][0]['values']),c['unit'],0),ink_title,size=20,weight=600,numeric=True))
        for i,(label,value) in enumerate(zip(c['labels'],c['series'][0]['values'])):
            col=i%2;row=i//2;x=500+col*220;y=78+row*46;color=palette[i%len(palette)]
            parts.append(f'<rect x="{x}" y="{y-13}" width="13" height="13" rx="3" fill="{color}" stroke="{ink_soft}" stroke-width="1"/>')
            parts.append(svg_text(x+22,y-2,label,ink,size=12,anchor='start'))
            parts.append(svg_text(x+22,y+17,fmt(value,c['unit'],2),ink_title,size=14,anchor='start',weight=600,numeric=True))
    elif c['type']=='heatmap':
        n=len(c['labels']);left,top,size=270,16,260;cell=size/max(n,1)
        for y,row in enumerate(c['series']):
            for x,value in enumerate(row['values']):
                strength=0
                if value is None: color=tokens['dividerBlueSoft'];label='—'
                else:
                    strength=abs(value);base=tokens['brand'] if value>=0 else tokens['error'];label=f'{value:.2f}'
                    color=tint(base,0.18+0.75*strength)
                # Deep cells need reversed text, otherwise the correlation is unreadable.
                parts.append(f'<rect data-cell="{x},{y}" x="{left+x*cell:.1f}" y="{top+y*cell:.1f}" width="{cell:.1f}" height="{cell:.1f}" fill="{color}" stroke="{ink_soft}" stroke-width="1" vector-effect="non-scaling-stroke"/>')
                if cell>=34: parts.append(svg_text(left+(x+.5)*cell,top+(y+.58)*cell,label,card if strength>0.55 else ink_title,size=12,numeric=True))
        for i,label in enumerate(c['labels']):
            parts.append(svg_text(left+(i+.5)*cell,top+size+22,label,ink_soft,size=12))
            parts.append(svg_text(left-8,top+(i+.58)*cell,label,ink_soft,size=12,anchor='end'))
    else:
        left,right,top,bottom=62,48,16,76 if len(c['series'])>1 else 48;plot_w=width-left-right;plot_h=height-top-bottom
        # Clipping the plot layer keeps an expanded series off the y scale and the legend.
        parts.append(f'<defs><clipPath id="{c["id"]}-plot"><rect x="{left}" y="{top-10}" width="{plot_w}" height="{plot_h+20}"/></clipPath></defs>')
        values=[chart_number(v,c['unit']) for series in c['series'] for v in series['values'] if v is not None]
        # A bar length and an explicit zero baseline both mean the y scale must stay anchored at 0,
        # so the interaction layer knows not to rescale it while zoomed.
        zero_based=c['type']=='bar' or c.get('y_axis_scale')=='zero'
        lo,hi=nice_range(values,include_zero=zero_based,upper_zero=c.get('y_axis_scale')=='drawdown')
        label_step=max(1,math.ceil((len(c['labels'])-1)/5))
        geometry={'left':left,'right':right,'top':top,'bottom':bottom,'width':width,'height':height,'lo':lo,'hi':hi,'labelStep':label_step,'zeroBased':zero_based,'upperZero':c.get('y_axis_scale')=='drawdown'}
        def px(i): return left+(i+.5)*plot_w/max(len(c['labels']),1) if c['type']=='bar' else left+i*plot_w/max(len(c['labels'])-1,1)
        def py(v): return top+(hi-v)*plot_h/(hi-lo)
        # The y scale is the reader's reference frame: it lives outside the plot layer, so zooming
        # the series along the time axis never pushes the scale off screen.
        parts.append('<g class="chart-grid">')
        for value in reversed(axis_ticks(lo,hi)):
            y=py(value)
            weight='1.2' if abs(value)<1e-10 else '.6'
            parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" stroke="{tokens["chartGrid"]}" stroke-width="{weight}" vector-effect="non-scaling-stroke"/>')
            label=f'{value:g}%' if c['unit']=='percent' else f'{value:g}'
            parts.append(svg_text(left-10,y+4,label,ink_soft,size=13,anchor='end',numeric=True))
        parts.append('</g>')
        # Ticks beyond the built density are emitted hidden. Without script (and in print) the axis
        # is exactly the sparse one below; the zoom layer reveals the finer ones as it expands.
        pool_step=max(1,math.ceil(len(c['labels'])/MAX_TICK_POOL))
        parts.append('<g class="chart-xaxis">')
        for i,label in enumerate(c['labels']):
            built=(i%label_step==0 and (i==0 or len(c['labels'])-1-i>=label_step/2)) or i==len(c['labels'])-1
            if not built and i%pool_step: continue
            extra=f' data-i="{i}"'+('' if built else ' data-dense="1" visibility="hidden"')
            display_label=label[:7] if re.fullmatch(r'\d{4}-\d{2}-\d{2}',label) and len(c['labels'])>20 else label
            parts.append(svg_text(px(i),top+plot_h+25,display_label,ink_soft,size=13,extra=extra))
        parts.append('</g>')
        parts.append(f'<g clip-path="url(#{c["id"]}-plot)"><g class="chart-plot">')
        multiseries=len(c['series'])>1
        marker_names=('circle','square','diamond','triangle')
        if c['type']=='bar':
            group_w=plot_w/max(len(c['labels']),1)*0.72;bar_w=group_w/max(len(c['series']),1);zero=py(0)
            for j,series in enumerate(c['series']):
                for i,value in enumerate(series['values']):
                    if value is None: continue
                    val=chart_number(value,c['unit']);y=py(max(val,0));h=abs(py(val)-zero);x=px(i)-group_w/2+j*bar_w
                    parts.append(f'<rect data-bar="{j},{i}" x="{x:.1f}" y="{y:.1f}" width="{max(bar_w-3,2):.1f}" height="{h:.1f}" rx="2" fill="{palette[j%len(palette)]}" stroke="{ink_soft}" stroke-width="1" vector-effect="non-scaling-stroke"/>')
        else:
            for j,series in enumerate(c['series']):
                segments=[];current=[]
                for i,value in enumerate(series['values']):
                    if value is None:
                        if current: segments.append(current);current=[]
                    else: current.append((px(i),py(chart_number(value,c['unit']))))
                if current: segments.append(current)
                for segment in segments:
                    points=' '.join(f'{x:.1f},{y:.1f}' for x,y in segment)
                    dash_pattern='none' if j==0 else f'{3+j*2} {3+j}'
                    encoding=(f' stroke-dasharray="{dash_pattern}"'
                              f' data-series-marker="{marker_names[j%len(marker_names)]}-{j+1}"') if multiseries else ''
                    parts.append(f'<polyline data-series-index="{j}" points="{points}" fill="none" stroke="{palette[j%len(palette)]}" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"{encoding}/>')
                    if len(segment)==1:
                        x,y=segment[0]
                        parts.append(f'<circle data-series-index="{j}" cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{palette[j%len(palette)]}" data-series-marker="{marker_names[j%len(marker_names)]}"/>')
        parts.append('</g></g>')
        parts.append('<g class="chart-legend">')
        for j,series in enumerate(c['series'] if len(c['series'])>1 else []):
            x=left+j*190
            legend_encoding=''
            if c['type']=='line' and multiseries:
                dash_pattern='none' if j==0 else f'{3+j*2} {3+j}'
                legend_encoding=(f' stroke-dasharray="{dash_pattern}"'
                                 f' data-series-marker="{marker_names[j%len(marker_names)]}-{j+1}"')
            parts.append(f'<line data-series-index="{j}" x1="{x}" y1="{height-14}" x2="{x+22}" y2="{height-14}" stroke="{palette[j%len(palette)]}" stroke-width="4" stroke-linecap="round" vector-effect="non-scaling-stroke"{legend_encoding}/>')
            parts.append(svg_text(x+30,height-10,series['name'],ink_soft,size=13,anchor='start'))
        parts.append('</g>')
    parts.append('</svg>')
    payload={'type':c['type'],'title':c['title'],'unit':c['unit'],'labels':c['labels'],
        'series':[{'name':s['name'],'color':palette[j%len(palette)],
                   'values':[None if v is None else chart_number(v,c['unit']) for v in s['values']],
                   'text':[fmt(v,c['unit']) for v in s['values']]} for j,s in enumerate(c['series'])]}
    if geometry: payload['geometry']=geometry
    if c['type']=='donut': payload['colors']=[palette[i%len(palette)] for i in range(len(c['labels']))]
    if c['type']=='heatmap': payload['valueLabel']='相关系数'
    return ''.join(parts),payload

def md_table(t):
    lines=['| '+' | '.join(md(x) for x in t['columns'])+' |','| '+' | '.join('---' for _ in t['columns'])+' |']
    return '\n'.join(lines+['| '+' | '.join(md('暂无数据' if x is None else x) for x in row)+' |' for row in t['rows']])

def html_table(t):
    head=''.join('<th>'+esc(x)+'</th>' for x in t['columns'])
    rows=''.join('<tr>'+''.join('<td>'+esc('暂无数据' if v is None else v)+'</td>' for v in row)+'</tr>' for row in t['rows'])
    return '<div class="table-wrap"><table'+(' class="short-table"' if len(t['rows'])<=6 else '')+'><thead><tr>'+head+'</tr></thead><tbody>'+rows+'</tbody></table></div>'

def image_data(im,asset_dir):
    root=Path(asset_dir).resolve();p=Path(im['path']);p=(root/p).resolve() if not p.is_absolute() else p.resolve()
    require(p==root or root in p.parents,'image must stay within --asset-dir or input directory')
    require(p.is_file() and p.stat().st_size<=10*1024*1024,'image missing or larger than 10 MB')
    mime={'.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp'}.get(p.suffix.lower())
    require(mime is not None,'user images support PNG/JPEG/WebP only')
    raw=p.read_bytes()
    valid=(mime=='image/png' and raw.startswith(b'\x89PNG\r\n\x1a\n')) or (mime=='image/jpeg' and raw.startswith(b'\xff\xd8\xff')) or (mime=='image/webp' and raw[:4]==b'RIFF' and raw[8:12]==b'WEBP')
    require(valid,'image bytes do not match type')
    return 'data:'+mime+';base64,'+base64.b64encode(raw).decode('ascii')

def css_variables(tokens):
    """Expose every token as a CSS variable so stylesheets never hardcode a colour or font stack."""
    def kebab(key): return re.sub(r'(?<!^)(?=[A-Z])','-',key).lower()
    pairs=[(kebab(k),v) for k,v in tokens.items() if isinstance(v,str) and not k.startswith('_')]
    pairs+=[('font-'+kebab(k),v) for k,v in tokens.get('fonts',{}).items()]
    return ':root{'+''.join(f'--{k}:{v};' for k,v in pairs)+'}'

def design_contract_violations(html_text):
    """Load the guard lazily and without leaving a __pycache__ inside the delivered package."""
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from check_report_design_contract import contract_violations
    return contract_violations(html_text=html_text)

def build(data,font_mode='system',asset_dir='.',html_required=True,design_check=True):
    data=prepare_report(data)
    validate_report(data)
    require(font_mode=='system','the public package uses system fonts')
    sources={s['id']:s for s in data['sources']}
    brand=data.get('brand','yingmi')
    tokens=json.loads((KIT/'templates/tokens.json').read_text(encoding='utf-8'))
    detailed=data.get('source_style','compact')=='detailed'
    scopes=data.get('data_scopes') or [{'label':'主要数据','as_of':data['as_of']}]
    scope_dates={x['as_of'] for x in scopes}
    # Keep every original date in input; compact presentation inherits global/section dates.
    def date_note(obj, inherited=None):
        date=obj.get('as_of')
        return ('截至 '+date) if date and (detailed or date not in scope_dates and date!=inherited) else ''
    def refs(obj,html_mode=False):
        return citation(obj,sources,html_mode,enabled=detailed) if obj.get('source_ids') else ''
    def note(obj,inherited=None):
        content=esc(date_note(obj,inherited))+refs(obj,True)
        return '<div class="source-note">'+content+'</div>' if content else ''
    def label(obj):
        return {'scenario':'假设情景：','illustration':'示例：','attributed_view':'公开观点：'}.get(obj.get('claim_type'),'')
    def prose(obj,html_mode=True):
        value=label(obj)+obj['text']
        dt=date_note(obj)
        if dt: value+='（'+dt+'）'
        return (esc(value)+refs(obj,True)) if html_mode else (md(value)+refs(obj))
    def source_date_attr(obj):
        return ' data-as-of="'+esc(obj.get('as_of',''))+'"'
    md_lines=['# '+md(data['title']),'']
    body=[]
    if data.get('demo'):
        banner='演示数据，仅用于检验报告结构与排版。'
        md_lines += ['> '+banner,''];body.append('<div class="demo-banner">'+banner+'</div>')
    logo=base64.b64encode((KIT/f'templates/logo-{brand}.svg').read_bytes()).decode('ascii')
    generated='报告日期 '+data['generated_at'] if data.get('generated_at') else ''
    body.append('<header class="report-header"><img class="logo" data-brand="'+esc(brand)+'" alt="'+esc(BRANDS[brand])+'" src="data:image/svg+xml;base64,'+logo+'"><div class="meta">'+esc(generated)+'</div></header>')
    body.append('<section class="report-hero"><h1>'+esc(data['title'])+'</h1>')
    # Chinese research title already identifies the subject. An eyebrow is opt-in.
    if data.get('eyebrow'):body.append('<p class="eyebrow">'+esc(data['eyebrow'])+'</p>')
    if data.get('show_subtitle') and data.get('subtitle'):
        md_lines += [md(data['subtitle']),''];body.append('<p class="subtitle">'+esc(data['subtitle'])+'</p>')
    scope_text='；'.join(x['label']+'截至 '+x['as_of'] for x in scopes)
    md_lines += [md(scope_text),'']
    if generated:md_lines += [md(generated),'']
    body.append('<p class="data-scope">'+esc(scope_text)+'</p>')
    if data.get('confidential'):
        md_lines+=['> 含客户资料，仅供指定接收者使用。',''];body.append('<p class="badge">含客户资料，仅供指定接收者使用</p>')
    if data.get('audience')=='advisor':body.append('<p class="badge">顾问工作稿</p>')
    body.append('</section>')
    summary=data['summary']
    md_lines+=['## 研究摘要','',prose(summary,False),'']
    body.append('<section class="summary"><h2>研究摘要</h2><p class="summary-lead">'+prose(summary)+'</p>')
    if summary.get('points'):
        body.append('<ul class="summary-points">')
        for p in summary['points']:
            md_lines+=['- '+prose(p,False)];body.append('<li>'+prose(p)+'</li>')
        md_lines.append('');body.append('</ul>')
    body.append('</section>')
    groups={};secondary=[]
    for m in data.get('metrics',[]):
        if m.get('priority','primary')=='secondary':secondary.append(m)
        else:groups.setdefault(m.get('group','关键指标'),[]).append(m)
    for group,metrics in groups.items():
        body.append('<section class="metrics-section"><h2 class="block-title">'+esc(group)+'</h2><div class="metric-grid" data-count="'+str(len(metrics))+'">')
        rows=[]
        dates={m['as_of'] for m in metrics}
        inherited=next(iter(dates)) if len(dates)==1 else None
        for m in metrics:
            value=fmt(m['value'],m['unit'],m.get('decimals',2))
            missing=m.get('missing_reason','') if m['value'] is None else ''
            foot=note(m,inherited)
            if missing:foot='<div class="metric-foot">'+esc(missing)+'</div>'+foot
            body.append('<div class="metric"'+source_date_attr(m)+'><div class="metric-label">'+esc(m['label'])+'</div><div class="metric-value">'+esc(value)+'</div>'+foot+'</div>')
            rows.append([m['label'],value,missing or date_note(m,inherited)])
        body.append('</div>')
        if inherited and not detailed:body.append(note({'as_of':inherited}))
        body.append('</section>')
        md_lines+=['## '+md(group),'',md_table({'columns':['指标','数值','说明'],'rows':rows}),'']
        if detailed: md_lines += [m['label']+refs(m) for m in metrics]+['']
    if secondary:
        rows=[[m['label'],fmt(m['value'],m['unit'],m.get('decimals',2)) if m['value'] is not None else m.get('missing_reason','暂无数据'),date_note(m)] for m in secondary]
        show_dates=any(row[2] for row in rows)
        table={'columns':['补充指标','数值']+(['日期'] if show_dates else []),'rows':rows if show_dates else [row[:2] for row in rows]}
        body.append('<section class="secondary-metrics">'+html_table(table)+'</section>')
        md_lines += [md_table(table),'']
        if detailed:
            body += ['<div class="source-note">'+esc(m['label'])+refs(m,True)+'</div>' for m in secondary]
            md_lines += [md(m['label'])+refs(m) for m in secondary]+['']
    for i,section in enumerate(data.get('sections',[]),1):
        role=' appendix' if section.get('role')=='appendix' else ''
        heading=section['title']
        body.append('<section class="section'+role+'"><h2>'+esc(heading)+'</h2>')
        md_lines+=['## '+md(heading),'']
        if section.get('takeaway'):
            body.append('<p class="takeaway">'+prose(section['takeaway'])+'</p>');md_lines += [prose(section['takeaway'],False),'']
        components=[section[k] for k in ('chart','table','image') if k in section]
        dates={x['as_of'] for x in components if x.get('as_of')}
        inherited=next(iter(dates)) if len(dates)==1 else None
        if inherited:
            body.append(note({'as_of':inherited}));dt=date_note({'as_of':inherited})
            if dt:md_lines += [dt,'']
        if section.get('chart'):
            c=dict(section['chart']);c['id']=f'chart-{i}'
            svg,payload=render_chart_svg(c,tokens)
            cnote='<p class="chart-note">'+esc(c['note'])+'</p>' if c.get('note') else ''
            body.append('<figure class="chart-block"><figcaption>'+esc(c['title'])+'</figcaption><p class="chart-scroll-hint">可左右滑动查看完整图表</p><div class="chart"'+source_date_attr(c)+' data-chart-type="'+esc(c['type'])+'" data-chart="'+esc(safe_json(payload))+'" id="'+c['id']+'">'+svg+'</div>'+cnote+note(c,inherited)+'</figure>')
            t=chart_table(c)
            body.append('<details class="chart-data"><summary>图表数据</summary>'+html_table(t)+'</details>')
            md_lines += ['### '+md(c['title']),'',md_table(t),'',md(c.get('note','')),refs(c),'']
        if section.get('table'):
            t=section['table'];body.append('<div'+source_date_attr(t)+'>'+html_table(t)+note(t,inherited)+'</div>')
            md_lines += [md_table(t),'',refs(t),'']
        for p in section.get('paragraphs',[]):
            body.append('<p class="prose">'+prose(p)+'</p>');md_lines += [prose(p,False),'']
        if section.get('bullets'):
            body.append('<ul class="key-points">')
            for p in section['bullets']:
                body.append('<li>'+prose(p)+'</li>');md_lines += ['- '+prose(p,False)]
            body.append('</ul>');md_lines.append('')
        if section.get('comparison'):
            body.append('<div class="comparison-grid">')
            for col in section['comparison']:
                body.append('<div class="comparison-column"><h3>'+esc(col['title'])+'</h3><ul>');md_lines+=['### '+md(col['title']),'']
                for p in col['items']:
                    body.append('<li>'+prose(p)+'</li>');md_lines+=['- '+prose(p,False)]
                body.append('</ul></div>');md_lines.append('')
            body.append('</div>')
        if section.get('image'):
            im=section['image'];uri=image_data(im,asset_dir)
            body.append('<figure><img class="report-image" src="'+uri+'" alt="'+esc(im['caption'])+'"><figcaption>'+esc(im['caption'])+'</figcaption>'+note(im,inherited)+'</figure>')
            md_lines += ['!['+md(im['caption'])+']('+uri+')',refs(im),'']
        body.append('</section>')
    risk_md=[];risk_html=[]
    for r in data['risk_notes']:
        if isinstance(r,str):risk_md.append('- '+md(r));risk_html.append('<p>'+esc(r)+'</p>')
        else:risk_md.append('- '+prose(r,False));risk_html.append('<p>'+prose(r)+'</p>'+note(r))
    disclaimer=DISCLAIMERS.get(disclaimer_id_for_build(data))
    if disclaimer:risk_md.append('- '+md(disclaimer));risk_html.append('<p>'+esc(disclaimer)+'</p>')
    md_lines+=['## 风险提示','']+risk_md+['']
    body.append('<aside class="risk"><h2>风险提示</h2>'+''.join(risk_html)+'</aside>')
    body.append('<section class="sources"><h2>资料来源</h2><ol class="sources-list">');md_lines+=['## 资料来源','']
    for n,src in enumerate(data['sources'],1):
        # Source titles identify actual materials, including in compact mode. No generic API bucket.
        name=src['label'];date=src['as_of'];line=name+('（'+date+'）' if detailed or date not in scope_dates else '')
        link=''
        if src.get('url'):
            link=' <a class="external-source" href="'+esc(src['url'])+'" target="_blank" rel="noreferrer noopener">原文</a>'
        body.append('<li id="source-'+str(n)+'" tabindex="-1"'+source_date_attr(src)+'>'+esc(line)+link)
        md_lines += ['<a id="source-'+str(n)+'"></a>',str(n)+'. '+md(line)]
        if src.get('url'):md_lines+=['[原文]('+quote(src['url'],safe=':/?=&%#')+')']
        if detailed and src.get('method'):
            body.append('<div class="source-method">计算方法：'+esc(src['method'])+'</div>');md_lines += ['计算方法：'+md(src['method'])]
        if detailed and src.get('based_on'):
            body.append('<div class="source-method">基础资料'+citation({'source_ids':src['based_on']},sources,True)+'</div>')
        body.append('</li>');md_lines.append('')
    body.append('</ol></section>')
    if not html_required:return '\n'.join(md_lines),''
    css=css_variables(tokens)+'\n'+(KIT/'templates/report.css').read_text(encoding='utf-8')+'\n'+(KIT/'templates/print.css').read_text(encoding='utf-8')
    interaction=data.get('chart_interaction',True)
    script=''
    if interaction:
        js=(KIT/'templates/chart-interaction.js').read_text(encoding='utf-8');require('</script' not in js,'invalid interaction asset');script='<script>'+js+'</script>'
    meta='<meta name="yingmi-report-version" content="'+REPORT_VERSION+'"><meta name="yingmi-font-mode" content="system"><meta name="yingmi-source-style" content="'+esc(data.get('source_style','compact'))+'"><meta name="yingmi-chart-rendering" content="static-svg">'
    if interaction:meta+='<meta name="yingmi-chart-interaction" content="progressive">'
    if disclaimer:meta+='<meta name="yingmi-disclaimer-version" content="'+DISCLAIMER_VERSION+'">'
    if data.get('visualization_note'):meta+='<meta name="visualization-note" content="'+esc(data['visualization_note'])+'">'
    output='<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'+meta+'<title>'+esc(data['title'])+'</title><style>'+css+'</style></head><body><main>'+''.join(body)+'</main>'+script+'</body></html>'
    if design_check:
        errors=design_contract_violations(output);require(not errors,'design contract violation: '+' | '.join(errors))
    return '\n'.join(md_lines),output


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',required=True);parser.add_argument('--output',required=True,help='output stem without extension')
    parser.add_argument('--format',choices=['md','html','both'],default='both');parser.add_argument('--font-mode',choices=['system'],default='system')
    parser.add_argument('--asset-dir');parser.add_argument('--force',action='store_true')
    parser.add_argument('--skip-design-check',action='store_true',help='diagnostics only: skip the font/palette contract check')
    args=parser.parse_args()
    try:
        path=Path(args.input);data=prepare_report(json.loads(path.read_text(encoding='utf-8-sig')));stem=Path(args.output)
        outputs=[Path(str(stem)+'.'+ext) for ext in (['md','html'] if args.format=='both' else [args.format])]
        require(args.force or not any(p.exists() for p in outputs),'output exists; use a new name or --force')
        markdown,html_doc=build(data,args.font_mode,args.asset_dir or path.parent,html_required=args.format!="md",design_check=not args.skip_design_check)
        stem.parent.mkdir(parents=True,exist_ok=True)
        for p in outputs:p.write_text(markdown if p.suffix=='.md' else html_doc,encoding='utf-8')
        print(json.dumps({'ok':True,'files':[str(p.resolve()) for p in outputs],'font_mode':args.font_mode,'warnings':report_warnings(data)},ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({'ok':False,'error':str(exc)},ensure_ascii=False));return 1
    return 0
if __name__=='__main__':sys.exit(main())
