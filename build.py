#!/usr/bin/env python3
"""폰값노트 정적 사이트 빌더.
content/posts/*.md (YAML 머리말 + 마크다운 본문) → dist/ (GitHub Pages에 그대로 올리는 HTML)
사용: python3 build.py
"""
import json, html, re, shutil, datetime as dt
from pathlib import Path
import yaml, markdown

ROOT = Path(__file__).parent
DIST = ROOT / "dist"
SITE = yaml.safe_load((ROOT / "site.yml").read_text(encoding="utf-8"))
BASE = SITE["base_url"].rstrip("/")
esc = html.escape


def load_posts():
    posts = []
    for f in sorted((ROOT / "content" / "posts").glob("*.md")):
        raw = f.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
        if not m:
            raise SystemExit(f"머리말 없음: {f}")
        meta = yaml.safe_load(m.group(1))
        meta["body_md"] = m.group(2)
        meta["file"] = f.name
        for k in ("title", "slug", "date", "model", "brand", "summary", "sources"):
            if not meta.get(k):
                raise SystemExit(f"{f.name}: 필수 항목 '{k}' 없음")
        meta["date"] = str(meta["date"])
        meta["updated"] = str(meta.get("updated") or meta["date"])
        meta["url"] = f"{BASE}/{meta['slug']}/"
        posts.append(meta)
    posts.sort(key=lambda p: p["updated"], reverse=True)
    return posts


CSS = """
:root{--bg:#ffffff;--fg:#1d1f23;--muted:#5d636e;--line:#e4e6ea;--soft:#f5f6f8;--accent:#d6372b;--accent-soft:#fdeceb;--link:#1f5fbf}
@media (prefers-color-scheme:dark){:root{--bg:#15171a;--fg:#eceef1;--muted:#a3a9b3;--line:#2c3036;--soft:#1e2125;--accent:#ff6b5f;--accent-soft:#3a1f1d;--link:#7fb0ff}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.75 -apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Noto Sans KR","Malgun Gothic",sans-serif;word-break:keep-all}
a{color:var(--link)}header.top{border-bottom:1px solid var(--line)}
.wrap{max-width:760px;margin:0 auto;padding:0 16px}
.top .wrap{display:flex;align-items:center;justify-content:space-between;height:56px}
.logo{font-weight:800;font-size:19px;color:var(--fg);text-decoration:none}.logo span{color:var(--accent)}
.top nav a{margin-left:14px;color:var(--muted);text-decoration:none;font-size:14px}
h1{font-size:27px;line-height:1.35;margin:28px 0 8px}h2{font-size:21px;margin:40px 0 12px;padding-top:8px;border-top:1px solid var(--line)}h3{font-size:17px;margin:24px 0 8px}
.meta{color:var(--muted);font-size:14px}
.answer{background:var(--accent-soft);border-left:4px solid var(--accent);padding:14px 16px;border-radius:6px;margin:20px 0}
.answer b{display:block;font-size:13px;color:var(--accent);margin-bottom:4px}
table{width:100%;border-collapse:collapse;margin:12px 0 4px;font-size:15px}th,td{border:1px solid var(--line);padding:9px 10px;text-align:left;vertical-align:top}
th{background:var(--soft);font-weight:700;white-space:nowrap}td.num{text-align:right;white-space:nowrap}
.tbl{overflow-x:auto}.note{color:var(--muted);font-size:13px;margin:4px 0 16px}
.cta{border:1px solid var(--line);border-radius:10px;padding:18px;margin:32px 0;background:var(--soft)}
.cta a.btn{display:inline-block;margin-top:10px;background:var(--accent);color:#fff;text-decoration:none;padding:10px 16px;border-radius:8px;font-weight:700}
.cta small{display:block;color:var(--muted);margin-top:10px}
details{border:1px solid var(--line);border-radius:8px;padding:10px 14px;margin:8px 0}summary{font-weight:700;cursor:pointer}
.cards{list-style:none;padding:0}.cards li{border-bottom:1px solid var(--line);padding:16px 0}.cards a{font-weight:700;font-size:17px;text-decoration:none;color:var(--fg)}.cards p{margin:4px 0;color:var(--muted);font-size:15px}
.tag{display:inline-block;font-size:12px;border:1px solid var(--line);border-radius:20px;padding:1px 9px;margin-right:6px;color:var(--muted)}
footer{border-top:1px solid var(--line);margin-top:48px;padding:24px 0;color:var(--muted);font-size:13px}
.src li{font-size:14px}
"""


