"""README 다이어그램(SVG) 생성기. 표준 라이브러리만 씁니다.

    python diagrams/build_diagrams.py

그림 내용의 근거(코드·문서):
  01  기존 v2 경로      experiments/sf/laya_v2.py, runner_v2.build_arm, methods_v2.(candidates, select_gp, run_v2)
  02  S1 독립 추론      research/laya_v5_s1_prereg.md, experiments/laya_v5/arch_questions.py, router_arch.ProbTable
  03  S1 A/B 한 라운드  research/laya_v5_arch_ab_prereg.md §6–7, experiments/sf/methods_s1.py
  04  편집 후보 한 칸   experiments/laya_v5/router_arch.py (Router.sample, apply_edit, check_edit, make_edits)
"""
from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent

FONT = ("Pretendard, 'Apple SD Gothic Neo', 'Noto Sans KR', 'Noto Sans CJK KR', "
        "'Malgun Gothic', 'Segoe UI', sans-serif")

PAL = {
    "laya":   dict(fill="#F1EEFC", stroke="#6E56CF", title="#3B2A8C"),
    "gp":     dict(fill="#E8F1FC", stroke="#2F6FB6", title="#173F6E"),
    "edit":   dict(fill="#E6F6F0", stroke="#2E8A64", title="#14503A"),
    "sim":    dict(fill="#F2F4F7", stroke="#667085", title="#1F2937"),
    "result": dict(fill="#FFF3E4", stroke="#D9822B", title="#7A3E07"),
    "muted":  dict(fill="#FFFFFF", stroke="#98A2B3", title="#475467"),
}
ZONE = {
    "laya": dict(fill="#FAF9FE", stroke="#C9BEF2", label="#5B45B5"),
    "gp":   dict(fill="#F6FAFE", stroke="#B7D0EE", label="#2F6FB6"),
    "edit": dict(fill="#F4FBF8", stroke="#B3DDCB", label="#2E8A64"),
    "sim":  dict(fill="#FAFBFC", stroke="#D0D5DD", label="#475467"),
}
BODY = "#344054"
MUTED = "#667085"
ARROW = "#475467"

TITLE_PX, BODY_PX = 14, 12.5
TITLE_LH, BODY_LH = 19, 17
PAD = 12


def text_w(s: str, px: float, bold: bool = False) -> float:
    """Rough rendered width; deliberately on the wide side (CJK fonts: Hangul = 1 em)."""
    w = 0.0
    for ch in s:
        o = ord(ch)
        if 0xAC00 <= o <= 0xD7A3 or 0x3130 <= o <= 0x318F:
            w += 1.0
        elif ch == " ":
            w += 0.28
        elif ch in "·.,:;'|!()[]{}":
            w += 0.34
        elif ch.isdigit():
            w += 0.57
        elif ch.isupper():
            w += 0.68
        elif ch.isascii():
            w += 0.56
        else:
            w += 0.75
    return w * px * (1.05 if bold else 1.0)


