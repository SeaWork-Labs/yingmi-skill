#!/usr/bin/env python3
"""Guard the report design contract: font stack, font weight and colour palette.

The report kit renders HTML deterministically from JSON, so layout never drifts between
agents. Fonts and colours can still drift when someone hand-edits a stylesheet or the chart
renderer, which is what this guard blocks. Rules follow the Qieman `qieman-report-design`
specification: system font stack only, no external web font, weights capped at 600, and
every colour traceable to assets/tokens.json.

build_report.py calls contract_violations() on every build, so a violation fails the build
instead of shipping a report that looks different from the rest.

Usage:
  python check_report_design_contract.py                     # tokens + stylesheets
  python check_report_design_contract.py --html report.html  # also check a built report
"""
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent

# qieman-report-design: 中文栈 + 数字栈。Noto/Source Han 仅作 Linux 容器兜底，不改变 Win/Mac 命中结果。
BODY_FONT_STACK = '"PingFang SC","Microsoft YaHei",system-ui,-apple-system,"Noto Sans CJK SC","Source Han Sans SC",sans-serif'
NUMBER_FONT_STACK = '"MiSans","DIN Alternate","PingFang SC","Microsoft YaHei",system-ui,-apple-system,sans-serif'
MAX_FONT_WEIGHT = 600
# 两系列对比（本基金 vs 同类平均）最常见，色板前两位若同色系就分不出来，
# 因此要求它们的色相拉开距离，而不是同一个蓝的深浅。
MIN_SERIES_HUE_GAP = 45
MIN_TEXT_CONTRAST = 4.5
TEXT_COLOR_KEYS = ('inkTitle', 'ink', 'inkSecondary', 'secondary', 'inkTertiary')
# Grey hairlines on white report cards are explicitly forbidden by the spec.
FORBIDDEN_COLORS = {'#EDEDED', '#EEEEEE'}
# Only the correlation heatmap mixes towards white, and only from these two tokens. Allowing
# every token as a tint base would leave the whole neutral range open and let off-spec
# greys through, so the base set stays as narrow as the renderer actually needs.
TINT_BASE_KEYS = ('brand', 'error')

EXTERNAL_FONT_PATTERNS = [
    (r'@import\s+url', 'CSS @import 外部资源'),
    (r'fonts\.googleapis\.com|fonts\.gstatic\.com', 'Google Fonts CDN'),
    (r'@font-face', '@font-face 字体文件'),
    (r'https?://[^"\')\s]+\.(?:woff2?|ttf|otf|eot)', '外链字体文件'),
]
SCRIPT_SRC_RE = re.compile(r'<script\b[^>]*\bsrc\s*=', re.I)
HEX_RE = re.compile(r'#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b')
RGB_RE = re.compile(r'\brgba?\s*\(')
CSS_WEIGHT_RE = re.compile(r'font-weight\s*:\s*(\d{3})')
SVG_WEIGHT_RE = re.compile(r'font-weight\s*=\s*"(\d{3})"')
CHART_SVG_RE = re.compile(r'<svg\b[^>]*class="chart-svg"[^>]*>')
COMMENT_RE = re.compile(r'/\*.*?\*/', re.S)


def normalize(color: str) -> str:
    raw = color.lstrip('#')
    if len(raw) == 3:
        raw = ''.join(ch * 2 for ch in raw)
    return '#' + raw.upper()


def channels(color: str) -> tuple[int, int, int]:
    raw = normalize(color).lstrip('#')
    return tuple(int(raw[i:i + 2], 16) for i in (0, 2, 4))


def relative_luminance(color: str) -> float:
    values = []
    for value in channels(color):
        channel = value / 255
        values.append(channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4)
    return 0.2126 * values[0] + 0.7152 * values[1] + 0.0722 * values[2]