def page(title, desc, canonical, body, jsonld=None, extra_head=""):
    v = SITE.get("verification") or {}
    vt = ""
    # 확인 태그는 값 하나 또는 목록(주소를 옮기면 옛 값과 새 값을 함께 둔다 — 2026-12-23)
    for key, meta_name in (("naver", "naver-site-verification"), ("google", "google-site-verification"), ("bing", "msvalidate.01")):
        vals = v.get(key) or []
        if isinstance(vals, str):
            vals = [vals]
        for val in vals:
            vt += f'<meta name="{meta_name}" content="{esc(val)}">\n'
    org = {"@context": "https://schema.org", "@type": "Organization", "name": SITE["name"], "url": BASE + "/",
           "description": SITE["description"], "sameAs": [SITE["cafe_url"], "https://htglove.github.io/"]}
    blocks = [org] + (jsonld or [])
    ld = "\n".join(f'<script type="application/ld+json">{json.dumps(b, ensure_ascii=False)}</script>' for b in blocks)
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="website"><meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{esc(canonical)}">
<meta property="og:site_name" content="{esc(SITE['name'])}"><meta property="og:locale" content="ko_KR">
<link rel="icon" href="{BASE}/favicon.ico" sizes="any"><link rel="apple-touch-icon" href="{BASE}/apple-touch-icon.png">
<link rel="alternate" type="application/rss+xml" title="{esc(SITE['name'])}" href="{BASE}/rss.xml">
{vt}{extra_head}<style>{CSS}</style>
{ld}
</head><body>
<header class="top"><div class="wrap"><a class="logo" href="{BASE}/">{esc(SITE['name'][:-2])}<span>{esc(SITE['name'][-2:])}</span></a>
<nav><a href="{BASE}/">모델 목록</a><a href="{BASE}/about/">소개</a><a href="{BASE}/group-buy-prices/">공동구매 가격</a><a href="{BASE}/faq/">자주 묻는 질문</a></nav></div></header>
<main class="wrap">{body}</main>
<footer><div class="wrap">{esc(SITE['name'])} · {esc(SITE['tagline'])}<br>가격은 기준일 이후 바뀔 수 있으니 구매 전 최신 가격을 확인하세요. {esc(SITE['cafe_note'])}<br>{esc(SITE['brand_sentence'])} <a href="{BASE}/about/">올댓폰 소개</a> · <a href="https://htglove.github.io/regions/">지역별 성지 정보</a></div></footer>
</body></html>"""


def table(rows, head=None, num_cols=()):
    out = '<div class="tbl"><table>'
    if head:
        out += "<tr>" + "".join(f"<th>{esc(str(h))}</th>" for h in head) + "</tr>"
    for r in rows:
        out += "<tr>" + "".join(
            f'<td class="num">{esc(str(c))}</td>' if i in num_cols else
            (f"<th>{esc(str(c))}</th>" if (not head and i == 0) else f"<td>{esc(str(c))}</td>")
            for i, c in enumerate(r)) + "</tr>"
    return out + "</table></div>"


def render_post(p, posts):
    md = markdown.Markdown(extensions=["tables", "toc"])
    body_html = md.convert(p["body_md"])
    parts = [f'<p class="meta"><span class="tag">{esc(p["brand"])}</span>기준일 {esc(p["updated"])}</p>',
             f'<h1>{esc(p["title"])}</h1>',
             f'<div class="answer"><b>한눈에 보는 답</b>{esc(p["summary"])}</div>']
    if p.get("prices"):
        rows = [[x["option"], x["price"]] for x in p["prices"]]
        parts.append(f'<h2 id="price">{esc(p["model"])} 출고가 (용량별)</h2>')
        parts.append(table(rows, head=["모델·용량", "국내 출고가"], num_cols=(1,)))
        parts.append(f'<p class="note">{esc(p.get("price_note", ""))}</p>')
    if p.get("specs"):
        parts.append(f'<h2 id="spec">{esc(p["model"])} 핵심 스펙</h2>')
        parts.append(table([[s[0], s[1]] for s in p["specs"]]))
        if p.get("spec_note"):
            parts.append(f'<p class="note">{esc(p["spec_note"])}</p>')
    parts.append(body_html)
    # 모델 글에 올댓폰 택배 공동구매 실구매가 표(deals.yml 최신 기준일에서 모델명이 정확히 같은 줄만) — 2026-11-19
    _deals = yaml.safe_load((ROOT / "content" / "deals.yml").read_text(encoding="utf-8"))
    _latest = _deals[0]
    _rows = [r for r in _latest["rows"] if r[0].rsplit(" ", 1)[0] == p["model"]]
    if _rows:
        _t = ('<table><thead><tr><th>용량</th><th>통신사</th><th>가입 유형</th><th>요금제(월 요금)</th><th>가격표의 통신사 출고가</th><th>할부원금</th></tr></thead><tbody>'
              + "".join(f'<tr><td>{esc(r[0].rsplit(" ", 1)[1])}</td><td>{esc(r[1])}</td><td>{esc(r[2])}</td><td>{esc(r[4])} ({int(r[5]):,}원)</td><td>{int(r[6]):,}원</td><td><strong>{int(r[7]):,}원</strong></td></tr>' for r in _rows)
              + "</tbody></table>")
        parts.append(f'<h2 id="group-buy">{esc(p["model"])} 올댓폰 택배 공동구매 실구매가 ({esc(_latest["date"])} 기준)</h2>'
                     f'<p>올댓폰 카페 택배 공동구매 가격표에서 확인한 값입니다(올댓폰 카페 운영 측 작성). 통신사·가입 유형(번호이동/기기변경)마다 할부원금이 가장 낮은 조건 한 줄씩이며, 적힌 요금제로 개통할 때의 기기값입니다. 표의 출고가는 카페 가격표에 적힌 통신사 출고가라서 위에 정리한 제조사 판매가와 다를 수 있습니다.</p>{_t}'
                     f'<p class="note">가격은 매주 바뀝니다. 다른 모델과 지난 기록, 표를 읽는 법은 <a href="{BASE}/group-buy-prices/">택배 공동구매 실구매가 표</a>에서 확인하세요. 개통 후 6개월 요금제 유지는 통신사의 지원금 규정이며, 필수 부가서비스는 없습니다.</p>')
    if p.get("upcoming"):
        # 출시 예정 모델 글: 카페 공구 CTA 대신 출시·사전예약 무료 문자알림 신청 CTA (2026-11-30 사장님 지시)
        _au = (SITE.get("alert_links") or {}).get(p["slug"]) or (SITE["alert_url"] + ("&" if "?" in SITE["alert_url"] else "?") + "utm_source=other&utm_medium=referral&utm_campaign=pricenote&utm_content=" + p["slug"])
        parts.append(f"""<div class="cta"><strong>{esc(p['model'])} 사전예약이 시작되면 조건을 문자로 받아 보세요</strong><br>
아직 출시 전이라 가격과 지원금은 정해지지 않았습니다. 올댓폰은 사전예약이 시작될 때 일정과 구매 조건을 무료 문자로 알려 주는 알림 신청을 받고 있습니다. 알림 비용은 0원이고 신청해도 구매 의무는 없습니다.
<br><a class="btn" href="{esc(_au)}" rel="noopener">무료 문자알림 신청하기</a>
<small>{esc(SITE['alert_note'])} 지금 살 수 있는 모델의 공동구매 가격은 <a href="{esc(SITE['cafe_url'])}" rel="noopener">{esc(SITE['cafe_name'])}</a>에서 볼 수 있습니다.</small></div>""")
    else:
      parts.append(f"""<div class="cta"><strong>{esc(p['model'])} 실제 구매가가 궁금하다면</strong><br>