class Fig:
    def __init__(self, w: int, h: int, title: str, subtitle: str | None = None):
        self.w, self.h, self.items = w, h, []
        self.colors = set()
        self.t(24, 36, title, 18, 700, "#101828", "start")
        if subtitle:
            self.t(24, 58, subtitle, 12.5, 400, MUTED, "start")

    # -------------------------------------------------------------- primitives
    def t(self, x, y, s, px, weight, fill, anchor="middle"):
        self.items.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{px}" font-weight="{weight}" '
                          f'fill="{fill}" text-anchor="{anchor}">{escape(s)}</text>')

    def zone(self, x, y, w, h, label, kind, label_at="tl"):
        z = ZONE[kind]
        self.items.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{z["fill"]}" '
                          f'stroke="{z["stroke"]}" stroke-width="1.2" stroke-dasharray="5 4"/>')
        if label_at == "tl":
            self.t(x + 14, y + 22, label, 12.5, 700, z["label"], "start")
        elif label_at == "bl":
            self.t(x + 14, y + h - 12, label, 12.5, 700, z["label"], "start")

    def box(self, x, y, w, h, title, lines=(), kind="gp", dashed=False, title_px=TITLE_PX):
        p = PAL[kind]
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        self.items.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{p["fill"]}" '
                          f'stroke="{p["stroke"]}" stroke-width="1.5"{dash}/>')
        need = TITLE_LH + BODY_LH * len(lines)
        assert need + 2 * 8 <= h, f"box too short: {title!r} needs {need + 16}, has {h}"
        for s, px, bold in [(title, title_px, True)] + [(s, BODY_PX, False) for s in lines]:
            tw = text_w(s, px, bold)
            assert tw + 2 * PAD <= w, f"text too wide ({tw:.0f} + pad > {w}): {s!r}"
        cy = y + (h - need) / 2
        self.t(x + w / 2, cy + 14.5, title, title_px, 700, p["title"])
        for i, s in enumerate(lines):
            self.t(x + w / 2, cy + TITLE_LH + BODY_LH * i + 13, s, BODY_PX, 400, BODY)
        return dict(x=x, y=y, w=w, h=h, cx=x + w / 2, cy=y + h / 2, r=x + w, b=y + h)

    def diamond(self, cx, cy, w, h, label, kind="sim"):
        p = PAL[kind]
        pts = f"{cx},{cy - h / 2} {cx + w / 2},{cy} {cx},{cy + h / 2} {cx - w / 2},{cy}"
        self.items.append(f'<polygon points="{pts}" fill="{p["fill"]}" stroke="{p["stroke"]}" stroke-width="1.5"/>')
        self.t(cx, cy + 5, label, TITLE_PX, 700, p["title"])

    def arrow(self, pts, label=None, at=None, dashed=False, color=ARROW, lpx=12, lcolor=None):
        self.colors.add(color)
        d = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(pts))
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        mid = color.lstrip("#")
        self.items.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.6"{dash} '
                          f'stroke-linejoin="round" marker-end="url(#ah{mid})"/>')
        if label:
            if at is None:
                (x0, y0), (x1, y1) = pts[len(pts) // 2 - 1], pts[len(pts) // 2]
                at = ((x0 + x1) / 2, (y0 + y1) / 2)
            self.label(at[0], at[1], label, lpx, lcolor or color)

    def label(self, x, y, s, px=12, color=ARROW, anchor="middle"):
        w = text_w(s, px) + 10
        x0 = x - w / 2 if anchor == "middle" else x - 5
        self.items.append(f'<rect x="{x0:.1f}" y="{y - px * 0.78 - 3:.1f}" width="{w:.1f}" height="{px + 6:.1f}" '
                          f'rx="4" fill="#FFFFFF"/>')
        self.t(x if anchor == "middle" else x, y + px * 0.36, s, px, 600, color, anchor)

    def note(self, x, y, lines, px=12, color=MUTED, anchor="start"):
        for i, s in enumerate(lines):
            self.t(x, y + i * (px + 5), s, px, 400, color, anchor)

    def legend(self, y, items, x=24):
        for kind, s in items:
            p = PAL[kind]
            self.items.append(f'<rect x="{x}" y="{y - 10}" width="14" height="14" rx="3" fill="{p["fill"]}" '
                              f'stroke="{p["stroke"]}" stroke-width="1.4"/>')
            self.t(x + 20, y + 1.5, s, 12, 400, BODY, "start")
            x += 20 + text_w(s, 12) + 22

    def save(self, name):
        markers = "".join(
            f'<marker id="ah{c.lstrip("#")}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
            f'markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>'
            for c in sorted(self.colors))
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" '
               f'height="{self.h}" font-family="{escape(FONT)}">\n'
               f'<defs>{markers}</defs>\n'
               f'<rect width="{self.w}" height="{self.h}" fill="#FFFFFF"/>\n' + "\n".join(self.items) + "\n</svg>\n")
        (OUT / name).write_text(svg, encoding="utf-8")
        print("wrote", OUT / name)


