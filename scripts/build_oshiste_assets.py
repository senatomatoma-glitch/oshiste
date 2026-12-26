#!/usr/bin/env python3
"""오시스테(推しステ) PWA 아이콘 + 전용 공유 썸네일(og-image) 생성.

출력
  assets/icons/icon-192.png          192×192  (manifest any)
  assets/icons/icon-512.png          512×512  (manifest any + maskable)
  assets/icons/apple-touch-icon.png  180×180  (iOS 홈 화면)
  assets/og-image.png                1200×630 (OG / twitter:image)

규칙
  - 아이콘은 투명 여백 없는 #FFFDFB 정사각 불투명 배경(RGB, 알파 없음)에 캐릭터를 중앙 정렬.
  - og-image 는 핑크→크림→민트 그라데이션 + 마스코트 + 브랜드 텍스트.
  - 글꼴에 없는 글자는 그리지 않고 오류로 멈춘다(깨진 네모 0건).

필요: Pillow, fontTools(선택 — 있으면 글리프 커버리지를 미리 검증)
"""
from __future__ import annotations

import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARK_PATH = os.path.join(BASE, "assets", "oshiste-mark.png")
ICON_DIR = os.path.join(BASE, "assets", "icons")
OG_PATH = os.path.join(BASE, "assets", "og-image.png")
OG_JA_PATH = os.path.join(BASE, "assets", "og-image-ja.png")

BG = "#FFFDFB"
PINK = "#F2789B"
PINK_SOFT = "#FFF1F6"
PINK_LINE = "#FFD9E5"
INK = "#4A3F44"
MUTED = "#7A6B70"
MINT_STRONG = "#2E7D64"
ACCENT_STRONG = "#C43D68"

# 리눅스(Pillow) · macOS 공통 후보 — 한글·일본어(가나·한자)·영문 모두 있는 CJK 글꼴 우선
FONT_BOLD_CANDIDATES = (
    "/workspace/handoffs/🎟️-705호-후기-카드-이미지/fonts/NotoSansKR-Bold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc",
)
FONT_REGULAR_CANDIDATES = (
    "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc",
)


def _find_font(candidates):
    for path in candidates:
        if os.path.exists(path):
            return path
    raise SystemExit("build_oshiste_assets: CJK 글꼴을 찾을 수 없어요: %s" % (candidates,))


def _assert_glyphs(font_path, texts):
    """fontTools 가 있으면 글꼴에 없는 글자가 있는지 미리 검사한다."""
    try:
        from fontTools.ttLib import TTFont
    except Exception:  # noqa: BLE001 - 없으면 렌더 결과 시각 확인으로 대신
        return
    font = TTFont(font_path, fontNumber=0)
    cmap = font.getBestCmap() or {}
    missing = sorted({c for t in texts for c in t if c != " " and ord(c) not in cmap})
    if missing:
        raise SystemExit("build_oshiste_assets: 글꼴에 없는 글자 %r (%s)" % (missing, font_path))


def _mark():
    mark = Image.open(MARK_PATH).convert("RGBA")
    bbox = mark.getbbox()
    if bbox:
        mark = mark.crop(bbox)
    return mark


def make_icon(size: int, out_path: str):
    """#FFFDFB 정사각 불투명 배경 + 블러시 원 + 중앙 캐릭터(알파 여백 0)."""
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    img = Image.new("RGB", (size, size), BG)
    draw = ImageDraw.Draw(img)
    # 아주 옅은 핑크 원(불투명) — 캐릭터 뒤 은은한 받침
    pad = int(round(size * 0.06))
    draw.ellipse([pad, pad, size - pad, size - pad], fill=PINK_SOFT)
    # 은은한 라운드 프레임(정사각 배경 위, 투명 없음)
    bw = max(2, int(round(size * 0.012)))
    draw.rounded_rectangle([bw, bw, size - bw, size - bw], radius=int(round(size * 0.22)),
                           outline=PINK_LINE, width=bw)
    mark = _mark()
    # 캐릭터가 아이콘의 약 68% — maskable 안전영역(중앙 80% 원) 안에 몸통이 들어온다.
    target = int(round(size * 0.68))
    ratio = target / max(mark.size)
    nw, nh = max(1, round(mark.width * ratio)), max(1, round(mark.height * ratio))
    mark = mark.resize((nw, nh), Image.LANCZOS)
    x = (size - nw) // 2
    y = (size - nh) // 2
    img.paste(mark, (x, y), mark)
    img.save(out_path, "PNG", optimize=True)
    return img