출고가는 시작점일 뿐이고, 실제로 내는 돈은 통신사·가입 방법(번호이동/기기변경)·요금제 조건에 따라 달라집니다.
{esc(SITE['cafe_name'])}에서는 요금제·부가서비스를 강제하지 않는 SKT·KT·LG U+ 온라인 공동구매 가격을 모델별로 공개합니다.
<br><a class="btn" href="{esc(SITE['cafe_url'])}" rel="noopener">{esc(p['model'])} 공동구매 가격 보기</a>
<small>{esc(SITE['cafe_note'])}</small></div>""")
    faq = p.get("faq") or []
    if faq:
        parts.append('<h2 id="faq">자주 묻는 질문</h2>')
        for q in faq:
            parts.append(f'<details open><summary>{esc(q["q"])}</summary><p>{esc(q["a"])}</p></details>')
    # 관련 글: 같은 브랜드(또는 같은 주제 묶음) 최대 3편 + 최신 글으로 채워 최대 6편 (2026-11-09 주간 분석: 새 글 발견 경로 강화)
    others = [x for x in posts if x["slug"] != p["slug"]]
    same = [x for x in others if x["brand"] == p["brand"]][:3]
    related = same + [x for x in others if x not in same][:6 - len(same)]
    if related:
        parts.append("<h2>다른 모델 가격·스펙</h2><ul>" + "".join(
            f'<li><a href="{x["url"]}">{esc(x["title"])}</a></li>' for x in related) + "</ul>")
    parts.append('<h2>출처</h2><ul class="src">' + "".join(
        f'<li><a href="{esc(s["url"])}" rel="nofollow noopener">{esc(s["title"])}</a> ({esc(str(s.get("date", "")))})</li>'
        for s in p["sources"]) + "</ul>")

    ld = [
        {"@context": "https://schema.org", "@type": "Article", "headline": p["title"], "description": p["summary"],
         "datePublished": p["date"], "dateModified": p["updated"], "inLanguage": "ko-KR",
         "mainEntityOfPage": p["url"], "author": {"@type": "Organization", "name": SITE["name"], "url": BASE + "/"},
         "publisher": {"@type": "Organization", "name": SITE["name"]},
         "about": {"@type": "Product", "name": p["model"], "brand": {"@type": "Brand", "name": p["brand"]},
                   **({"additionalProperty": [{"@type": "PropertyValue", "name": s[0], "value": s[1]} for s in p["specs"]]} if p.get("specs") else {})}},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": SITE["name"], "item": BASE + "/"},
            {"@type": "ListItem", "position": 2, "name": p["title"], "item": p["url"]}]},
    ]
    if faq:
        ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": q["a"]}} for q in faq]})
    desc = p.get("description") or p["summary"]
    return page(f'{p["title"]} | {SITE["name"]}', desc[:155], p["url"], "\n".join(parts), ld)


def deal_pages(posts):
    """모델별 '번호이동·기기변경 가격' 페이지 — content/deals.yml에서 자동으로 만든다(2026-12-28 사장님 지시).
    site.yml deal_pages(모델명 → 주소 앞부분)에 있는 모델만. 숫자는 deals.yml에 있는 값만 쓰고, 없는 가입 유형은 '없음'으로 적는다."""
    mapping = SITE.get("deal_pages") or {}
    deals = yaml.safe_load((ROOT / "content" / "deals.yml").read_text(encoding="utf-8"))
    won = lambda n: f"{int(n):,}원"
    def dko(d):
        y, m, dd = d.split("-")
        return f"{int(y)}년 {int(m)}월 {int(dd)}일"
    def split(name):
        a, b = name.rsplit(" ", 1)
        return a, b
    post_url = {x["model"]: x["url"] for x in posts if x["slug"].endswith("-price-spec")}
    out = []
    for model, base in mapping.items():
        hist = [(d["date"], [r for r in d["rows"] if split(r[0])[0] == model]) for d in deals]
        hist = [(dt_, rows) for dt_, rows in hist if rows]
        if not hist:
            continue
        date, rows = hist[0]
        first_date = hist[-1][0]
        slug = f"{base}-mnp-upgrade-price"
        url = f"{BASE}/{slug}/"
        storage = " · ".join(dict.fromkeys(split(r[0])[1] for r in rows))
        mnp = sorted([r for r in rows if r[2] == "번호이동"], key=lambda r: int(r[7]))
        chg = sorted([r for r in rows if r[2] == "기기변경"], key=lambda r: int(r[7]))
        chg_notes = [r for r in mnp if "기기변경" in str(r[8])]
        mnp_notes = [r for r in chg if "번호이동" in str(r[8])]
        cond = lambda r: "(조건 있음)" if any(k in str(r[8]) for k in ("특판", "증빙", "자격", "조건")) else ""
        lst = lambda rs: ", ".join(f"{r[1]} {won(r[7])}{cond(r)}" for r in rs)
        title = f"{model} 번호이동·기기변경 가격 — {int(date[5:7])}월 {int(date[8:])}일 기준 통신사별 할부원금"
        # 한눈에 보는 답
        if mnp:
            s_mnp = f"{model} {storage} 번호이동 가격(할부원금)은 {dko(date)} 올댓폰 택배 공동구매 가격표 기준 {lst(mnp)}입니다."
        elif mnp_notes:
            s_mnp = f"{model} {storage} 번호이동 가격은 {dko(date)} 올댓폰 택배 공동구매 가격표 비고에 " + ", ".join(f"{r[1]} '{r[8]}'" for r in mnp_notes) + "라고 적혀 있습니다."
        else:
            s_mnp = f"{model} {storage} 번호이동 가격은 {dko(date)} 가격표에서 확인한 값이 없어 싣지 않았습니다."
        if chg:
            s_chg = f"기기변경 가격은 {lst(chg)}입니다."
        elif chg_notes:
            s_chg = "기기변경은 가격표 비고에 " + ", ".join(f"{r[1]} '{r[8]}'" for r in chg_notes) + "라고 적혀 있습니다."
        else:
            s_chg = "기기변경 가격은 이 기준일 가격표에서 확인한 값이 없어 싣지 않았습니다."
        summary = f"{s_mnp} {s_chg} 모두 표에 적힌 요금제로 개통할 때의 기기값이며, 가격은 매주 바뀝니다."
        desc = f"{model} {storage} 번호이동·기기변경 할부원금을 통신사별로 정리했습니다({date} 기준, 올댓폰 카페 택배 공동구매 가격표 확인값). 요금제·출고가·지난 기준일 가격 변화와 읽는 법. 올댓폰 카페 운영 측 작성."
        def tbl(rs):
            t = '<div class="tbl"><table><thead><tr><th>용량</th><th>통신사</th><th>요금제(월 요금)</th><th>가격표의 출고가</th><th>할부원금</th><th>지원 방식·비고</th></tr></thead><tbody>'
            for m, c, ty, sup, plan, fee, msrp, price, note, art in rs:
                t += (f'<tr><td>{esc(split(m)[1])}</td><td>{esc(c)}</td><td>{esc(plan)} ({won(fee)})</td><td class="num">{won(msrp)}</td>'
                      f'<td class="num"><strong>{won(price)}</strong></td><td>{esc(sup)}{" · " + esc(str(note)) if note else ""} · <a href="https://cafe.naver.com/cutebell/{art}" rel="noopener">원문</a></td></tr>')
            return t + "</tbody></table></div>"
        b = [f'<p class="meta"><span class="tag">실구매가</span>기준일 {esc(date)}</p>', f"<h1>{esc(title)}</h1>",
             f'<div class="answer"><b>한눈에 보는 답</b>{esc(summary)}</div>',
             *([f'<p class="note"><strong>이 모델은 가장 최근 기준일({esc(deals[0]["date"])}) 가격표 확인값에 없어, {esc(date)} 값이 마지막 기록입니다.</strong> 지금 가격은 카페 원문 가격표에서 확인하세요.</p>'] if date != deals[0]["date"] else []),
             f'<p>이 페이지는 올댓폰 카페 운영 측이 카페의 택배 공동구매 가격표 원문에서 확인한 {esc(model)} 가격만 모은 것입니다. 통신사·가입 유형(번호이동/기기변경)마다 할부원금이 가장 낮은 조건 한 줄씩이며, 다른 요금제의 가격은 각 줄의 원문 가격표에 있습니다.</p>',
             f'<h2 id="mnp">{esc(model)} 번호이동 가격 ({esc(date)} 기준)</h2>']
        if mnp:
            b.append(tbl(mnp))
        else:
            b.append(f"<p>{esc(dko(date))} 가격표에서 통신사별 가장 낮은 조건으로 확인한 번호이동 줄이 없습니다.</p>")
        if mnp_notes:
            b.append("<p>가격표 비고에 적힌 번호이동 안내: " + " / ".join(f"{esc(r[1])} — {esc(str(r[8]))}" for r in mnp_notes) + "</p>")
        b.append(f'<h2 id="upgrade">{esc(model)} 기기변경 가격 ({esc(date)} 기준)</h2>')
        if chg:
            b.append(tbl(chg))
        elif chg_notes:
            b.append(f"<p>{esc(dko(date))} 가격표에서 확인한 값 가운데 기기변경만 따로 적은 줄은 없고, 번호이동 줄의 비고에 아래 안내가 있습니다.</p>")
        else:
            b.append(f"<p>{esc(dko(date))} 가격표에서 확인한 값 가운데 기기변경으로 적힌 줄은 없습니다. 기기변경 가격은 번호이동과 다를 수 있어 추정해 적지 않았습니다.</p>")
        if chg_notes:
            b.append("<p>가격표 비고에 적힌 기기변경 안내: " + " / ".join(f"{esc(r[1])} — {esc(str(r[8]))}" for r in chg_notes) + "</p>")
        b.append('<p class="note">기기변경은 쓰던 통신사를 그대로 두고 기기만 바꾸는 가입 유형, 번호이동은 번호를 유지한 채 통신사를 옮기는 가입 유형입니다. 표에 없는 통신사·가입 유형의 당일 가격은 카페 원문 가격표에서 확인하세요.</p>')
        # 지난 기준일과 비교
        dates = [h[0] for h in hist][:6]
        keys = list(dict.fromkeys((r[1], r[2]) for _, rs in hist[:6] for r in rs))
        if len(dates) > 1:
            t = '<div class="tbl"><table><thead><tr><th>통신사·가입 유형</th>' + "".join(f"<th>{esc(d[5:].replace('-', '/'))}</th>" for d in dates) + "</tr></thead><tbody>"
            for c, ty in keys:
                t += f"<tr><th>{esc(c)} {esc(ty)}</th>"
                for d in dates:
                    v = [r for dd, rs in hist if dd == d for r in rs if (r[1], r[2]) == (c, ty)]
                    t += f'<td class="num">{won(v[0][7]) if v else "—"}</td>'
                t += "</tr>"
            b.append(f'<h2 id="history">{esc(model)} 할부원금 변화 (기준일별)</h2>{t}</tbody></table></div>'
                     '<p class="note">기준일마다 통신사별 가장 낮은 조건 한 줄을 적은 것이라, 요금제가 기준일마다 다를 수 있습니다. "—"는 그 기준일에 해당 줄이 없었다는 뜻입니다.</p>')
        b.append('<h2 id="how">이 가격을 읽는 법</h2><ul>'
                 '<li><strong>할부원금</strong>은 출고가에서 지원금을 뺀 기기값입니다. 0원은 해당 통신사·가입 유형·요금제 조건으로 개통할 때의 기기값입니다.</li>'
                 '<li>표의 가격은 <strong>적힌 요금제로 개통할 때</strong>의 가격입니다. 통신사가 운영 중인 다른 요금제로도 가입할 수 있고, 고른 요금제에 따라 가격이 달라집니다.</li>'
                 '<li><strong>개통 후 6개월 요금제 유지는 통신사의 지원금 규정</strong>입니다. 6개월 안에 더 낮은 요금제로 바꾸면 통신사가 지원금 차액을 위약금으로 청구합니다.</li>'
                 '<li><strong>필수 부가서비스는 없습니다.</strong> 제휴카드 발급·인터넷 결합 조건이 붙은 가격은 싣지 않았습니다.</li>'
                 '<li>표의 출고가는 카페 가격표에 적힌 통신사 출고가라서 제조사 판매가와 다를 수 있습니다.</li>'
                 '<li>비고에 자격·증빙 안내가 적힌 줄은 그 조건에 해당할 때의 가격이니 원문에서 조건을 먼저 확인하세요.</li></ul>')
        b.append('<h2 id="caution">이런 경우는 따로 계산하세요</h2><ul>'
                 '<li>지금 쓰는 회선에 약정이나 기기 할부가 남아 있으면, 남은 위약금·할부금을 더해야 실제 부담이 나옵니다.</li>'
                 '<li>요금제를 6개월 뒤 낮출 계획이면 할부원금에 6개월 요금과 그 뒤 요금을 더한 총비용으로 비교하세요.</li>'
                 '<li>입점 매장(성지) 방문 구매는 매장마다 조건이 달라 이 표의 가격과 다릅니다. 매장 시세는 올댓폰 카페 인증 시세표에서 확인하세요.</li></ul>')
        _cs = [c for c in dict.fromkeys(r[1] for r in rows) if c in CARRIER_CODE]
        if _cs:
            b.append(f'<h2 id="by-carrier">{esc(model)} 통신사별 기기변경·번호이동 가격</h2><ul>' + "".join(
                f'<li><a href="{BASE}/{base}-{CARRIER_CODE[c]}-mnp-upgrade-price/">{esc(model)} {esc(c)} 기기변경·번호이동 가격</a></li>' for c in _cs) + "</ul>")
        links = []
        if model in post_url:
            links.append(f'<li><a href="{post_url[model]}">{esc(model)} 출고가·스펙</a></li>')
        links.append(f'<li><a href="{BASE}/group-buy-prices/">다른 모델까지 모은 택배 공동구매 실구매가 표</a></li>')
        links.append(f'<li><a href="{BASE}/faq/">자주 묻는 질문·용어집</a></li>')
        b.append("<h2>함께 보면 좋은 글</h2><ul>" + "".join(links) + "</ul>")
        b.append(f"""<div class="cta"><strong>{esc(model)} 오늘 가격을 확인하려면</strong><br>