# ====================================================================== 01 기존 v2
def fig_v2():
    f = Fig(860, 905, "기존 v2 · 원본 Laya 힌트가 GP의 특징과 사전값으로 들어가는 경로",
            "O3_gp_laya = runner_v2.build_arm(fset='tpl', prior='laya') · Laya는 사양마다 한 번, 탐색 중에는 호출하지 않음")
    f.zone(20, 80, 300, 770, "사양마다 한 번 · 탐색 전", "laya")
    f.zone(340, 80, 500, 770, "탐색 루프 · 라운드마다 12개 · 최대 100회", "gp")

    a = f.box(40, 120, 260, 60, "요구사항 + 모델 코드", ["1024토큰에 맞게 섹션으로 나눔"], "laya")
    b = f.box(40, 248, 260, 60, "원본 Laya · 미세조정 없음", ["섹션별 확률을 평균해 답 하나로"], "laya")
    c1 = f.box(40, 384, 260, 76, "① 템플릿 10개 빈칸 채우기", ["신호 X · 기준값 θ · 구간 W를 고름",
                                                         "→ 힌트 특징 함수 h(u)"], "laya")
    c2 = f.box(40, 478, 260, 94, "② 특징별 중요도 v_k", ["평균 1로 맞추고 [0.05, 20]로 자름",
                                                     "→ 힌트 차원의 길이척도 사전값",
                                                     "N(log(1/√v_k), 1²)"], "laya")
    f.arrow([(a["cx"], a["b"]), (b["cx"], b["y"])])
    f.arrow([(b["cx"], b["b"]), (c1["cx"], c1["y"])])
    f.arrow([(c1["cx"], c1["b"]), (c2["cx"], c2["y"])])
    f.note(40, 612, ["Laya가 받는 것: 요구사항 문장과 코드 섹션뿐", "후보 입력, ρ, 시뮬레이션 결과는",
                     "Laya에 들어가지 않습니다."])

    X, W = 380, 300
    i0 = f.box(X, 112, W, 56, "라운드 0 · 초기 설계", ["Sobol 12점을 실행"], "sim")
    t = f.box(X, 200, W, 56, "평가 기록", ["입력 u · 사양 여유값 ρ"], "sim")
    p = f.box(X, 288, W, 76, "후보 풀 생성", ["Sobol 192 · 극단값 64", "최고점 주변 신뢰영역 256 · 평가한 점 제외"], "gp")
    fe = f.box(X, 394, W, 56, "특징 변환", ["[u, 표준화한 h(u)]"], "gp")
    g = f.box(X, 482, W, 76, "GP로 12개 선택", ["기록으로 적합 · Matern-5/2 ARD", "LCB β=2 · Kriging believer 배치"], "gp")
    s = f.box(X, 590, W, 56, "Simulink 실행", ["선택한 12개 → ρ"], "sim")
    cx = X + W / 2
    f.diamond(cx, 706, 150, 66, "ρ < 0 ?")
    v = f.box(cx - 95, 776, 190, 56, "첫 반례 기록", ["탐색 종료"], "result")
    for u_, d_ in [(i0, t), (t, p), (p, fe), (fe, g), (g, s)]:
        f.arrow([(cx, u_["b"]), (cx, d_["y"])])
    f.arrow([(cx, s["b"]), (cx, 706 - 33)])
    f.arrow([(cx, 706 + 33), (cx, v["y"])], "예", at=(cx + 16, 758))
    f.arrow([(cx + 75, 706), (760, 706), (760, t["cy"]), (t["r"], t["cy"])], "아니오 · 기록에 추가", at=(760, 440))
    f.arrow([(c1["r"], fe["cy"]), (fe["x"], fe["cy"])], "h(u)", at=(340, fe["cy"]))
    f.arrow([(c2["r"], g["cy"] + 6), (g["x"], g["cy"] + 6)], "사전값", at=(340, g["cy"] + 6))
    f.legend(880, [("laya", "Laya 힌트"), ("gp", "GP 탐색"), ("sim", "시뮬레이션·기록"), ("result", "결과")])
    f.save("01_v2_laya_gp.svg")


