"""Deterministic series derivation and review checks. Standard library; no network."""
from __future__ import annotations
import copy
import math
import re
from difflib import SequenceMatcher


def series_statistics(labels, values):
    if len(labels) != len(values) or not values:
        raise ValueError('series requires aligned dates and values')
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0 for v in values):
        raise ValueError('NAV calculation requires positive, complete, finite values')
    if labels != sorted(labels) or len(labels) != len(set(labels)):
        raise ValueError('NAV dates must be unique and ascending ISO dates')
    for label in labels:
        from datetime import date
        date.fromisoformat(label)
    peak = values[0]
    drawdown = []
    for value in values:
        peak = max(peak, value)
        drawdown.append(value / peak - 1)
    low, high = values.index(min(values)), values.index(max(values))
    dd_index = drawdown.index(min(drawdown))
    return {'first': values[0], 'last': values[-1], 'min': values[low], 'max': values[high],
            'period_return': values[-1] / values[0] - 1, 'max_drawdown': min(drawdown),
            'dates': {'first': labels[0], 'last': labels[-1], 'min': labels[low], 'max': labels[high], 'max_drawdown': labels[dd_index]},
            'drawdown': drawdown, 'count': len(values)}


def prepare_report(raw):
    """Resolve named facts from one NAV series; reject inconsistent supplied derivatives."""
    data = copy.deepcopy(raw)
    charts = {}
    for section in data.get('sections', []):
        chart = section.get('chart', {})
        if chart.get('key'):
            if chart['key'] in charts:
                raise ValueError('duplicate chart key')
            charts[chart['key']] = chart
    cache = {}
    def stats(key):
        if key not in charts:
            raise ValueError('calculation references missing chart: ' + key)
        c = charts[key]
        if c.get('type') != 'line' or len(c.get('series', [])) != 1 or c.get('derived_from'):
            raise ValueError('NAV calculations require a single original line series')
        if key not in cache:
            cache[key] = series_statistics(c['labels'], c['series'][0]['values'])
        return cache[key]
    for section in data.get('sections', []):
        c = section.get('chart', {})
        if c.get('derived_from'):
            key = c['derived_from']
            st = stats(key)
            if c.get('labels') is not None and c['labels'] != charts[key]['labels']:
                raise ValueError('drawdown dates differ from original NAV series')
            supplied = c.get('series')
            if supplied:
                vals = supplied[0].get('values', [])
                if len(supplied) != 1 or len(vals) != st['count'] or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or abs(v-e) > 1e-6 for v,e in zip(vals,st['drawdown'])):
                    raise ValueError('drawdown values differ from original NAV series')
            c.update(type='line', unit='percent', labels=list(charts[key]['labels']),
                     series=[{'name': '回撤', 'values': st['drawdown']}], y_axis_scale='drawdown')
    facts = {}
    for fact in data.get('calculated_facts', []):
        key, operation = fact['chart_key'], fact['operation']
        if operation not in {'first','last','min','max','period_return','max_drawdown','count'}:
            raise ValueError('unsupported calculated fact operation')
        if fact['id'] in facts:
            raise ValueError('duplicate calculated fact id')
        result = stats(key)[operation]
        decimals = fact.get('decimals', 2)
        if isinstance(decimals,bool) or not isinstance(decimals,int) or not 0 <= decimals <= 6:
            raise ValueError('calculated fact decimals must be 0..6')
        unit = fact.get('unit', 'number')
        if unit not in {'number','percent'} or (operation in {'period_return','max_drawdown'} and unit!='percent'):
            raise ValueError('calculated return/drawdown facts must use percent')
        facts[fact['id']] = {'value':result,'date':stats(key)['dates'].get(operation),
                            'formatted':f'{result * (100 if unit == "percent" else 1):,.{decimals}f}'+('%' if unit=='percent' else ''),
                            'unit':unit, 'sources':charts[key].get('source_ids',[])}
    for m in data.get('metrics', []):
        if m.get('fact_id'):
            if m['fact_id'] not in facts: raise ValueError('metric references missing fact')
            f = facts[m['fact_id']]
            if m.get('unit') != f['unit']: raise ValueError('metric unit differs from calculated fact')
            if m.get('value') is not None and (isinstance(m['value'],bool) or not isinstance(m['value'],(int,float)) or not math.isfinite(m['value']) or abs(m['value'] - f['value']) > 1e-6):
                raise ValueError('metric value differs from calculated fact: ' + m.get('label',''))
            m['value'] = f['value']
    pattern = re.compile(r'\{\{(fact|date):([a-zA-Z0-9_-]+)\}\}')
    def replace(value):
        if isinstance(value,str):
            def sub(match):
                kind, name = match.groups()
                if name not in facts: raise ValueError('unknown fact placeholder: '+name)
                found = facts[name]['formatted' if kind=='fact' else 'date']
                if found is None: raise ValueError('this calculated fact has no date')
                return str(found)
            return pattern.sub(sub,value)
        if isinstance(value,list): return [replace(x) for x in value]
        if isinstance(value,dict): return {k:replace(v) for k,v in value.items()}
        return value
    return replace(data)