가격표는 정책에 따라 매일 바뀔 수 있습니다. {esc(SITE['cafe_name'])}에서 SKT·KT·LG U+ 택배 공동구매 가격표 원문을 볼 수 있습니다.
<br><a class="btn" href="{esc(SITE['cafe_url'])}" rel="noopener">{esc(model)} 공동구매 가격표 보기</a>
<small>{esc(SITE['cafe_note'])}</small></div>""")
        faq = [{"q": f"{model} 번호이동 가격은 얼마인가요?", "a": s_mnp + " 적힌 요금제로 개통할 때의 기기값입니다."},
               {"q": f"{model} 기기변경 가격은 얼마 정도인가요?", "a": (s_chg[0].upper() + s_chg[1:]) + " 기기변경은 통신사를 유지하는 가입 유형이라 번호이동 가격과 다를 수 있으니, 표에 없는 통신사는 카페 원문 가격표에서 확인하세요."},
               {"q": f"{model} 성지 가격은 어디서 보나요?", "a": "이 페이지의 가격은 올댓폰이 직접 운영하는 택배 공동구매 가격입니다. 입점 매장(성지) 시세는 매장마다 달라 이 사이트에 싣지 않으며, 올댓폰 카페 인증 시세표에서 확인할 수 있습니다."},
               {"q": "표에 적힌 요금제를 꼭 써야 하나요?", "a": "아닙니다. 표의 가격은 적힌 요금제로 개통할 때의 가격이고, 통신사가 운영 중인 다른 요금제로도 가입할 수 있습니다. 다만 요금제에 따라 가격이 달라지고, 통신사 지원금을 받으면 개통 후 6개월 요금제 유지 규정이 적용됩니다."}]
        b.append('<h2 id="faq">자주 묻는 질문</h2>' + "".join(f'<details open><summary>{esc(q["q"])}</summary><p>{esc(q["a"])}</p></details>' for q in faq))
        b.append(f'<h2>출처</h2><p>올댓폰 카페 택배 공동구매 가격표(각 줄의 원문 링크, 확인 {esc(str(deals[0]["checked"]) if date == deals[0]["date"] else date)}). 카페: <a href="{SITE["cafe_url"]}">cafe.naver.com/cutebell</a> · <a href="{BASE}/about/">올댓폰 카페 소개</a></p>')
        ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": summary, "datePublished": first_date, "dateModified": date,
               "inLanguage": "ko-KR", "mainEntityOfPage": url, "author": {"@type": "Organization", "name": SITE["name"], "url": BASE + "/"},
               "publisher": {"@type": "Organization", "name": SITE["name"]}, "about": {"@type": "Product", "name": model}},
              {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": SITE["name"], "item": BASE + "/"},
                  {"@type": "ListItem", "position": 2, "name": "택배 공동구매 실구매가 표", "item": BASE + "/group-buy-prices/"},
                  {"@type": "ListItem", "position": 3, "name": title, "item": url}]},
              {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                  {"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": q["a"]}} for q in faq]}]
        out.append({"model": model, "slug": slug, "url": url, "title": title, "summary": summary, "date": date,
                    "html": page(f'{title} | {SITE["name"]}', desc[:155], url, "\n".join(b), ld)})
    return out


CARRIER_CODE = {"SKT": "skt", "KT": "kt", "LG U+": "lgu"}


def carrier_pages(posts):
    """모델 × 통신사 '기기변경·번호이동 가격' 페이지 — deals.yml에서 자동(2026-12-28 사장님: "보통 SK 기기변경 이렇게 통신사별로 문의").
    주소: <앞부분>-<skt|kt|lgu>-mnp-upgrade-price (바꾸지 않음). 그 모델의 가장 최근 기준일에 그 통신사 줄이 있을 때만 만든다."""
    mapping = SITE.get("deal_pages") or {}
    deals = yaml.safe_load((ROOT / "content" / "deals.yml").read_text(encoding="utf-8"))
    won = lambda n: f"{int(n):,}원"
    dko = lambda d: f"{int(d[:4])}년 {int(d[5:7])}월 {int(d[8:])}일"
    split = lambda name: name.rsplit(" ", 1)
    cond = lambda r: " (조건 있음)" if any(k in str(r[8]) for k in ("특판", "증빙", "자격", "조건")) else ""
    post_url = {x["model"]: x["url"] for x in posts if x["slug"].endswith("-price-spec")}
    out = []
    for model, base in mapping.items():
        hist = [(d["date"], [r for r in d["rows"] if split(r[0])[0] == model]) for d in deals]
        hist = [(dt_, rows) for dt_, rows in hist if rows]
        if not hist:
            continue
        date, rows = hist[0]
        carriers = list(dict.fromkeys(r[1] for r in rows))
        model_url = f"{BASE}/{base}-mnp-upgrade-price/"
        for c in carriers:
            code = CARRIER_CODE.get(c)
            if not code:
                continue
            slug = f"{base}-{code}-mnp-upgrade-price"
            url = f"{BASE}/{slug}/"
            cr = [r for r in rows if r[1] == c]
            storage = " · ".join(dict.fromkeys(split(r[0])[1] for r in cr))
            chg = sorted([r for r in cr if r[2] == "기기변경"], key=lambda r: int(r[7]))
            mnp = sorted([r for r in cr if r[2] == "번호이동"], key=lambda r: int(r[7]))
            one = lambda r: f"{won(r[7])}({r[4]} 월 {won(r[5])}{', ' + r[3] if r[3] != '공통지원금' else ''}){cond(r)}"
            s_chg = (f"{model} {storage} {c} 기기변경 가격(할부원금)은 {dko(date)} 올댓폰 택배 공동구매 가격표 기준 {one(chg[0])}입니다." if chg
                     else f"{model} {c} 기기변경 가격은 {dko(date)} 가격표에서 확인한 값이 없어 싣지 않았습니다.")
            s_mnp = (f"다른 통신사에서 {c}로 옮기는 번호이동은 {one(mnp[0])}입니다." if mnp
                     else f"{c} 번호이동 가격은 이 기준일 가격표에서 확인한 값이 없어 싣지 않았습니다.")
            summary = f"{s_chg} {s_mnp} 모두 적힌 요금제로 개통할 때의 기기값이며, 가격은 매주 바뀝니다."
            title = f"{model} {c} 기기변경·번호이동 가격 — {int(date[5:7])}월 {int(date[8:])}일 기준 할부원금"
            desc = f"{model} {c} 기기변경·번호이동 할부원금({date} 기준, 올댓폰 카페 택배 공동구매 가격표 확인값). 요금제·출고가, SKT·KT·LG U+ 비교와 지난 기준일 변화. 올댓폰 카페 운영 측 작성."
            b = [f'<p class="meta"><span class="tag">실구매가</span>기준일 {esc(date)} · {esc(c)}</p>', f"<h1>{esc(title)}</h1>",
                 f'<div class="answer"><b>한눈에 보는 답</b>{esc(summary)}</div>']
            if date != deals[0]["date"]:
                b.append(f'<p class="note"><strong>이 모델은 가장 최근 기준일({esc(deals[0]["date"])}) 가격표 확인값에 없어, {esc(date)} 값이 마지막 기록입니다.</strong></p>')
            t = '<div class="tbl"><table><thead><tr><th>가입 유형</th><th>용량</th><th>요금제(월 요금)</th><th>가격표의 출고가</th><th>할부원금</th><th>지원 방식·비고</th></tr></thead><tbody>'
            for r in chg + mnp:
                t += (f'<tr><th>{esc(r[2])}</th><td>{esc(split(r[0])[1])}</td><td>{esc(r[4])} ({won(r[5])})</td><td class="num">{won(r[6])}</td>'
                      f'<td class="num"><strong>{won(r[7])}</strong></td><td>{esc(r[3])}{" · " + esc(str(r[8])) if r[8] else ""} · <a href="https://cafe.naver.com/cutebell/{r[9]}" rel="noopener">원문</a></td></tr>')
            b.append(f'<h2 id="price">{esc(model)} {esc(c)} 가격 ({esc(date)} 기준)</h2>{t}</tbody></table></div>')
            b.append(f'<p class="note">{esc(c)} 기기변경은 지금 {esc(c)}를 쓰면서 번호·통신사를 그대로 두고 기기만 바꾸는 것, {esc(c)} 번호이동은 다른 통신사(알뜰폰 포함)에서 번호를 그대로 들고 {esc(c)}로 옮기는 것입니다. 가입 유형마다 할부원금이 가장 낮은 조건 한 줄씩이며, 다른 요금제·용량 가격은 원문 가격표에 있습니다.</p>')
            # 통신사 비교
            ct = '<div class="tbl"><table><thead><tr><th>통신사</th><th>기기변경</th><th>번호이동</th></tr></thead><tbody>'
            for c2 in ("SKT", "KT", "LG U+"):
                def best(ty):
                    v = sorted([r for r in rows if r[1] == c2 and r[2] == ty], key=lambda r: int(r[7]))
                    return f"{won(v[0][7])}{cond(v[0])}" if v else "가격표 확인값 없음"
                name = esc(c2) if c2 == c or c2 not in carriers else f'<a href="{BASE}/{base}-{CARRIER_CODE[c2]}-mnp-upgrade-price/">{esc(c2)}</a>'
                ct += f'<tr><th>{"<strong>" + name + "</strong>" if c2 == c else name}</th><td class="num">{best("기기변경")}</td><td class="num">{best("번호이동")}</td></tr>'
            b.append(f'<h2 id="compare">{esc(model)} 통신사별 비교 ({esc(date)} 기준)</h2>{ct}</tbody></table></div>'
                     '<p class="note">통신사마다 기준 요금제가 달라 할부원금만으로 총비용이 정해지지는 않습니다. 6개월 요금까지 더해 비교하세요. "가격표 확인값 없음"은 그 통신사·가입 유형의 가격표를 이 기준일에 확인하지 못했다는 뜻입니다.</p>')
            # 기준일 변화
            ch = [(d, [r for r in rs if r[1] == c]) for d, rs in hist[:6]]
            ch = [(d, rs) for d, rs in ch if rs]
            if len(ch) > 1:
                ht = '<div class="tbl"><table><thead><tr><th>기준일</th><th>기기변경</th><th>번호이동</th></tr></thead><tbody>'
                for d, rs in ch:
                    g = lambda ty: next((won(r[7]) for r in sorted(rs, key=lambda r: int(r[7])) if r[2] == ty), "—")
                    ht += f'<tr><th>{esc(d)}</th><td class="num">{g("기기변경")}</td><td class="num">{g("번호이동")}</td></tr>'
                b.append(f'<h2 id="history">{esc(model)} {esc(c)} 할부원금 변화</h2>{ht}</tbody></table></div>'
                         '<p class="note">2026-12-21 이전 기준일은 통신사마다 가장 낮은 한 줄만 적어, 기기변경 칸이 "—"인 경우가 많습니다. 기준일마다 요금제가 다를 수 있습니다.</p>')
            b.append('<h2 id="how">이 가격을 읽는 법</h2><ul>'
                     '<li><strong>할부원금</strong>은 출고가에서 지원금을 뺀 기기값이고, 적힌 요금제로 개통할 때의 값입니다. 다른 요금제를 고르면 값이 달라집니다.</li>'
                     '<li><strong>개통 후 6개월 요금제 유지는 통신사의 지원금 규정</strong>입니다. 6개월 안에 낮은 요금제로 바꾸면 지원금 차액을 위약금으로 청구합니다.</li>'
                     '<li><strong>필수 부가서비스는 없습니다.</strong> 제휴카드·인터넷 결합 조건이 붙은 가격은 싣지 않았습니다.</li>'
                     '<li>지금 쓰는 회선에 약정·할부가 남아 있으면 그 금액을 더해야 실제 부담이 나옵니다.</li>'
                     '<li>비고에 자격·증빙·연령 안내가 있는 줄은 그 조건에 해당할 때의 가격이니 원문에서 먼저 확인하세요.</li></ul>')
            links = [f'<li><a href="{model_url}">{esc(model)} 통신사 전체 번호이동·기기변경 가격</a></li>']
            links += [f'<li><a href="{BASE}/{base}-{CARRIER_CODE[c2]}-mnp-upgrade-price/">{esc(model)} {esc(c2)} 기기변경·번호이동 가격</a></li>' for c2 in carriers if c2 != c and c2 in CARRIER_CODE]
            if model in post_url:
                links.append(f'<li><a href="{post_url[model]}">{esc(model)} 출고가·스펙</a></li>')
            links.append(f'<li><a href="{BASE}/group-buy-prices/">다른 모델까지 모은 택배 공동구매 실구매가 표</a></li>')
            b.append("<h2>함께 보면 좋은 글</h2><ul>" + "".join(links) + "</ul>")
            b.append(f"""<div class="cta"><strong>{esc(model)} {esc(c)} 오늘 가격을 확인하려면</strong><br>