# ====================================================================== 02 S1 독립 추론
def fig_s1():
    f = Fig(1040, 760, "S1 · 여섯 계열 체크포인트의 독립 추론",
            "같은 원본 Laya에서 계열마다 따로 미세조정 · ARCH 질문 행에는 각 체크포인트가 자기 계열 행만 답함")
    SX, SW = 360, 360
    top = f.box(SX, 84, SW, 60, "원본 Laya (다국어 기본 체크포인트)",
                ["계열마다 따로 미세조정 · 같은 설정 · 자기 계열 학습 행만"], "laya")
    fams = [
        ("F1 · 입력 신호", ["Q1 · 보기: 입력 포트 이름"], False),
        ("F2 · 시간 척도", ["Q2.신호 · 보기: 1, 2, 4, 8 등분"], False),
        ("F3 · 척도 안의 위치", ["Q3 / Q4 / Q5 (2·4·8 등분일 때)", "보기: 구간 [a, b] s"], False),
        ("F4 · 신호별 통계량", ["Q6.신호 · 보기: max, min, mean, slope"], False),
        ("F5 · 특징↑일 때 조건 여유값의 방향", ["Q7 · 신호·척도·위치·통계량 칸마다", "보기: lower, higher"], False),
        ("F6 · 제동 상태별 효과 · 페달 순위", ["state_* 3종 · 첫 실험에서는 로그에만"], True),
    ]
    y, boxes = 188, []
    for title, lines, dashed in fams:
        h = 58 if len(lines) == 1 else 74
        boxes.append(f.box(SX, y, SW, h, title, lines, "muted" if dashed else "laya", dashed=dashed))
        y += h + 12
    f.arrow([(top["cx"], top["b"]), (top["cx"], boxes[0]["y"])], "×6", at=(top["cx"] + 22, 166))

    mid = (boxes[0]["cy"] + boxes[-1]["cy"]) / 2
    inp = f.box(24, mid - 92, 270, 184, "ARCH 질문 938행",
                ["AT6b 268 · AT6c 268 · CC4 134 · CC5 268", "",
                 "한 행 = 상태 + 질문 하나",
                 "상태: 압축 모델 인코딩 + SPEC 헤더",
                 "질문: 원자 조건 · 역할 · 보기",
                 "잘린 행 0개"], "sim")
    bx = 326
    f.items.append(f'<path d="M{inp["r"]},{mid} L{bx},{mid}" stroke="{ARROW}" stroke-width="1.6" fill="none"/>')
    f.items.append(f'<path d="M{bx},{boxes[0]["cy"]} L{bx},{boxes[-1]["cy"]}" stroke="{ARROW}" '
                   f'stroke-width="1.6" fill="none"/>')
    for bb in boxes:
        f.arrow([(bx, bb["cy"]), (bb["x"], bb["cy"])])
    f.label(bx, boxes[0]["y"] - 16, "자기 계열 행만", 12, ARROW)

    rx = 760
    tab = f.box(800, mid - 84, 216, 168, "확률표",
                ["키: (사양, 원자 조건, qid)", "값: {보기: 확률}", "",
                 "F1–F5 → 라우터가 표본 추출", "F6 → 후보 로그에만"], "gp")
    for bb in boxes:
        f.items.append(f'<path d="M{bb["r"]},{bb["cy"]} L{rx},{bb["cy"]}" stroke="{ARROW}" '
                       f'stroke-width="1.6" fill="none"/>')
    f.items.append(f'<path d="M{rx},{boxes[0]["cy"]} L{rx},{boxes[-1]["cy"]}" stroke="{ARROW}" '
                   f'stroke-width="1.6" fill="none"/>')
    f.arrow([(rx, mid), (tab["x"], mid)])

    yb = boxes[-1]["b"] + 34
    f.note(SX + SW / 2, yb, ["계열 사이에 실행 순서는 없습니다. 각 체크포인트가 따로 한 번씩 추론합니다.",
                             "F1 → F2 → F3 → F4 → F5 순서는 라우터가 표를 읽을 때 생깁니다 (그림 4)."],
           12.5, MUTED, "middle")
    f.legend(yb + 60, [("laya", "Laya 체크포인트"), ("muted", "기록만 하는 계열"), ("sim", "입력"), ("gp", "출력 표")])
    f.save("02_s1_inference.svg")