def _gradient(size):
    """#FFF5F8 → #FFFDFB → #F0FCF7 가로 그라데이션(작은 판에서 계산 후 확대)."""
    stops = [(0.0, (255, 245, 248)), (0.5, (255, 253, 251)), (1.0, (240, 252, 247))]
    w, h = 240, 126
    small = Image.new("RGB", (w, h))
    px = small.load()
    for x in range(w):
        t = x / (w - 1)
        for i in range(len(stops) - 1):
            t0, c0 = stops[i]
            t1, c1 = stops[i + 1]
            if t0 <= t <= t1:
                k = (t - t0) / (t1 - t0)
                col = tuple(round(c0[j] + (c1[j] - c0[j]) * k) for j in range(3))
                break
        else:
            col = stops[-1][1]
        for y in range(h):
            px[x, y] = col
    return small.resize(size, Image.BICUBIC)


def _fit_font(font_path, text, max_width, start_size, min_size=24):
    size = start_size
    while size >= min_size:
        font = ImageFont.truetype(font_path, size)
        if font.getlength(text) <= max_width:
            return font
        size -= 2
    return ImageFont.truetype(font_path, min_size)


def _og_base():
    """OG 카드 공통 바탕 — 파스텔 그라데이션 + 블롭 + 오른쪽 마스코트 카드(글자 없음)."""
    W, H = 1200, 630
    img = _gradient((W, H)).convert("RGBA")

    # 부드러운 파스텔 블롭(핑크·민트)
    blob = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(blob)
    bd.ellipse([-140, -190, 360, 260], fill=(242, 120, 155, 46))
    bd.ellipse([860, 390, 1360, 840], fill=(168, 230, 207, 92))
    bd.ellipse([640, -120, 1000, 220], fill=(255, 184, 206, 54))
    blob = blob.filter(ImageFilter.GaussianBlur(70))
    img = Image.alpha_composite(img, blob)

    # 오른쪽 마스코트 카드(흰 라운드 + 그림자)
    card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cx0, cy0, cx1, cy1 = 742, 66, 1136, 564
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle([cx0 + 4, cy0 + 14, cx1 + 4, cy1 + 14], radius=56, fill=(196, 61, 104, 46))
    shadow = shadow.filter(ImageFilter.GaussianBlur(26))
    img = Image.alpha_composite(img, shadow)
    cd.rounded_rectangle([cx0, cy0, cx1, cy1], radius=56, fill=(255, 255, 255, 236), outline=(255, 217, 229, 255), width=4)
    img = Image.alpha_composite(img, card)

    # 마스코트
    mark = _mark()
    mh = 372
    ratio = mh / mark.height
    mark = mark.resize((round(mark.width * ratio), mh), Image.LANCZOS)
    mx = (cx0 + cx1 - mark.width) // 2
    my = (cy0 + cy1 - mark.height) // 2
    img.alpha_composite(mark, (mx, my))
    return img


