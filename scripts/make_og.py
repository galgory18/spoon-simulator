#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""수저 시뮬레이터 — OG 공유 이미지(1200×630) 생성기.

경제지 표지처럼: 종이바탕 #F7F4EE · 딥 잉크 #14181F · 1px 룰 · 벽돌(#B43A2F)/딥그린(#1F6E58).
PIL로 직접 그린다(외부 이미지·네트워크 없음).
"""
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OG_DIR = os.path.join(ROOT, "assets", "og")

FONT_SERIF = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf"
FONT_SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
FONT_MONO = "/usr/share/fonts/pickle-hwp/NotoSansMonoCJKkr-Regular.ttf"

PAPER = (247, 244, 238)
INK = (20, 24, 31)
MUTED = (107, 101, 88)
RULE = (213, 206, 191)
BRICK = (180, 58, 47)
GREEN = (31, 110, 88)

W, H = 1200, 630
M = 64


def _font(path, size, fallback=FONT_SANS):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.truetype(fallback, size)


def _wrap(draw, text, font, max_width):
    """한글 포함 텍스트를 픽셀 폭 기준으로 줄바꿈 (어절 우선)."""
    lines = []
    for para in text.split("\n"):
        if not para:
            lines.append("")
            continue
        words = para.split(" ")
        cur = ""
        for w in words:
            trial = (cur + " " + w).strip()
            if draw.textlength(trial, font=font) <= max_width or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
    return lines


def _fit_lines(draw, text, font_path, max_size, min_size, max_width, max_lines):
    size = max_size
    while size >= min_size:
        f = _font(font_path, size)
        lines = _wrap(draw, text, f, max_width)
        if len(lines) <= max_lines and all(draw.textlength(l, font=f) <= max_width for l in lines):
            return f, lines, size
        size -= 2
    f = _font(font_path, min_size)
    return f, _wrap(draw, text, f, max_width), min_size


def _won_ko(v):
    v = float(v)
    if v >= 100000000:
        e = v / 100000000.0
        return ("%g" % e) + "억 원"
    if v >= 10000000:
        return format(int(round(v / 10000.0)), ",") + "만 원"
    if v >= 10000:
        return format(int(round(v / 10000.0)), ",") + "만 원"
    return format(int(round(v)), ",") + "원"


def make_og(path, overline, title, kicker=None, kicker_color=BRICK, footer_right="측정 주 2026-52 · 2026-12-20 에디션", masthead_right="2026-52 / 2026.12.23."):
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)

    # 상단 마스트헤드
    f_brand = _font(FONT_SERIF, 22)
    d.text((M, 34), "THE SPOON REPORT", font=f_brand, fill=INK)
    f_sub = _font(FONT_SANS, 15)
    d.text((M + 260, 40), "수저 시뮬레이터", font=f_sub, fill=MUTED)
    d.text((W - M - d.textlength(masthead_right, font=f_sub), 40), masthead_right, font=f_sub, fill=MUTED)
    d.rectangle([0, 74, W, 76], fill=INK)
    d.line([(M, 82), (W - M, 82)], fill=INK, width=1)

    # 오버라인
    f_over = _font(FONT_SANS, 17)
    d.text((M, 104), overline, font=f_over, fill=MUTED)

    # 제목
    f_title, lines, _ = _fit_lines(d, title, FONT_SERIF, 62, 34, W - 2 * M, 3)
    y = 140
    lh = int(f_title.size * 1.30)
    for line in lines:
        d.text((M, y), line, font=f_title, fill=INK, stroke_width=1, stroke_fill=INK)
        y += lh

    # 강조 숫자/문구
    if kicker:
        f_k = _font(FONT_SERIF, 42)
        y = max(y + 6, 380)
        d.text((M, y), kicker, font=f_k, fill=kicker_color, stroke_width=1, stroke_fill=kicker_color)

    # 하단 룰 + 푸터
    d.rectangle([0, H - 78, W, H - 76], fill=INK)
    f_foot = _font(FONT_SANS, 16)
    d.text((M, H - 56), "수저 시뮬레이터 · 투자 권유 아님 · 교육용 비교 시뮬레이션", font=f_foot, fill=MUTED)
    d.text((M, H - 32), "데이터 GenRank.com 공개 지수 · 수익률은 가정", font=f_foot, fill=MUTED)
    rw = d.textlength(footer_right, font=f_foot)
    d.text((W - M - rw, H - 44), footer_right, font=f_foot, fill=MUTED)

    # 우측 상단 붉은 점 (신문 마스트헤드 장식)
    d.rectangle([W - M - 8, 36, W - M, 44], fill=BRICK)

    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, "PNG", optimize=True)
    return path


def build_all(snapshot, params, site_root=None):
    """모든 OG 이미지를 만든다. snapshot: data/snapshot.json dict."""
    root = site_root or ROOT
    og = os.path.join(root, "assets", "og")
    os.makedirs(og, exist_ok=True)
    made = []

    ko = snapshot["langs"]["ko"]
    cats = ko["categories"]
    foot = "측정 주 %s · %s 에디션" % (ko["week"], ko["edition"])
    mright = "%s / %s." % (ko["week"], ko["edition"].replace("-", "."))

    made.append(make_og(
        os.path.join(og, "default.png"),
        "GENRANK 개발·영상 공모전 2027 · 개발 트랙",
        "AI가 1위로 추천한 동네·기업만 사면, 10년 뒤 얼마 남을까?",
        kicker="금·은·동수저 · 10년 자산 비교 시뮬레이터",
        kicker_color=INK,
        footer_right=foot, masthead_right=mright,
    ))

    ai_dsr = params["strategies"]["ai"]["dsr_cap"] * 100
    spoon_titles = {
        "bronze": "동수저로 10년 — AI 1위만 사면? DSR %d%% 영끌의 결말" % int(round(ai_dsr)),
        "silver": "은수저로 10년 — AI 1위만 사면 금리 하락기엔 이긴다?",
        "gold": "금수저로 10년 — AI 1위 집중, 금리 오르면 은수저로 추락",
    }
    for sp in ("bronze", "silver", "gold"):
        spp = params["spoons"][sp]
        over = "출발: %s · %s" % (spp["name"], _won_ko(spp["initial"]))
        kick = "월 %s · 출발 %s" % (_won_ko(spp["income"]), _won_ko(spp["initial"]))
        made.append(make_og(os.path.join(og, "spoon-%s.png" % sp), over, spoon_titles[sp], kicker=kick, kicker_color=INK,
                            footer_right=foot, masthead_right=mright))

    for key in ko["order"]:
        c = cats[key]
        leader = c["leaders"][0] if c.get("leaders") else [c["name"], 0]
        made.append(make_og(
            os.path.join(og, "category-%s.png" % key),
            "GenRank 지수 · %s" % c["name"],
            "%s 1위 — %s" % (c["name"], leader[0]),
            kicker="%s점 · 측정 주 %s" % (leader[1], c.get("week", ko["week"])),
            kicker_color=BRICK,
            footer_right=foot, masthead_right=mright,
        ))

    scen_label = {"down": "하락", "flat": "보합", "up": "상승"}
    scen_title = {
        "down": "금리가 내리면 AI 1위 집중이 이긴다 — 버틸 현금이 있다면",
        "flat": "금리가 그대로면 — AI 1위와 분산의 승부는 10년 뒤 갈린다",
        "up": "금리가 오르면 AI 1위 집중은 무너진다 — 금수저도 은수저로",
    }
    for sc in ("down", "flat", "up"):
        b = params["scenarios"][sc]["base_rate"]
        m = b + params["rates"]["mortgage_spread"]
        made.append(make_og(
            os.path.join(og, "scenario-%s.png" % sc),
            "금리 시나리오: %s · 기준금리 %.2f%%" % (scen_label[sc], b),
            scen_title[sc],
            kicker="기준금리 %.2f%% · 주담대 %.2f%%" % (b, m),
            kicker_color=GREEN if sc == "down" else BRICK,
            footer_right=foot, masthead_right=mright,
        ))

    return made


if __name__ == "__main__":
    import json
    snap = json.load(open(os.path.join(ROOT, "data", "snapshot.json"), encoding="utf-8"))
    prm = json.load(open(os.path.join(ROOT, "data", "model_params.json"), encoding="utf-8"))
    for p in build_all(snap, prm):
        print("og:", p)