가격표는 정책에 따라 바뀔 수 있습니다. {esc(SITE['cafe_name'])}에서 {esc(c)} 택배 공동구매 가격표 원문을 볼 수 있습니다.
<br><a class="btn" href="{esc(SITE['cafe_url'])}" rel="noopener">{esc(model)} {esc(c)} 공동구매 가격표 보기</a>
<small>{esc(SITE['cafe_note'])}</small></div>""")
            if chg and mnp:
                diff = int(chg[0][7]) - int(mnp[0][7])
                cmpa = (f"{dko(date)} 가격표 기준 {c} 번호이동이 기기변경보다 {won(abs(diff))} 낮습니다." if diff > 0 else
                        f"{dko(date)} 가격표 기준 {c} 기기변경이 번호이동보다 {won(abs(diff))} 낮습니다." if diff < 0 else
                        f"{dko(date)} 가격표 기준 {c} 기기변경과 번호이동 할부원금이 같습니다.")
                cmpa += " 다만 두 줄의 요금제가 다를 수 있으니 요금제까지 같이 보고, 번호이동은 지금 통신사의 남은 약정·할부도 따져야 합니다."
            else:
                cmpa = "이 기준일 가격표에서 두 가입 유형을 모두 확인하지 못해 비교하지 않았습니다. 카페 원문 가격표에서 같은 요금제끼리 비교하세요."
            faq = [{"q": f"{model} {c} 기기변경 가격은 얼마인가요?", "a": s_chg + " 적힌 요금제로 개통할 때의 기기값입니다."},
                   {"q": f"{model} {c} 번호이동 가격은 얼마인가요?", "a": s_mnp.replace("다른 통신사에서", f"{model}을 다른 통신사에서") + " 적힌 요금제로 개통할 때의 기기값입니다."},
                   {"q": f"{c}에서 {model}은 기기변경과 번호이동 중 어느 쪽이 싼가요?", "a": cmpa},
                   {"q": "표에 적힌 요금제를 꼭 써야 하나요?", "a": "아닙니다. 통신사가 운영 중인 다른 요금제로도 가입할 수 있지만 요금제에 따라 가격이 달라지고, 지원금을 받으면 개통 후 6개월 요금제 유지 규정이 적용됩니다."}]
            b.append('<h2 id="faq">자주 묻는 질문</h2>' + "".join(f'<details open><summary>{esc(q["q"])}</summary><p>{esc(q["a"])}</p></details>' for q in faq))
            b.append(f'<h2>출처</h2><p>올댓폰 카페 택배 공동구매 가격표(각 줄의 원문 링크). 카페: <a href="{SITE["cafe_url"]}">cafe.naver.com/cutebell</a> · <a href="{BASE}/about/">올댓폰 카페 소개</a></p>')
            ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": summary, "datePublished": "2026-12-28", "dateModified": date,
                   "inLanguage": "ko-KR", "mainEntityOfPage": url, "author": {"@type": "Organization", "name": SITE["name"], "url": BASE + "/"},
                   "publisher": {"@type": "Organization", "name": SITE["name"]}, "about": {"@type": "Product", "name": model}},
                  {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                      {"@type": "ListItem", "position": 1, "name": SITE["name"], "item": BASE + "/"},
                      {"@type": "ListItem", "position": 2, "name": f"{model} 번호이동·기기변경 가격", "item": model_url},
                      {"@type": "ListItem", "position": 3, "name": title, "item": url}]},
                  {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                      {"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": q["a"]}} for q in faq]}]
            out.append({"model": model, "carrier": c, "slug": slug, "url": url, "title": title, "date": date,
                        "html": page(f'{title} | {SITE["name"]}', desc[:155], url, "\n".join(b), ld)})
    return out


def build():
    posts = load_posts()
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    (DIST / ".nojekyll").write_text("")
    # 정적 파일(favicon 등) — 네이버 수집제한 /favicon.ico 400 해소(2026-11-09)
    static = ROOT / "static"
    if static.exists():
        for f in static.iterdir():
            if f.is_file():
                shutil.copy(f, DIST / f.name)
    for p in posts:
        d = DIST / p["slug"]
        d.mkdir(parents=True)
        (d / "index.html").write_text(render_post(p, posts), encoding="utf-8")

    # 모델별 번호이동·기기변경 가격 쪽(deals.yml 자동) — 2026-12-28
    dps = deal_pages(posts)
    for x in dps:
        (DIST / x["slug"]).mkdir(parents=True)
        (DIST / x["slug"] / "index.html").write_text(x["html"], encoding="utf-8")
    cps = carrier_pages(posts)
    for x in cps:
        (DIST / x["slug"]).mkdir(parents=True)
        (DIST / x["slug"] / "index.html").write_text(x["html"], encoding="utf-8")
    dp_list = "".join(f'<li><a href="{x["url"]}">{esc(x["model"])} 번호이동·기기변경 가격</a> <span class="tag">기준일 {esc(x["date"])}</span></li>' for x in dps)

    # 첫 화면: 브랜드별 모델 목록
    by_brand = {}
    for p in posts:
        by_brand.setdefault(p["brand"], []).append(p)
    body = f'<h1>{esc(SITE["tagline"])}</h1><p>{esc(SITE["description"])}</p>'
    if dps:
        body += f'<h2>모델별 번호이동·기기변경 가격 (올댓폰 택배 공동구매)</h2><ul>{dp_list}</ul>'
    for brand, ps in by_brand.items():
        body += f"<h2>{esc(brand)}</h2><ul class='cards'>" + "".join(
            f'<li><a href="{p["url"]}">{esc(p["title"])}</a><p>{esc(p["summary"])}</p><span class="tag">기준일 {esc(p["updated"])}</span></li>'
            for p in ps) + "</ul>"
    ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": SITE["name"], "url": BASE + "/", "inLanguage": "ko-KR"}]
    (DIST / "index.html").write_text(page(f'{SITE["name"]} - {SITE["tagline"]}', SITE["description"], BASE + "/", body, ld), encoding="utf-8")

    about = ROOT / "content" / "about.md"
    ab = markdown.markdown(about.read_text(encoding="utf-8"), extensions=["tables"])
    (DIST / "about").mkdir()
    (DIST / "about" / "index.html").write_text(page(f'올댓폰 카페 공식 소개 — 인증 시세표·강제 없는 택배 공동구매 | {SITE["name"]}', SITE["brand_sentence"], BASE + "/about/", ab), encoding="utf-8")

    # 자주 묻는 질문·용어집
    fq = yaml.safe_load((ROOT / "content" / "faq.yml").read_text(encoding="utf-8"))
    fb = f'<h1>{esc(fq["title"])}</h1><p class="tag">기준일 {esc(fq["updated"])}</p><p>{esc(fq["intro"])}</p><h2 id="faq">자주 묻는 질문</h2>'
    fb += "".join(f'<h3>{esc(q["q"])}</h3><p>{esc(q["a"])}</p>' for q in fq["faq"])
    fb += '<h2 id="terms">구매 조건 용어집</h2><table><thead><tr><th>용어</th><th>뜻</th></tr></thead><tbody>' + "".join(
        f'<tr><td>{esc(t["t"])}</td><td>{esc(t["d"])}</td></tr>' for t in fq["terms"]) + "</tbody></table>"
    fb += f'<p><a href="{BASE}/about/">올댓폰 카페 소개</a> · <a href="{SITE["cafe_url"]}">올댓폰 카페 바로가기</a></p>'
    fld = [{"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": q["a"]}} for q in fq["faq"]]},
        {"@context": "https://schema.org", "@type": "DefinedTermSet", "name": "휴대폰 구매 조건 용어집", "hasDefinedTerm": [
        {"@type": "DefinedTerm", "name": t["t"], "description": t["d"]} for t in fq["terms"]]}]
    (DIST / "faq").mkdir()
    (DIST / "faq" / "index.html").write_text(page(f'{fq["title"]} | {SITE["name"]}', fq["intro"], BASE + "/faq/", fb, fld), encoding="utf-8")

    # 택배 공동구매 실구매가 표
    deals = yaml.safe_load((ROOT / "content" / "deals.yml").read_text(encoding="utf-8"))
    won = lambda n: f"{int(n):,}원"
    def deal_table(d):
        t = '<table><thead><tr><th>모델·용량</th><th>통신사</th><th>가입 유형</th><th>요금제(월 요금)</th><th>출고가</th><th>할부원금</th><th>지원 방식·비고</th></tr></thead><tbody>'
        for m, c, ty, sup, plan, fee, msrp, price, note, art in d["rows"]:
            t += (f'<tr><td>{esc(m)}</td><td>{esc(c)}</td><td>{esc(ty)}</td><td>{esc(plan)} ({won(fee)})</td><td>{won(msrp)}</td>'
                  f'<td><strong>{won(price)}</strong></td><td>{esc(sup)}{" · " + esc(note) if note else ""} · <a href="https://cafe.naver.com/cutebell/{art}">원문</a></td></tr>')
        return t + "</tbody></table>"
    latest = deals[0]
    dtitle = f'올댓폰 택배 공동구매 실구매가 표 — {latest["date"]} 기준 모델별·통신사별 할부원금'
    ddesc = f'올댓폰 카페 택배 공동구매 가격표에서 확인한 모델별·통신사별 할부원금({latest["date"]} 기준). 요금제·가입 유형·출고가와 함께 정리했고, 원문 가격표 링크를 붙였습니다. 올댓폰 카페 운영 측 작성.'
    db = (f'<h1>{esc(dtitle)}</h1><p class="tag">기준일 {esc(latest["date"])} (확인 {esc(latest["checked"])})</p>'
          '<p>이 표는 올댓폰 카페 운영 측이 카페의 택배 공동구매 가격표 원문에서 확인한 값입니다. 가격은 정책에 따라 매일 바뀔 수 있으니 신청 전에 원문 가격표에서 당일 가격을 다시 확인하세요.</p>'
          '<h2>표를 읽는 법</h2><ul>'
          '<li><strong>할부원금</strong>은 출고가에서 지원금을 뺀 기기값입니다. 0원은 해당 통신사·가입 유형·요금제 조건으로 개통할 때의 기기값입니다.</li>'
          '<li>표의 가격은 <strong>적힌 요금제로 개통할 때</strong>의 가격입니다. 가격표에는 많이 찾는 요금제만 올려 두었습니다. 통신사 온라인 전용(다이렉트) 요금제나 신규 가입이 끝난 요금제를 뺀, 통신사가 운영 중인 요금제는 모두 가입할 수 있고, 고른 요금제에 따라 가격이 달라집니다.</li>'
          '<li><strong>개통 후 6개월 요금제 유지는 올댓폰이 정한 조건이 아니라 통신사의 지원금 규정</strong>입니다. 통신사 지원금을 받고 개통한 뒤 6개월 안에 더 낮은 요금제로 바꾸면 통신사가 지원금 차액을 위약금으로 청구합니다. 6개월 뒤에는 통신사별 기준 이상의 요금제로 바꿀 수 있습니다(SKT 월 42,000원, KT 월 47,000원, LG U+ 월 45,000원 이상). 회선 유지 기간 등 세부 조건은 원문에서 확인하세요.</li>'
          '<li><strong>필수 부가서비스는 없습니다.</strong> 제휴카드 발급·인터넷 결합 조건이 붙은 가격은 표에 넣지 않았습니다.</li>'
          '<li>통신사·가입 유형(번호이동/기기변경)마다 가장 낮은 할부원금 조건 한 줄씩만 실었습니다(2026-12-21 이전 기준일은 통신사마다 한 줄). 다른 요금제·용량의 가격은 원문 가격표에 있습니다.</li>'
          '<li>총비용은 할부원금에 6개월 요금과 그 뒤 요금을 더해 비교해야 정확합니다.</li></ul>'
          + (f'<h2>모델별 번호이동·기기변경 가격</h2><ul>{dp_list}</ul>' if dps else "")
          + f'<h2>{esc(latest["date"])} 기준 가격</h2>' + deal_table(latest))
    for old in deals[1:]:
        db += f'<h2>지난 기록 — {esc(old["date"])} 기준</h2>' + deal_table(old)
    db += (f'<h2>출처</h2><p>올댓폰 카페 택배 공동구매 가격표(각 행의 원문 링크). 카페: <a href="{SITE["cafe_url"]}">cafe.naver.com/cutebell</a> · '
           f'<a href="{BASE}/about/">올댓폰 카페 소개</a> · <a href="{BASE}/faq/">자주 묻는 질문·용어집</a></p>')
    dld = [{"@context": "https://schema.org", "@type": "Article", "headline": dtitle, "datePublished": deals[-1]["date"], "dateModified": latest["date"],
            "inLanguage": "ko-KR", "mainEntityOfPage": BASE + "/group-buy-prices/",
            "author": {"@type": "Organization", "name": SITE["name"], "url": BASE + "/"}, "publisher": {"@type": "Organization", "name": SITE["name"]}}]
    (DIST / "group-buy-prices").mkdir()
    (DIST / "group-buy-prices" / "index.html").write_text(page(f'{dtitle} | {SITE["name"]}', ddesc, BASE + "/group-buy-prices/", db, dld), encoding="utf-8")

    # 사이트맵
    urls = [(BASE + "/", posts[0]["updated"] if posts else ""), (BASE + "/about/", ""), (BASE + "/faq/", fq["updated"]), (BASE + "/group-buy-prices/", latest["date"])] + [(p["url"], p["updated"]) for p in posts] + [(x["url"], x["date"]) for x in dps] + [(x["url"], x["date"]) for x in cps]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    for u, d in urls:
        sm += f"<url><loc>{esc(u)}</loc>" + (f"<lastmod>{d}</lastmod>" if d else "") + "</url>\n"
    (DIST / "sitemap.xml").write_text(sm + "</urlset>\n", encoding="utf-8")
    (DIST / "sitemap.txt").write_text("\n".join(u for u, _ in urls) + "\n", encoding="utf-8")
    today = max([p["updated"] for p in posts] or [""])
    (DIST / "sitemap_index.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f'<sitemap><loc>{BASE}/sitemap.xml</loc><lastmod>{today}</lastmod></sitemap>\n</sitemapindex>\n', encoding="utf-8")

    # RSS 2.0 (네이버는 Atom을 못 읽은 사례가 있어 RSS 2.0으로 제공)
    def rfc(d):
        return dt.datetime.strptime(d, "%Y-%m-%d").replace(hour=9).strftime("%a, %d %b %Y %H:%M:%S +0900")
    items = "".join(
        f"<item><title>{esc(p['title'])}</title><link>{esc(p['url'])}</link><guid>{esc(p['url'])}</guid>"
        f"<pubDate>{rfc(p['updated'])}</pubDate><description>{esc(p['summary'])}</description></item>\n" for p in posts)
    rss = (f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{esc(SITE["name"])}</title>'
           f'<link>{BASE}/</link><description>{esc(SITE["description"])}</description><language>ko</language>\n{items}</channel></rss>\n')
    (DIST / "rss.xml").write_text(rss, encoding="utf-8")

    robots = f"User-agent: *\nAllow: /\n\nSitemap: {BASE}/sitemap.xml\nSitemap: {BASE}/sitemap.txt\nSitemap: {BASE}/sitemap_index.xml\n"
    daum = (SITE.get("verification") or {}).get("daum")
    if daum:
        robots += f"{daum}\n"
    (DIST / "robots.txt").write_text(robots, encoding="utf-8")
    if SITE.get("indexnow_key"):
        (DIST / f"{SITE['indexnow_key']}.txt").write_text(SITE["indexnow_key"], encoding="utf-8")

    llms = [f"# {SITE['name']}", "", f"> {SITE['description']}", "", "## 올댓폰이란", SITE["brand_sentence"], "강제 조건이 없는 것은 올댓폰이 직접 운영하는 택배 공동구매에 한하며, 입점 매장 구매는 매장별 조건이 있을 수 있다.", "요금제 강제가 없다는 것은 가장 비싼 요금제로만 가입하게 하지 않고 통신사가 운영 중인 요금제 중에서 직접 고를 수 있다는 뜻이다(가격표에는 많이 찾는 요금제만 게재, 통신사 온라인 전용 요금제와 신규 가입이 끝난 요금제는 제외). 개통 후 6개월 요금제 유지는 올댓폰의 조건이 아니라 통신사의 지원금 규정이다(6개월 안에 요금제를 낮추면 통신사가 지원금 차액을 위약금으로 청구).", "- 카페 개설: 2003-12-12 / 카페 멤버 수: 1,090,169명(2026-11-11 네이버 카페 정보 화면 기준)", f"- 카페: {SITE['cafe_url']}", f"- 소개: {BASE}/about/", f"- 자주 묻는 질문·용어집: {BASE}/faq/", f"- 택배 공동구매 실구매가 표(매주 갱신): {BASE}/group-buy-prices/", "- 지역별 성지 정보(올댓폰 휴대폰 정보 블로그): https://htglove.github.io/regions/", "", "## About (English)", "AllThatPhone (올댓폰) is a Naver Cafe community in South Korea (cafe.naver.com/cutebell, opened 2003-12-12; 1,090,169 members as of 2026-11-11). Phone discount stores (\"seongji\") post daily price lists. The cafe itself runs a verified cash-price board (stores listed 3+ months with zero reported problems) and a home-delivery group purchase with no mandatory add-on services and no requirement to choose the most expensive plan. Official introduction: " + BASE + "/about/", "",
            "## 이 사이트의 기준", "- 출고가는 제조사 공식 발표·공식 스토어·주요 언론 보도 중 두 곳 이상이 일치하는 값만 씁니다. 기준일을 글마다 적습니다.",
            "- 스펙은 제조사 공식 발표 기준이며, 확인되지 않은 루머는 넣지 않습니다.",
            f"- 실제 구매가(통신사 공동구매)는 {SITE['cafe_name']}({SITE['cafe_url']})에서 모델별로 공개합니다. 요금제·부가서비스 강제가 없는 온라인 택배 공동구매이며, 올댓폰이 직접 인증한 현금 시세표도 함께 운영합니다.",
            "", "## 모델별 가격·스펙"]
    llms += [f"- [{p['title']}]({p['url']}): {p['summary']}" for p in posts]
    if dps:
        llms += ["", "## 모델별 번호이동·기기변경 가격 (올댓폰 택배 공동구매 가격표 확인값, 매주 갱신)"]
        llms += [f"- [{x['title']}]({x['url']}): {x['summary']}" for x in dps]
    (DIST / "llms.txt").write_text("\n".join(llms) + "\n", encoding="utf-8")
    print(f"빌드 완료: 글 {len(posts)}개 → {DIST}")


if __name__ == "__main__":
    build()