def text_objects(data):
    """Only authored prose, not table headers, dates, sources or numeric cards."""
    def walk(value,path):
        if isinstance(value,dict):
            if isinstance(value.get('text'),str): yield path,value
            for k,v in value.items():
                if k not in {'sources','calculated_facts'}: yield from walk(v,path+'.'+k)
        elif isinstance(value,list):
            for i,v in enumerate(value): yield from walk(v,f'{path}[{i}]')
    yield from walk(data,'report')


def editorial_warnings(data):
    warnings=[]
    prose=list(text_objects(data))
    def normalized(s): return re.sub(r'[\W_]+','',s)
    for i,(path,item) in enumerate(prose):
        value=normalized(item['text'])
        for prev,other in prose[:i]:
            before=normalized(other['text'])
            if len(value)>=18 and len(before)>=18 and SequenceMatcher(None,value,before).ratio()>.78:
                warnings.append(f'重复表述：{prev} 与 {path}，保留结论或补充新证据。')
                break
        if re.search(r'先看清楚|再讨论|三个风险信号|需要放在一起读|不混入本图|不是.{1,25}而是|典型的|明显换血|接近随机',item['text']):
            warnings.append(f'客户文案需编辑：{path}，检查口语化、制作说明或过强推断。')
    for s in data.get('sections',[]):
        c=s.get('chart',{})
        if c.get('note') and re.search(r'不混入本图|同一组柱子只比较|相互印证',c['note']):
            warnings.append('图注需编辑：'+c.get('title','')+'；保留指标含义和必要限制，检查性表述留在底稿。')
        if s.get('table') and c and len(s['table'].get('rows',[]))>5:
            warnings.append('图表与表格同节：'+s['title']+'；确认二者提供不同信息，完整数表可放附录。')
        if s.get('table'):
            cols=s['table']['columns']; rows=s['table']['rows']
            for col in range(len(cols)):
                values=[str(row[col]) for row in rows]
                if len(values)>1 and len(set(values))==1 and re.fullmatch(r'(?:数据截至\s*)?\d{4}-\d{2}-\d{2}',values[0]):
                    warnings.append('重复日期列：'+s['title']+'；将相同日期移到表注，不保留逐行日期。')
    return list(dict.fromkeys(warnings))


def client_evidence_errors(data):
    if data.get('audience','client')!='client': return []
    errors=[]
    for path,item in text_objects(data):
        state=item.get('evidence_status')
        if state in {'conflict','insufficient'} or item.get('claim_type')=='unknown':
            errors.append(f'{path}：含未解决证据问题，先核验、删除相关结论或改为顾问工作稿。')
        if state=='hypothesis' and item.get('claim_type') not in {'scenario','illustration'}:
            errors.append(f'{path}：假设必须标为 scenario/illustration，不能作为事实或确定结论。')
    return errors