# ====================================================================== 03 S1 A/B 한 라운드
def fig_ab():
    f = Fig(1000, 900, "S1의 ARCH 연결 · A/B 한 라운드",
            "A와 B는 같은 시드로 따로 돌리는 두 캠페인 · 후보 풀 단계만 다르고 나머지는 같음 (methods_s1.py)")
    CX = 340
    t = f.box(CX - 150, 96, 300, 56, "평가 기록 (팔마다 따로)", ["입력 u · 사양 여유값 ρ"], "sim")
    r = f.box(CX - 160, 190, 320, 76, "일반 후보 풀 N개 (약 490–500)",
              ["Sobol 192 · 극단값 64 · 신뢰영역 256", "A와 B가 같은 난수로 만듦"], "gp")
    f.arrow([(CX, t["b"]), (CX, r["y"])])

    f.zone(40, 300, 620, 160, "", "sim", label_at=None)
    f.t(331, 446, "후보 풀 단계 · 이 단계만 A와 B가 다름", 12.5, 700, ZONE["sim"]["label"])
    ba = f.box(64, 326, 230, 80, "A · GP 단독", ["일반 후보 N개를 그대로 씀"], "gp")
    bb = f.box(330, 326, 306, 80, "B · GP + S1 편집 후보",
               ["일반 후보 25%를 무작위로 빼서", "그 자리를 S1 편집 후보로 채움"], "edit")
    f.arrow([(CX, r["b"]), (CX, 282), (ba["cx"], 282), (ba["cx"], ba["y"])])
    f.arrow([(CX, 282), (bb["cx"], 282), (bb["cx"], bb["y"])])

    ft = f.box(700, 190, 128, 76, "F1–F5 확률표", ["그림 2의 출력"], "laya")
    base = f.box(842, 190, 134, 76, "기저 입력", ["지금까지", "ρ가 가장 낮은 4점"], "sim")
    s1 = f.box(700, 322, 276, 88, "S1 편집 후보 생성", ["라우터 + 편집기 (그림 4)",
                                                   "실패한 칸 → 빼 둔 일반 후보로"], "edit")
    f.arrow([(ft["cx"], ft["b"]), (ft["cx"], s1["y"])])
    f.arrow([(base["cx"], base["b"]), (base["cx"], s1["y"])])
    f.arrow([(t["r"], t["cy"]), (base["cx"], t["cy"]), (base["cx"], base["y"])], "기록에서", at=(700, t["cy"]))
    f.arrow([(s1["x"], s1["cy"] + 2), (bb["r"], s1["cy"] + 2)])

    g = f.box(CX - 170, 494, 340, 92, "같은 GP 선택 규칙",
              ["Matern-5/2 ARD · LCB β=2 · 12개 선택", "S1은 GP 사전값과 특징에 들어가지 않음",
               "MIX = 0이면 B가 A와 똑같이 재현됨"], "gp")
    f.arrow([(ba["cx"], ba["b"]), (ba["cx"], 478), (CX - 40, 478), (CX - 40, g["y"])])
    f.arrow([(bb["cx"], bb["b"]), (bb["cx"], 478), (CX + 40, 478), (CX + 40, g["y"])])
    s = f.box(CX - 150, 620, 300, 56, "Simulink 실행", ["선택한 12개 → ρ"], "sim")
    f.arrow([(CX, g["b"]), (CX, s["y"])])
    f.diamond(CX, 738, 150, 66, "ρ < 0 ?")
    f.arrow([(CX, s["b"]), (CX, 738 - 33)])
    v = f.box(CX - 95, 806, 190, 56, "첫 반례 기록", ["캠페인 종료"], "result")
    f.arrow([(CX, 738 + 33), (CX, v["y"])], "예", at=(CX + 16, 788))
    f.arrow([(CX - 75, 738), (22, 738), (22, t["cy"]), (t["x"], t["cy"])])
    f.label(105, t["cy"], "아니오 · 기록에 추가", 12, ARROW)
    f.note(700, 470, ["주 실험 설정 (사전등록)", "· 사양 AT6b · AT6c · CC4 · CC5",
                      "· 사양·팔마다 시드 1–30, 실행당 최대 100회",
                      "· 첫 반례에서 멈춤, 못 찾으면 101로 검열",
                      "· F6 확률은 후보 로그에만 기록"], 12, BODY)
    f.legend(886, [("gp", "GP·일반 후보"), ("edit", "S1 편집 경로"), ("laya", "S1 확률표"),
                   ("sim", "시뮬레이션·기록"), ("result", "결과")])
    f.save("03_s1_ab_round.svg")