def _og_kicker(draw, bold_path, kicker, x=84):
    """상단 배지 점 3개 + 핑크 킥커 알약."""
    for i, col in enumerate((PINK, "#FFB8CE", "#A8E6CF")):
        ox = x + 12 + i * 30
        draw.ellipse([ox - 10, 84 - 10, ox + 10, 84 + 10], fill=col)
    kicker_font = ImageFont.truetype(bold_path, 27)
    kw = int(kicker_font.getlength(kicker))
    pad_x, bh = 26, 58
    bx0, by0 = x, 124
    draw.rounded_rectangle([bx0, by0, bx0 + kw + pad_x * 2, by0 + bh], radius=bh // 2, fill=PINK)
    draw.text((bx0 + pad_x, by0 + bh // 2), kicker, font=kicker_font, fill="#FFFFFF", anchor="lm")
    return kicker_font


def make_og_image(out_path: str):
    bold_path = _find_font(FONT_BOLD_CANDIDATES)
    reg_path = _find_font(FONT_REGULAR_CANDIDATES)
    title = "推しステ"
    kicker = "アイドル・K-POP・地下アイドル・ライブガイド"
    sub = "アイドル公演日程 × ライブイベント周辺のおすすめ宿"
    url_text = "oshiste.com"
    _assert_glyphs(bold_path, [title, kicker])
    _assert_glyphs(reg_path, [sub, url_text])

    img = _og_base()
    draw = ImageDraw.Draw(img)
    x = 84
    _og_kicker(draw, bold_path, kicker, x)

    # 메인 타이틀
    title_font = _fit_font(bold_path, title, max_width=632, start_size=88, min_size=54)
    ty = 244
    draw.text((x, ty), title, font=title_font, fill=INK)
    tw = int(title_font.getlength(title))
    # 타이틀 아래 핑크 액센트 바
    draw.rounded_rectangle([x, ty + 112, x + min(240, max(140, tw // 3)), ty + 124], radius=6, fill=PINK)

    # 서브 문구
    sub_font = _fit_font(reg_path, sub, max_width=632, start_size=40, min_size=26)
    draw.text((x, ty + 158), sub, font=sub_font, fill=MINT_STRONG)

    # 하단 URL
    url_font = ImageFont.truetype(reg_path, 24)
    draw.text((x, 546), url_text, font=url_font, fill=MUTED)

    out = img.convert("RGB")
    out.save(out_path, "PNG", optimize=True)
    return out


def make_og_image_ja(out_path: str):
    """100% 일본어 OG 카드(@oshiste_jp·일본어 링크용) — 1200×630.

    본문 타이틀: 推しステ（オシステ） / 서브: アイドル公演日程 × ライブ周辺のおすすめ宿
    한글 글자 0건(문자열에 한글이 있으면 멈춘다). 마스코트·배경은 og-image.png 와 같은 바탕을 쓴다.
    """
    bold_path = _find_font(FONT_BOLD_CANDIDATES)
    reg_path = _find_font(FONT_REGULAR_CANDIDATES)
    title_main = "推しステ"
    title_suffix = "（オシステ）"
    kicker = "アイドル・K-POP・地下アイドル・ライブガイド"
    sub = "アイドル公演日程 × ライブ周辺のおすすめ宿"
    url_text = "oshiste.com"
    hangul = [c for c in (title_main + title_suffix + kicker + sub + url_text) if "\uac00" <= c <= "\ud7a3"]
    if hangul:
        raise SystemExit("build_oshiste_assets: JA OG 카드에 한글 글자 %r" % (hangul,))
    _assert_glyphs(bold_path, [title_main, title_suffix, kicker])
    _assert_glyphs(reg_path, [sub, url_text])

    img = _og_base()
    draw = ImageDraw.Draw(img)
    x = 84
    _og_kicker(draw, bold_path, kicker, x)

    # 메인 타이틀: 큰 推しステ + 바로 옆에 작은 （オシステ） — 같은 베이스라인
    ty = 244
    main_font = _fit_font(bold_path, title_main, max_width=380, start_size=88, min_size=54)
    main_w = int(round(main_font.getlength(title_main)))
    suffix_font = _fit_font(bold_path, title_suffix, max_width=632 - main_w, start_size=46, min_size=30)
    baseline = ty + main_font.getmetrics()[0]
    draw.text((x, baseline), title_main, font=main_font, fill=INK, anchor="ls")
    # 전각 괄호 （ 의 왼쪽 여백만큼 살짝 당겨 한 덩어리 타이틀처럼 보이게 한다.
    suffix_x = x + main_w - 12
    draw.text((suffix_x, baseline), title_suffix, font=suffix_font, fill=INK, anchor="ls")
    tw = (suffix_x - x) + int(round(suffix_font.getlength(title_suffix)))

    # 타이틀 아래 핑크 액센트 바(기존 카드와 같은 높이)
    draw.rounded_rectangle([x, ty + 112, x + min(240, max(140, tw // 3)), ty + 124], radius=6, fill=PINK)

    # 서브 문구
    sub_font = _fit_font(reg_path, sub, max_width=632, start_size=40, min_size=26)
    draw.text((x, ty + 158), sub, font=sub_font, fill=MINT_STRONG)

    # 하단 URL
    url_font = ImageFont.truetype(reg_path, 24)
    draw.text((x, 546), url_text, font=url_font, fill=MUTED)

    out = img.convert("RGB")
    out.save(out_path, "PNG", optimize=True)
    return out


def main():
    made = []
    for name, size in (("icon-192.png", 192), ("icon-512.png", 512), ("apple-touch-icon.png", 180)):
        path = os.path.join(ICON_DIR, name)
        make_icon(size, path)
        made.append(path)
    make_og_image(OG_PATH)
    made.append(OG_PATH)
    make_og_image_ja(OG_JA_PATH)
    made.append(OG_JA_PATH)
    for path in made:
        im = Image.open(path)
        print("ASSET %s %dx%d %s %d bytes" % (os.path.relpath(path, BASE), im.width, im.height, im.mode,
                                               os.path.getsize(path)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
