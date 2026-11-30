"""날짜와 연호.

게임 속 날짜는 '서수'(정수 하나)로 저장한다.
한 달은 30일, 한 해는 12달(360일)로 단순화한 음력 달력이다.
"""

DAYS_PER_MONTH = 30
DAYS_PER_YEAR = 360

# (시작 연도, 시작 월, 연호). 연호가 해 중간에 바뀐 경우 그 달부터 새 연호.
ERAS = [
    (147, 1, "건화"), (150, 1, "화평"), (151, 1, "원가"), (153, 5, "영흥"),
    (155, 1, "영수"), (158, 6, "연희"), (167, 6, "영강"), (168, 1, "건녕"),
    (172, 5, "희평"), (178, 3, "광화"), (184, 12, "중평"), (190, 1, "초평"),
    (194, 1, "흥평"), (196, 1, "건안"), (220, 3, "연강"),
]

PARTS_OF_DAY = ["아침", "낮", "저녁", "밤"]
SEASONS = ["봄", "봄", "봄", "여름", "여름", "여름", "가을", "가을", "가을", "겨울", "겨울", "겨울"]


def to_ord(y, m=1, d=1):
    return y * DAYS_PER_YEAR + (m - 1) * DAYS_PER_MONTH + (d - 1)


def from_ord(o):
    y, r = divmod(o, DAYS_PER_YEAR)
    m, d = divmod(r, DAYS_PER_MONTH)
    return y, m + 1, d + 1


def era_of(y, m):
    found = None
    for sy, sm, name in ERAS:
        if (y, m) >= (sy, sm):
            found = (sy, name)
    if found is None:
        return None, y
    sy, name = found
    return name, y - sy + 1


def format_date(o, with_day=True):
    y, m, d = from_ord(o)
    name, n = era_of(y, m)
    year_text = "원년" if n == 1 else f"{n}년"
    text = f"{name} {year_text} {m}월" if name else f"{y}년 {m}월"
    if with_day:
        text += f" {d}일"
    return text + f" (서기 {y}년)"


def season(o):
    return SEASONS[from_ord(o)[1] - 1]


def years_between(a, b):
    return (b - a) // DAYS_PER_YEAR


_ONES = ["", "하루", "이틀", "사흘", "나흘", "닷새", "엿새", "이레", "여드레", "아흐레"]


def days_words(n):
    """이야기 글의 날수: 2 → '이틀', 13 → '열사흘', 15 → '보름', 24 → '스무나흘'. 서른 날부터는 숫자."""
    n = int(n)
    if n == 15:
        return "보름"
    if 1 <= n <= 9:
        return _ONES[n]
    if n == 10:
        return "열흘"
    if 11 <= n <= 19:
        return "열" + _ONES[n - 10]
    if n == 20:
        return "스무 날"
    if 21 <= n <= 29:
        return "스무" + _ONES[n - 20]
    # 서른 날 넘게는 달로 어림한다 (점검: '31일 동안 백파적을 쫓았지만')
    if n == 30:
        return "한 달"
    if n < 45:
        return "한 달 남짓"
    if n < 60:
        return "달포"
    months = {2: "두 달", 3: "석 달", 4: "넉 달", 5: "다섯 달", 6: "반년"}
    m = n // 30
    if m in months:
        return months[m] + ("" if n % 30 < 5 else " 남짓")
    if n < 360:
        return f"{m}달"
    return f"{n // 360}년" + (" 남짓" if n % 360 >= 30 else "")


def nth_day(n):
    """'○일째': 1 → '첫날', 2 → '이튿날', 3 → '사흘째'."""
    n = int(n)
    if n <= 1:
        return "첫날"
    if n == 2:
        return "이튿날"
    if n >= 30:
        # '한 달째', '석 달째', '반년째' ('남짓째'는 어색하다)
        return days_words(n).replace(" 남짓", "").replace("달포", "한 달 보름") + "째"
    return days_words(n) + "째"