# ====================================================================== 04 편집 후보 한 칸
def fig_edit():
    f = Fig(1000, 630, "S1 편집 후보 한 칸 만들기 · 라우터와 편집기",
            "router_arch.py · 확률표에서 가중치대로 표본을 뽑음(최빈값 아님) · 검사에서 떨어지면 처음부터 다시 (최대 5번)")
    f.zone(14, 78, 972, 168, "라우터 · 학습 없음, 확률표만 읽음", "laya")
    steps = [
        ("① 원자 조건", ["사양의 조건 중", "균등하게 하나"]),
        ("② 신호", ["F1 · Q1"]),
        ("③ 척도", ["F2 · Q2.신호", "1, 2, 4, 8 등분"]),
        ("④ 위치", ["F3 · 그 척도의 표만", "1등분이면 전체 구간"]),
        ("⑤ 통계량", ["F4 · Q6.신호", "구간마다 같은 표"]),
        ("⑥ 방향", ["F5 · Q7 칸", "violate: P(lower)", "preserve: P(higher)"]),
    ]
    x, w, gap, rb = 28, 148, 12, []
    for title, lines in steps:
        rb.append(f.box(x, 108, w, 120, title, lines, "laya"))
        x += w + gap
    for a_, b_ in zip(rb, rb[1:]):
        f.arrow([(a_["r"], a_["cy"]), (b_["x"], b_["cy"])])

    f.zone(14, 272, 972, 256, "편집기 · 기저 입력 하나를 고쳐 새 후보를 만듦", "edit", label_at="bl")
    e7 = f.box(668, 300, 300, 104, "⑦ 입력 편집",
               ["기저 입력 (ρ 최저 4점을 돌아가며)", "그 신호의 구간 안 제어점만 · δ ~ U(0.1, 0.3)",
                "통계량별 규칙으로 올리고 내림 → [0, 1]"], "edit")
    e8 = f.box(338, 300, 300, 104, "⑧ 검사",
               ["최종 입력표(PCHIP · 0.05 s)에서", "목표 통계량이 의도한 방향으로",
                "신호 범위의 1% 이상 움직였나 · 중복 아님"], "edit")
    f.arrow([(rb[-1]["cx"], rb[-1]["b"]), (rb[-1]["cx"], e7["y"])])
    f.arrow([(e7["x"], e7["cy"]), (e8["r"], e8["cy"])])
    dcx, dcy = rb[0]["cx"], e8["cy"]
    f.diamond(dcx, dcy, 140, 64, "통과?", "edit")
    f.arrow([(e8["x"], e8["cy"]), (dcx + 70, dcy)])
    f.arrow([(dcx, dcy - 32), (dcx, rb[0]["b"])], "아니오 → 다시 뽑기 (최대 5번)", at=(dcx + 8, 254),
            lcolor=ARROW)
    ok = f.box(dcx - 74, 432, 148, 56, "풀에 넣음", ["출처 s1_edit"], "gp")
    f.arrow([(dcx, dcy + 32), (dcx, ok["y"])], "예", at=(dcx + 14, 412))
    fill = f.box(338, 432, 300, 56, "5번 모두 실패한 칸", ["빼 둔 일반 후보로 채움 (출처 *_fill)"], "muted",
                 dashed=True)
    f.arrow([(dcx + 40, dcy + 18), (fill["x"], fill["cy"])], dashed=True)
    f.note(28, 562, ["역할: violate = 그 조건이 깨져야 반례, preserve = 그 조건이 유지돼야 반례 (예: AT6b의 RPM < 3000).",
                     "예: AT · 신호 throttle · 2등분의 앞 구간 · mean · 증가 → 앞 절반의 제어점을 모두 +δ.",
                     "실제 입력에서 앞 절반 평균 throttle이 46.73 → 66.95로 올라감 (δ = 0.2, edit_direction_check.json)."],
           12, BODY)
    f.save("04_s1_edit_slot.svg")


if __name__ == "__main__":
    fig_v2()
    fig_s1()
    fig_ab()
    fig_edit()