def contrast_ratio(first: str, second: str) -> float:
    high, low = sorted((relative_luminance(first), relative_luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def hue(color: str) -> float | None:
    """Hue in degrees, or None for a neutral colour that has no hue to compare."""
    red, green, blue = (value / 255 for value in channels(color))
    high, low = max(red, green, blue), min(red, green, blue)
    spread = high - low
    if spread < 0.04:
        return None
    if high == red:
        raw = ((green - blue) / spread) % 6
    elif high == green:
        raw = (blue - red) / spread + 2
    else:
        raw = (red - green) / spread + 4
    return raw * 60


def hue_gap(first: str, second: str) -> float:
    left, right = hue(first), hue(second)
    if left is None or right is None:
        return 360.0
    gap = abs(left - right) % 360
    return min(gap, 360 - gap)


def load_tokens() -> dict:
    return json.loads((KIT / 'templates/tokens.json').read_text(encoding='utf-8'))


def token_colors(tokens: dict) -> set[str]:
    found: set[str] = set()

    def walk(value):
        if isinstance(value, str):
            found.update(normalize(c) for c in HEX_RE.findall(value))
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)

    walk(tokens)
    return found


def is_token_tint(color: str, bases: set[str]) -> bool:
    """Chart tints are allowed: any point on the line from a tint base colour to white."""
    target = channels(color)
    for base in bases:
        base_rgb = channels(base)
        deltas = [255 - value for value in base_rgb]
        widest = max(range(3), key=lambda i: abs(deltas[i]))
        if deltas[widest] == 0:
            continue
        strength = (255 - target[widest]) / deltas[widest]
        if not -0.01 <= strength <= 1.01:
            continue
        expected = [round(255 + (value - 255) * strength) for value in base_rgb]
        if all(abs(expected[i] - target[i]) <= 1 for i in range(3)):
            return True
    return False


def check_tokens(tokens: dict, out: list[str]) -> None:
    fonts = tokens.get('fonts', {})
    if fonts.get('sans') != BODY_FONT_STACK:
        out.append('TOKEN-FONT-SANS tokens.json: fonts.sans 必须是规范中文栈 ' + BODY_FONT_STACK)
    if fonts.get('number') != NUMBER_FONT_STACK:
        out.append('TOKEN-FONT-NUMBER tokens.json: fonts.number 必须是规范数字栈 ' + NUMBER_FONT_STACK)
    for color in token_colors(tokens) & FORBIDDEN_COLORS:
        out.append(f'BORDER-FORBIDDEN tokens.json: {color} 是规范明令禁止的灰描边色')
    card = tokens.get('card')
    if isinstance(card, str):
        for key in TEXT_COLOR_KEYS:
            color = tokens.get(key)
            if isinstance(color, str):
                ratio = contrast_ratio(color, card)
                if ratio < MIN_TEXT_CONTRAST:
                    out.append(f'TEXT-CONTRAST tokens.json: {key} {color} 对 card {card} 的对比度仅 '
                               f'{ratio:.2f}:1，低于 {MIN_TEXT_CONTRAST}:1')
    palette = tokens.get('chart', [])
    if len(palette) >= 2 and hue_gap(palette[0], palette[1]) < MIN_SERIES_HUE_GAP:
        out.append(f'CHART-SERIES-CONTRAST tokens.json: 图表色板前两位 {palette[0]} / {palette[1]} '
                   f'色相差仅 {hue_gap(palette[0], palette[1]):.0f}°，不足 {MIN_SERIES_HUE_GAP}°；'
                   '双系列对比图会分不清，色板首位之后要换色相而不是换深浅')


def check_external_fonts(name: str, content: str, out: list[str]) -> None:
    for pattern, label in EXTERNAL_FONT_PATTERNS:
        if re.search(pattern, content, re.I):
            out.append(f'FONT-EXTERNAL {name}: 出现{label}；报告只允许系统字体栈，禁止外部 Web Font')


def check_weights(name: str, content: str, out: list[str]) -> None:
    for match in CSS_WEIGHT_RE.finditer(content):
        if int(match.group(1)) > MAX_FONT_WEIGHT:
            out.append(f'FONT-WEIGHT {name}: font-weight:{match.group(1)} 超过 {MAX_FONT_WEIGHT}；标题与数字只用 600')
    for match in SVG_WEIGHT_RE.finditer(content):
        if int(match.group(1)) > MAX_FONT_WEIGHT:
            out.append(f'FONT-WEIGHT {name}: SVG font-weight="{match.group(1)}" 超过 {MAX_FONT_WEIGHT}')


def rule_body(content: str, selector: str) -> str | None:
    match = re.search(re.escape(selector) + r'\s*\{([^}]*)\}', content)
    return match.group(1) if match else None


def check_stylesheet(name: str, content: str, out: list[str]) -> None:
    content = COMMENT_RE.sub('', content)
    check_external_fonts(name, content, out)
    check_weights(name, content, out)
    for color in {normalize(c) for c in HEX_RE.findall(content)}:
        out.append(f'COLOR-LITERAL {name}: {color} 是硬编码颜色；样式表只能用 var(--token)，色值改在 tokens.json')
    if RGB_RE.search(content):
        out.append(f'COLOR-LITERAL {name}: 出现 rgb()/rgba()；半透明色导出后会产生色差，请用 tokens.json 里的实色')


def check_report_css(content: str, out: list[str]) -> None:
    stripped = COMMENT_RE.sub('', content)
    body = rule_body(stripped, 'body')
    if not body or 'var(--font-sans)' not in body:
        out.append('FONT-STACK-BODY report.css: body 必须使用 var(--font-sans)')
    if not body or 'var(--canvas)' not in body:
        out.append('COLOR-CANVAS report.css: body 背景必须使用 var(--canvas) 报告浅蓝画布')
    for selector in ('.metric-value', 'td.numeric'):
        rule = rule_body(stripped, selector)
        if not rule or 'var(--font-number)' not in rule:
            out.append(f'FONT-STACK-NUMBER report.css: {selector} 必须使用 var(--font-number)，数字要走数字字体栈')
    if not re.search(r'h1\s*,\s*h2\s*,\s*h3\s*,\s*th\s*\{[^}]*font-weight\s*:\s*600', stripped):
        out.append('HEADING-WEIGHT report.css: 需显式声明 h1,h2,h3,th{font-weight:600}，否则浏览器默认 bold(700)')


def check_html(name: str, content: str, tokens: dict, out: list[str]) -> None:
    palette = token_colors(tokens)
    tint_bases = {normalize(tokens[key]) for key in TINT_BASE_KEYS if key in tokens}
    if 'name="yingmi-font-mode" content="system"' not in content:
        out.append(f'FONT-MODE {name}: 缺少 system 字体模式标记')
    for variable in ('--font-sans', '--font-number'):
        if variable + ':' not in content:
            out.append(f'FONT-VAR {name}: :root 未注入 {variable}')
    check_external_fonts(name, content, out)
    check_weights(name, content, out)
    if SCRIPT_SRC_RE.search(content):
        out.append(f'SCRIPT-EXTERNAL {name}: 出现 <script src=…>；图表交互脚本必须内联，报告要保持离线可打开且 PDF 导出会拦截一切外链')
    charts = CHART_SVG_RE.findall(content)
    missing = [tag for tag in charts if 'font-family' not in tag]
    if missing:
        out.append(f'SVG-FONT {name}: {len(missing)} 个图表 <svg> 缺少 font-family；换渲染器后图表文字会掉到默认衬线字体')
    for color in {normalize(c) for c in HEX_RE.findall(content)}:
        if color in FORBIDDEN_COLORS:
            out.append(f'BORDER-FORBIDDEN {name}: {color} 是规范明令禁止的灰描边色')
        elif color not in palette and not is_token_tint(color, tint_bases):
            out.append(f'COLOR-OFF-TOKEN {name}: {color} 不在 tokens.json 色板内，也不是图表 tint 基色到白色的 tint')


def contract_violations(html_text: str | None = None, check_css: bool = True, html_name: str = 'report.html') -> list[str]:
    """Return every design-contract violation; an empty list means the report is on-spec."""
    tokens = load_tokens()
    out: list[str] = []
    check_tokens(tokens, out)
    if check_css:
        report_css = (KIT / 'templates/report.css').read_text(encoding='utf-8')
        check_stylesheet('report.css', report_css, out)
        check_report_css(report_css, out)
        check_stylesheet('print.css', (KIT / 'templates/print.css').read_text(encoding='utf-8'), out)
    if html_text is not None:
        check_html(html_name, html_text, tokens, out)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description='Check the report font/weight/colour contract.')
    parser.add_argument('--html', action='append', default=[], help='built report HTML to check')
    parser.add_argument('--skip-css', action='store_true', help='only check the given HTML files')
    args = parser.parse_args()
    try:
        violations = contract_violations(check_css=not args.skip_css)
        for item in args.html:
            path = Path(item)
            if not path.is_file():
                violations.append(f'INPUT {item}: 文件不存在')
                continue
            violations += contract_violations(html_text=path.read_text(encoding='utf-8'), check_css=False, html_name=path.name)
    except Exception as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps({'ok': not violations, 'violations': sorted(set(violations))}, ensure_ascii=False, indent=2))
    return 1 if violations else 0


if __name__ == '__main__':
    sys.exit(main())
