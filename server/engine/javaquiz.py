"""9단계: Java 학습.

기획서(사용자 확정)
- 성공 가능성이 '희박한' 선택지를 고를 때만 문제가 나온다. 일반 선택지에는 나오지 않는다.
- 희박할수록 어려운 문제. 다 맞히면 성공, 일부만 맞히면 일부만 성공, 틀리면 실패.
- '불가능'한 행동(가능성 1% 미만)은 문제로 뒤집을 수 없다.

문제는 틀(템플릿)에 숫자와 이름을 바꿔 끼워 그때그때 만든다. 정답은 엔진이 계산한다(지어내지 않음).
코드 작성 문제는 이 컴퓨터에 JDK(javac)가 있을 때만 내고, 실제로 컴파일해 돌려 채점한다.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile

from engine.world import josa

LONG_SHOT = 0.30      # 이보다 낮으면 '희박'
IMPOSSIBLE = 0.01     # 이보다 낮으면 '불가능' (문제로 뒤집을 수 없음)
FREQ = {"always": 1.0, "often": 0.6, "sometimes": 0.3}

TOPICS = {  # 열쇠: (이름, 배우는 차례)
    "var": ("변수와 자료형", 1), "op": ("연산자", 2), "if": ("조건문", 3), "loop": ("반복문", 4),
    "array": ("배열", 5), "method": ("메서드", 6), "string": ("문자열", 7), "class": ("클래스와 객체", 8),
    "inherit": ("상속", 9), "except": ("예외 처리", 10), "list": ("ArrayList·HashMap", 11),
}

NAMES = ["soldiers", "arrows", "horses", "rice", "gold", "troops", "spears", "boats"]
GENERALS = ["guanyu", "zhangfei", "zhaoyun", "caocao", "lvbu", "sunce", "zhouyu", "machao"]


# ------------------------------------------------------------ 문제 틀

def _main(body, extra=""):
    lines = ["public class Main {"]
    if extra:
        lines += ["    " + x if x else "" for x in extra.split("\n")]
    lines += ["    public static void main(String[] args) {"] + ["        " + x for x in body.split("\n")] + ["    }", "}"]
    return "\n".join(lines)


def _jd(x):
    """파이썬 실수 → Java double 출력 꼴."""
    return repr(float(x))


def q_var_types(r):
    g = r.choice(GENERALS)
    return {"kind": "blank", "topic": "var", "diff": 1,
            "prompt": "빈칸에 알맞은 자료형을 쓰시오.",
            "code": _main(f'___1___ name = "{g}";\n___2___ age = {r.randrange(18, 60)};\n___3___ brave = true;\n___4___ power = {r.randrange(50, 99)}.5;'),
            "answers": [["String"], ["int", "long", "short"], ["boolean"], ["double", "float"]],
            "explain": "글자는 String, 정수는 int, 참·거짓은 boolean, 소수는 double."}


def q_var_swap(r):
    a, b = r.randrange(2, 50), r.randrange(51, 99)
    n1, n2 = r.sample(NAMES, 2)
    return {"kind": "output", "topic": "var", "diff": 1, "prompt": "출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": _main(f"int {n1} = {a};\nint {n2} = {b};\nint tmp = {n1};\n{n1} = {n2};\n{n2} = tmp;\nSystem.out.println({n1});\nSystem.out.println({n2});"),
            "answers": [str(b), str(a)], "explain": "tmp에 잠시 맡겨 두고 두 값을 맞바꾼다."}


def q_var_div(r):
    d = r.choice([2, 4, 5, 8])
    a = r.randrange(d + 1, d * 9)
    while a % d == 0:
        a += 1
    return {"kind": "output", "topic": "var", "diff": 2, "prompt": "출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": _main(f"int a = {a};\nint b = {d};\ndouble x = a / b;\ndouble y = (double) a / b;\nSystem.out.println(x);\nSystem.out.println(y);"),
            "answers": [_jd(a // d), _jd(a / d)], "explain": "정수끼리 나누면 먼저 몫만 남고, 그 뒤에 double이 된다. 한쪽을 (double)로 바꾸면 소수까지 계산한다."}


def q_var_char(r):
    n = r.randrange(1, 20)
    return {"kind": "output", "topic": "var", "diff": 3, "prompt": "출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": _main(f"char c = 'A';\nc += {n};\nint code = 'A' + {n};\nSystem.out.println(c);\nSystem.out.println(code);"),
            "answers": [chr(65 + n), str(65 + n)], "explain": "char에 더하면 글자가 바뀌고, int에 담으면 숫자(문자 코드)가 된다. 'A'는 65."}


def q_op_mod(r):
    a, b = r.randrange(20, 99), r.randrange(3, 9)
    n = r.choice(NAMES)
    return {"kind": "output", "topic": "op", "diff": 1, "prompt": f"{n} {a}개를 {b}부대에 똑같이 나누었다. 출력 결과를 쓰시오.",
            "code": _main(f"int {n} = {a};\nSystem.out.println({n} / {b});\nSystem.out.println({n} % {b});"),
            "answers": [str(a // b), str(a % b)], "explain": "/ 는 몫, % 는 나머지."}


def q_op_incr(r):
    x = r.randrange(1, 20)
    # a = x++ (a=x, x+1); b = ++x (x+2); print a, b, x
    return {"kind": "output", "topic": "op", "diff": 2, "prompt": "출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": _main(f"int x = {x};\nint a = x++;\nint b = ++x;\nSystem.out.println(a);\nSystem.out.println(b);\nSystem.out.println(x);"),
            "answers": [str(x), str(x + 2), str(x + 2)], "explain": "x++ 는 먼저 쓰고 나중에 더하고, ++x 는 먼저 더하고 쓴다."}


def q_op_compound(r):
    k = r.choice([2, 3, 4, 5])
    v = r.randrange(3, 12) * k
    n = r.choice(NAMES)
    return {"kind": "blank", "topic": "op", "diff": 2, "prompt": f"{n}가 {josa(str(v // k), '이/가')} 되도록 빈칸에 연산자를 쓰시오.",
            "code": _main(f"int {n} = {v};\n{n} ___1___ {k};\nSystem.out.println({n}); // {v // k}"),
            "answers": [["/="]], "explain": "a /= k 는 a = a / k 와 같다."}


def q_op_bool(r):
    a, b = r.randrange(1, 50), r.randrange(1, 50)
    e1 = a > b and b > 10
    e2 = a > b or b > 10
    e3 = not (a == b)
    return {"kind": "output", "topic": "op", "diff": 3, "prompt": "출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": _main(f"int a = {a}, b = {b};\nSystem.out.println(a > b && b > 10);\nSystem.out.println(a > b || b > 10);\nSystem.out.println(!(a == b));"),
            "answers": [str(e1).lower(), str(e2).lower(), str(e3).lower()], "explain": "&& 는 둘 다 참, || 는 하나라도 참, ! 는 뒤집기."}


def q_op_short(r):
    a = r.randrange(0, 10)
    b = r.randrange(0, 5)
    first = a > 5
    nb = b + 1 if first else b
    res = first and nb > 0
    return {"kind": "output", "topic": "op", "diff": 4, "prompt": "출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": _main(f"int a = {a}, b = {b};\nboolean ok = a > 5 && ++b > 0;\nSystem.out.println(ok);\nSystem.out.println(b);"),
            "answers": [str(res).lower(), str(nb)], "explain": "&& 는 앞이 거짓이면 뒤를 아예 계산하지 않는다(단락 평가)."}


def q_if_basic(r):
    t = r.randrange(100, 3000)
    out = "attack" if t >= 1000 else "defend"
    return {"kind": "output", "topic": "if", "diff": 1, "prompt": "출력 결과를 쓰시오.",
            "code": _main(f'int troops = {t};\nif (troops >= 1000) {{\n    System.out.println("attack");\n}} else {{\n    System.out.println("defend");\n}}'),
            "answers": [out], "explain": "조건이 참이면 if 쪽, 거짓이면 else 쪽."}


def q_if_chain(r):
    s = r.randrange(40, 100)
    g = "A" if s >= 90 else "B" if s >= 80 else "C" if s >= 70 else "D"
    return {"kind": "output", "topic": "if", "diff": 2, "prompt": "무공 점수에 따른 등급이다. 출력 결과를 쓰시오.",
            "code": _main(f'int score = {s};\nif (score >= 90) System.out.println("A");\nelse if (score >= 80) System.out.println("B");\nelse if (score >= 70) System.out.println("C");\nelse System.out.println("D");'),
            "answers": [g], "explain": "위에서부터 처음 참인 곳 하나만 실행된다."}


def q_if_ternary(r):
    a, b = r.randrange(1, 100), r.randrange(1, 100)
    return {"kind": "output", "topic": "if", "diff": 2, "prompt": "출력 결과를 쓰시오.",
            "code": _main(f"int a = {a}, b = {b};\nint big = (a > b) ? a : b;\nSystem.out.println(big);"),
            "answers": [str(max(a, b) if a != b else b)], "explain": "조건 ? 참일 때 : 거짓일 때"}


def q_if_switch(r):
    d = r.randrange(1, 4)
    seq = {1: ["east", "south", "west"], 2: ["south", "west"], 3: ["west"]}[d] if True else []
    # case 1: east (break 없음) → case 2: south (break 없음) → case 3: west; break
    return {"kind": "output", "topic": "if", "diff": 3, "prompt": "break가 빠진 곳에 주의하여 출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": _main(f'int dir = {d};\nswitch (dir) {{\n    case 1:\n        System.out.println("east");\n    case 2:\n        System.out.println("south");\n    case 3:\n        System.out.println("west");\n        break;\n    default:\n        System.out.println("stay");\n}}'),
            "answers": seq, "explain": "break가 없으면 아래 case로 그대로 흘러내려 간다(fall-through)."}


def q_loop_sum(r):
    n = r.randrange(4, 15)
    return {"kind": "output", "topic": "loop", "diff": 1, "prompt": "출력 결과를 쓰시오.",
            "code": _main(f"int sum = 0;\nfor (int i = 1; i <= {n}; i++) {{\n    sum += i;\n}}\nSystem.out.println(sum);"),
            "answers": [str(n * (n + 1) // 2)], "explain": f"1부터 {n}까지 더한다."}


def q_loop_while(r):
    start, step = r.randrange(10, 30), r.randrange(3, 7)
    vals, x = [], start
    while x > 0:
        vals.append(str(x))
        x -= step
    return {"kind": "output", "topic": "loop", "diff": 2, "prompt": "출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": _main(f"int arrows = {start};\nwhile (arrows > 0) {{\n    System.out.println(arrows);\n    arrows -= {step};\n}}"),
            "answers": vals, "explain": "조건이 거짓이 되는 순간 멈춘다."}


def q_loop_header(r):
    n = r.randrange(3, 9)
    return {"kind": "blank", "topic": "loop", "diff": 2, "prompt": f"1부터 {n}까지 한 줄에 하나씩 출력되도록 빈칸을 채우시오.",
            "code": _main(f"for (int i = ___1___; i ___2___ {n}; i++) {{\n    System.out.println(i);\n}}"),
            "answers": [["1"], ["<="]], "explain": f"1에서 시작해 {n}까지(포함)."}


def q_loop_stars(r):
    n = r.randrange(2, 5)
    return {"kind": "output", "topic": "loop", "diff": 3, "prompt": "출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": _main(f'for (int i = 1; i <= {n}; i++) {{\n    for (int j = 0; j < i; j++) {{\n        System.out.print("*");\n    }}\n    System.out.println();\n}}'),
            "answers": ["*" * i for i in range(1, n + 1)], "explain": "바깥 반복이 줄, 안쪽 반복이 그 줄의 별 수."}


def q_loop_break(r):
    n, skip, stop = r.randrange(8, 15), r.randrange(2, 5), r.randrange(6, 8)
    s = 0
    for i in range(1, n + 1):
        if i == stop:
            break
        if i % skip == 0:
            continue
        s += i
    return {"kind": "output", "topic": "loop", "diff": 3, "prompt": "출력 결과를 쓰시오.",
            "code": _main(f"int sum = 0;\nfor (int i = 1; i <= {n}; i++) {{\n    if (i == {stop}) break;\n    if (i % {skip} == 0) continue;\n    sum += i;\n}}\nSystem.out.println(sum);"),
            "answers": [str(s)], "explain": "continue는 이번 차례만 건너뛰고, break는 반복을 끝낸다."}


def q_loop_dowhile(r):
    x = r.randrange(10, 30)
    return {"kind": "output", "topic": "loop", "diff": 4, "prompt": "출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": _main(f"int x = {x};\ndo {{\n    System.out.println(x);\n    x++;\n}} while (x < 5);\nSystem.out.println(\"end\");"),
            "answers": [str(x), "end"], "explain": "do-while은 조건이 처음부터 거짓이어도 한 번은 실행한다."}


def q_arr_index(r):
    arr = [r.randrange(1, 99) for _ in range(5)]
    i = r.randrange(0, 5)
    return {"kind": "output", "topic": "array", "diff": 1, "prompt": "출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": _main(f"int[] troops = {{{', '.join(map(str, arr))}}};\nSystem.out.println(troops[{i}]);\nSystem.out.println(troops.length);"),
            "answers": [str(arr[i]), "5"], "explain": "배열 번호는 0부터 센다."}


def q_arr_length(r):
    return {"kind": "blank", "topic": "array", "diff": 2, "prompt": "배열의 모든 칸을 도는 반복문이 되도록 빈칸을 채우시오.",
            "code": _main("int[] arrows = {3, 7, 2, 9};\nfor (int i = 0; i < arrows.___1___; i++) {\n    System.out.println(arrows[i]);\n}"),
            "answers": [["length"]], "explain": "배열의 길이는 .length (괄호 없음)."}


def q_arr_sum(r):
    arr = [r.randrange(1, 30) for _ in range(6)]
    lim = r.randrange(8, 20)
    s = sum(x for x in arr if x > lim)
    return {"kind": "output", "topic": "array", "diff": 3, "prompt": "출력 결과를 쓰시오.",
            "code": _main(f"int[] rice = {{{', '.join(map(str, arr))}}};\nint sum = 0;\nfor (int r : rice) {{\n    if (r > {lim}) sum += r;\n}}\nSystem.out.println(sum);"),
            "answers": [str(s)], "explain": f"{lim}보다 큰 것만 더한다."}


def q_arr_alias(r):
    a0, v = r.randrange(1, 10), r.randrange(50, 99)
    return {"kind": "output", "topic": "array", "diff": 4, "prompt": "출력 결과를 쓰시오.",
            "code": _main(f"int[] a = {{{a0}, 2, 3}};\nint[] b = a;\nb[0] = {v};\nSystem.out.println(a[0]);"),
            "answers": [str(v)], "explain": "b = a 는 배열을 복사하지 않고 같은 배열을 가리킨다."}


def q_m_calc(r):
    k, c, n = r.randrange(2, 6), r.randrange(1, 10), r.randrange(3, 20)
    return {"kind": "output", "topic": "method", "diff": 2, "prompt": "출력 결과를 쓰시오.",
            "code": _main(f"System.out.println(supply({n}));", extra=f"static int supply(int men) {{\n    return men * {k} + {c};\n}}"),
            "answers": [str(n * k + c)], "explain": "메서드에 넣은 값으로 계산해 돌려준다."}


def q_m_byvalue(r):
    x = r.randrange(1, 50)
    return {"kind": "output", "topic": "method", "diff": 3, "prompt": "출력 결과를 쓰시오.",
            "code": _main(f"int x = {x};\nchange(x);\nSystem.out.println(x);", extra="static void change(int x) {\n    x = x * 100;\n}"),
            "answers": [str(x)], "explain": "int는 값이 복사되어 넘어가므로 메서드 안에서 바꿔도 밖은 그대로다."}


def q_m_void(r):
    return {"kind": "blank", "topic": "method", "diff": 2, "prompt": "빈칸에 알맞은 반환형을 쓰시오.",
            "code": _main("shout();\nint t = total(3, 4);", extra='static ___1___ shout() {\n    System.out.println("charge!");\n}\nstatic ___2___ total(int a, int b) {\n    return a + b;\n}'),
            "answers": [["void"], ["int", "long"]], "explain": "돌려주는 값이 없으면 void."}


def q_m_recur(r):
    n = r.randrange(3, 7)
    f = 1
    for i in range(2, n + 1):
        f *= i
    return {"kind": "output", "topic": "method", "diff": 4, "prompt": "출력 결과를 쓰시오.",
            "code": _main(f"System.out.println(f({n}));", extra="static int f(int n) {\n    if (n <= 1) return 1;\n    return n * f(n - 1);\n}"),
            "answers": [str(f)], "explain": f"{n}! = 1부터 {n}까지 곱한 값 (재귀)."}


def q_s_basic(r):
    w = r.choice(GENERALS)
    i = r.randrange(0, len(w))
    return {"kind": "output", "topic": "string", "diff": 2, "prompt": "출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": _main(f'String name = "{w}";\nSystem.out.println(name.length());\nSystem.out.println(name.charAt({i}));'),
            "answers": [str(len(w)), w[i]], "explain": "charAt도 0부터 센다."}


def q_s_sub(r):
    w = r.choice(GENERALS)
    a = r.randrange(0, len(w) - 2)
    b = r.randrange(a + 1, len(w) + 1)
    return {"kind": "output", "topic": "string", "diff": 3, "prompt": "출력 결과를 쓰시오.",
            "code": _main(f'String s = "{w}";\nSystem.out.println(s.substring({a}, {b}));'),
            "answers": [w[a:b]], "explain": "substring(a, b)는 a부터 b 바로 앞까지."}


def q_s_concat(r):
    a, b = r.randrange(1, 9), r.randrange(1, 9)
    return {"kind": "output", "topic": "string", "diff": 4, "prompt": "출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": _main(f'System.out.println("x" + {a} + {b});\nSystem.out.println({a} + {b} + "x");'),
            "answers": [f"x{a}{b}", f"{a + b}x"], "explain": "왼쪽부터 계산한다. 문자열을 만난 뒤의 +는 이어 붙이기."}


def q_s_equals(r):
    return {"kind": "blank", "topic": "string", "diff": 4, "prompt": "두 문자열의 내용이 같은지 바르게 비교하도록 빈칸을 채우시오.",
            "code": _main('String a = new String("guanyu");\nString b = "guanyu";\nif (a.___1___(b)) {\n    System.out.println("same");\n}'),
            "answers": [["equals"]], "explain": "문자열 내용 비교는 == 가 아니라 equals."}


def q_c_field(r):
    hp, d = r.randrange(50, 100), r.randrange(5, 20)
    return {"kind": "output", "topic": "class", "diff": 3, "prompt": "출력 결과를 쓰시오.",
            "code": "class General {\n    int hp;\n    General(int hp) { this.hp = hp; }\n    void hit(int d) { hp -= d; }\n}\n\npublic class Main {\n    public static void main(String[] args) {\n"
                    f"        General g = new General({hp});\n        g.hit({d});\n        g.hit({d});\n        System.out.println(g.hp);\n    }}\n}}",
            "answers": [str(hp - 2 * d)], "explain": "같은 객체의 필드가 두 번 깎인다."}


def q_c_static(r):
    n = r.randrange(2, 6)
    lines = "\n".join("        new Soldier();" for _ in range(n))
    return {"kind": "output", "topic": "class", "diff": 4, "prompt": "출력 결과를 쓰시오.",
            "code": "class Soldier {\n    static int count = 0;\n    Soldier() { count++; }\n}\n\npublic class Main {\n    public static void main(String[] args) {\n"
                    f"{lines}\n        System.out.println(Soldier.count);\n    }}\n}}",
            "answers": [str(n)], "explain": "static 필드는 모든 객체가 함께 쓴다."}


def q_c_this(r):
    return {"kind": "blank", "topic": "class", "diff": 3, "prompt": "필드에 매개변수 값이 들어가도록 빈칸을 채우시오.",
            "code": "class General {\n    String name;\n    General(String name) {\n        ___1___.name = name;\n    }\n}",
            "answers": [["this"]], "explain": "this는 지금 만들어지는 그 객체 자신."}


def q_h_override(r):
    return {"kind": "output", "topic": "inherit", "diff": 4, "prompt": "출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": 'class Unit {\n    String cry() { return "..."; }\n}\nclass Cavalry extends Unit {\n    String cry() { return "charge"; }\n}\n\npublic class Main {\n    public static void main(String[] args) {\n        Unit a = new Unit();\n        Unit b = new Cavalry();\n        System.out.println(a.cry());\n        System.out.println(b.cry());\n    }\n}',
            "answers": ["...", "charge"], "explain": "변수의 형이 Unit이어도 실제 객체(Cavalry)의 메서드가 불린다(오버라이딩)."}


def q_h_ctor(r):
    return {"kind": "output", "topic": "inherit", "diff": 5, "prompt": "생성자가 불리는 차례대로 출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": 'class Unit {\n    Unit() { System.out.println("unit"); }\n}\nclass Archer extends Unit {\n    Archer() { System.out.println("archer"); }\n}\n\npublic class Main {\n    public static void main(String[] args) {\n        new Archer();\n        System.out.println("done");\n    }\n}',
            "answers": ["unit", "archer", "done"], "explain": "자식 생성자는 먼저 부모 생성자를 부른다."}


def q_e_order(r):
    bad = r.random() < 0.5
    body = 'int[] a = new int[3];\ntry {\n    System.out.println("start");\n    a[' + ("5" if bad else "1") + '] = 1;\n    System.out.println("ok");\n} catch (ArrayIndexOutOfBoundsException e) {\n    System.out.println("caught");\n} finally {\n    System.out.println("finally");\n}'
    ans = ["start", "caught", "finally"] if bad else ["start", "ok", "finally"]
    return {"kind": "output", "topic": "except", "diff": 4, "prompt": "출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": _main(body), "answers": ans, "explain": "예외가 나면 그 줄에서 바로 catch로 가고, finally는 언제나 실행된다."}


def q_e_return(r):
    return {"kind": "output", "topic": "except", "diff": 5, "prompt": "출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": _main("System.out.println(f());", extra='static int f() {\n    try {\n        return 1;\n    } finally {\n        System.out.println("fin");\n    }\n}'),
            "answers": ["fin", "1"], "explain": "return 직전에도 finally가 먼저 실행된다."}


def q_l_list(r):
    vals = r.sample(range(10, 99), 4)
    idx = r.randrange(0, 4)
    rest = vals[:idx] + vals[idx + 1:]
    return {"kind": "output", "topic": "list", "diff": 3, "prompt": "출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": "import java.util.ArrayList;\n\n" + _main("ArrayList<Integer> list = new ArrayList<>();\n" + "\n".join(f"list.add({v});" for v in vals)
                                                               + f"\nlist.remove({idx});\nSystem.out.println(list.size());\nSystem.out.println(list.get(0));"),
            "answers": ["3", str(rest[0])], "explain": "remove(번호)는 그 자리를 빼고 뒤가 앞으로 당겨진다."}


def q_l_map(r):
    a, b = r.randrange(1, 50), r.randrange(51, 99)
    return {"kind": "output", "topic": "list", "diff": 4, "prompt": "출력 결과를 쓰시오 (한 줄에 하나씩).",
            "code": "import java.util.HashMap;\n\n" + _main(f'HashMap<String, Integer> m = new HashMap<>();\nm.put("wei", {a});\nm.put("wu", 7);\nm.put("wei", {b});\nSystem.out.println(m.size());\nSystem.out.println(m.get("wei"));'),
            "answers": ["2", str(b)], "explain": "같은 열쇠로 다시 넣으면 값이 덮어써진다."}


def q_bug(r):
    """컴파일 오류가 있는 줄 찾기."""
    kinds = [("int count = 10", "세미콜론이 없다"), ('int x = "3";', "int에 문자열을 넣을 수 없다"), ("totl = 5;", "선언하지 않은 변수"),
             ("String s = 'abc';", "문자열은 큰따옴표")]
    bad, why = r.choice(kinds)
    good = ["int a = 1;", "int b = a + 2;", "System.out.println(b);"]
    pos = r.randrange(0, 4)
    lines = good[:pos] + [bad] + good[pos:]
    code = "\n".join(f"{i + 1}: {x}" for i, x in enumerate(lines))
    return {"kind": "bug", "topic": "var", "diff": 3, "prompt": "컴파일 오류가 나는 줄의 번호를 쓰시오.",
            "code": code, "answers": [[str(pos + 1)]], "explain": f"{pos + 1}번째 줄: {why}."}


# 코드 작성 (JDK가 있을 때만): 메서드 몸통을 쓰면 실제로 컴파일해 시험한다
CODE_TASKS = [
    {"topic": "loop", "diff": 3, "sig": "static int sumTo(int n)", "desc": "1부터 n까지의 합을 돌려주는 메서드를 완성하시오.",
     "tests": [("sumTo(1)", "1"), ("sumTo(10)", "55"), ("sumTo(100)", "5050")]},
    {"topic": "array", "diff": 4, "sig": "static int maxOf(int[] a)", "desc": "배열에서 가장 큰 값을 돌려주는 메서드를 완성하시오.",
     "tests": [("maxOf(new int[]{3, 9, 2})", "9"), ("maxOf(new int[]{-5, -2, -9})", "-2"), ("maxOf(new int[]{7})", "7")]},
    {"topic": "if", "diff": 2, "sig": "static boolean isEven(int x)", "desc": "짝수면 true, 홀수면 false를 돌려주는 메서드를 완성하시오.",
     "tests": [("isEven(4)", "true"), ("isEven(7)", "false"), ("isEven(0)", "true")]},
    {"topic": "string", "diff": 4, "sig": "static String reverse(String s)", "desc": "문자열을 거꾸로 뒤집어 돌려주는 메서드를 완성하시오.",
     "tests": [('reverse("abc")', "cba"), ('reverse("guanyu")', "uynaug"), ('reverse("")', "")]},
]

TEMPLATES = [q_var_types, q_var_swap, q_var_div, q_var_char, q_bug, q_op_mod, q_op_incr, q_op_compound, q_op_bool, q_op_short,
             q_if_basic, q_if_chain, q_if_ternary, q_if_switch, q_loop_sum, q_loop_while, q_loop_header, q_loop_stars,
             q_loop_break, q_loop_dowhile, q_arr_index, q_arr_length, q_arr_sum, q_arr_alias, q_m_calc, q_m_byvalue, q_m_void,
             q_m_recur, q_s_basic, q_s_sub, q_s_concat, q_s_equals, q_c_field, q_c_static, q_c_this, q_h_override, q_h_ctor,
             q_e_order, q_e_return, q_l_list, q_l_map]


def _meta():
    """틀마다 주제와 난이도 (한 번 만들어 보고 읽는다)."""
    import random
    r = random.Random(0)
    return [(t, t(r)["topic"], t(r)["diff"]) for t in TEMPLATES]


META = _meta()


# ------------------------------------------------------------ JDK

def jdk():
    javac = shutil.which("javac")
    if not javac and os.environ.get("JAVA_HOME"):
        cand = os.path.join(os.environ["JAVA_HOME"], "bin", "javac.exe" if os.name == "nt" else "javac")
        javac = cand if os.path.exists(cand) else None
    if not javac:
        return None
    java = os.path.join(os.path.dirname(javac), "java.exe" if os.name == "nt" else "java")
    return (javac, java) if os.path.exists(java) else None


def _code_question(r, task):
    return {"kind": "code", "topic": task["topic"], "diff": task["diff"], "prompt": task["desc"] + " (메서드 몸통만 쓰면 된다)",
            "code": f"{task['sig']} {{\n    // 여기에 쓰시오\n}}", "answers": [], "task": task["sig"],
            "explain": "실제로 컴파일해서 시험했다."}


def run_code(sig, body, tests, timeout=8):
    """메서드 몸통을 실제로 컴파일·실행해 시험한다. 반환: (맞은 수, 전체, 설명)"""
    j = jdk()
    if not j:
        return 0, len(tests), "JDK가 없어 실행할 수 없음"
    javac, java = j
    src = ("public class Main {\n    " + sig + " {\n" + body + "\n    }\n    public static void main(String[] args) {\n"
           + "\n".join(f"        System.out.println({call});" for call, _ in tests) + "\n    }\n}\n")
    d = tempfile.mkdtemp(prefix="samguk_java_")
    try:
        with open(os.path.join(d, "Main.java"), "w", encoding="utf-8") as f:
            f.write(src)
        c = subprocess.run([javac, "-encoding", "UTF-8", "Main.java"], cwd=d, capture_output=True, text=True, timeout=timeout * 3)
        if c.returncode != 0:
            msg = (c.stderr or c.stdout).strip().splitlines()
            return 0, len(tests), "컴파일 오류: " + (msg[0] if msg else "")
        rr = subprocess.run([java, "-cp", d, "Main"], cwd=d, capture_output=True, text=True, timeout=timeout)
        got = rr.stdout.splitlines()
        ok = sum(1 for i, (_, want) in enumerate(tests) if i < len(got) and got[i].strip() == want)
        return ok, len(tests), ("실행 오류: " + rr.stderr.strip().splitlines()[0]) if rr.returncode and rr.stderr.strip() else ""
    except subprocess.TimeoutExpired:
        return 0, len(tests), "시간 초과 (끝나지 않는 반복?)"
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ------------------------------------------------------------ 배움의 기록 (게임을 넘어 남는다)

def _progress_path():
    import settings
    return os.path.join(settings.CONFIG_DIR, "java_progress.json")


def load_progress():
    try:
        with open(_progress_path(), encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"topics": {}, "recent": []}


def _save_progress(pr):
    import settings
    os.makedirs(settings.CONFIG_DIR, exist_ok=True)
    tmp = _progress_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(pr, f, ensure_ascii=False, indent=1)
    os.replace(tmp, _progress_path())


def progress_view():
    pr = load_progress()
    out = []
    for k, (label, order) in sorted(TOPICS.items(), key=lambda x: x[1][1]):
        t = pr["topics"].get(k)
        out.append({"key": k, "label": label, "n": t["n"] if t else 0,
                    "rate": round(100 * t["score"] / t["n"]) if t and t["n"] else None})
    return {"topics": out, "jdk": bool(jdk()), "total": sum(x["n"] for x in out)}


# ------------------------------------------------------------ 문제 고르기

def target_diff(odds):
    if odds >= 0.20:
        return 1 if odds >= 0.25 else 2
    if odds >= 0.12:
        return 2
    if odds >= 0.06:
        return 3
    if odds >= 0.03:
        return 4
    return 5


def make_quiz(rng, odds, topics):
    """희박함에 맞는 문제 한두 개. 어려운 일일수록 문제가 어렵고, 아주 희박하면 두 문제."""
    want = target_diff(odds)
    topics = [t for t in topics if t in TOPICS] or ["var", "op", "if", "loop"]
    pr = load_progress()
    pool = [(t, tp, d) for t, tp, d in META if tp in topics]
    tasks = [x for x in CODE_TASKS if x["topic"] in topics] if jdk() else []
    top = max([d for _, _, d in pool] + [x["diff"] for x in tasks] or [1])
    n = 2 if want >= 4 else 1
    if want > top:  # 배운 범위 안에서는 그만큼 어려운 문제가 없으면, 가장 어려운 것을 하나 더
        n += 1
        want = top
    picked = []
    for _ in range(n):
        if tasks and want >= 3 and rng.random() < 0.35 and not any(q["kind"] == "code" for q in picked):
            cand = [x for x in tasks if abs(x["diff"] - want) <= 1] or tasks
            picked.append(_code_question(rng, rng.choice(cand)))
            continue
        used = {q.get("_t") for q in picked}
        fresh = [x for x in pool if x[0].__name__ not in used]  # 한 번에 같은 틀은 두 번 내지 않는다
        near = ([x for x in fresh if x[2] == want] or [x for x in fresh if abs(x[2] - want) <= 1]
                or [x for x in fresh if x[2] <= want] or fresh or pool)

        def weight(x):  # 약한 주제를 더 자주
            t = pr["topics"].get(x[1])
            rate = (t["score"] / t["n"]) if t and t["n"] else 0.5
            return 1.3 - rate
        tot = sum(weight(x) for x in near)
        roll = rng.random() * tot
        for x in near:
            roll -= weight(x)
            if roll <= 0:
                break
        q = x[0](rng)
        q["_t"] = x[0].__name__
        picked.append(q)
    for q in picked:
        q["blanks"] = len(q["answers"]) if q["kind"] in ("blank",) else 1
        q["topic_label"] = TOPICS[q["topic"]][0]
    return picked


# ------------------------------------------------------------ 채점

def _norm(s):
    return re.sub(r"\s+", " ", (s or "").strip())


def grade_one(q, answer):
    """반환: (점수 0~1, 맞은 것 목록, 정답 보여 주기)"""
    kind = q["kind"]
    if kind == "output":
        want = q["answers"]
        got = [x.strip() for x in (answer if isinstance(answer, str) else "\n".join(answer)).strip().splitlines() if x.strip() != ""]
        marks = [i < len(got) and _norm(got[i]) == _norm(w) for i, w in enumerate(want)]
        extra = max(0, len(got) - len(want))
        score = max(0.0, (sum(marks) - extra * 0.5) / len(want))
        return score, marks, "\n".join(want)
    if kind in ("blank", "bug"):
        ans = answer if isinstance(answer, list) else [answer]
        marks = [i < len(ans) and _norm(ans[i]).rstrip(";") in alts for i, alts in enumerate(q["answers"])]
        return sum(marks) / len(q["answers"]), marks, " / ".join(a[0] for a in q["answers"])
    if kind == "code":
        task = next(t for t in CODE_TASKS if t["sig"] == q["task"])
        ok, tot, msg = run_code(task["sig"], answer if isinstance(answer, str) else "\n".join(answer), task["tests"])
        q["run_msg"] = msg
        return ok / tot, [i < ok for i in range(tot)], f"시험 {ok}/{tot} 통과" + (f" — {msg}" if msg else "")
    return 0.0, [False], ""


def result_of(score):
    if score >= 0.999:
        return "success"
    if score >= 0.5:
        return "partial"
    return "fail"


# ------------------------------------------------------------ 게임과 잇기

def odds_of(world, aid):
    """그 선택지의 성공 가능성 (희박한 선택지만 계산한다). 없으면 None."""
    from engine import battle, intrigue
    ph = world.phase
    try:
        if ph == "battle" and aid == "bt_raid":
            return battle.raid_odds(world)
        if ph == "battle" and aid == "bt_insight":
            return battle.insight_odds(world)
        if ph == "duel" and aid == "d_gamble":
            return battle.gamble_odds(world)
        if ph == "captive" and aid in ("cp_escape", "cp_wait_chance"):
            return battle.escape_odds(world)
        if ph == "siege" and aid in ("sg_letter", "sg_negotiate"):
            return intrigue.siege_talk_odds(world, aid)
        if ph == "world" and aid == "rebel":
            return intrigue.rebel_odds(world)
    except Exception:  # noqa: BLE001 — 계산이 안 되면 문제 없이 원래대로
        return None
    return None


def intercept(world, aid, choice_text, cfg):
    """희박한 선택이면 문제를 낸다. 낸 문제의 장면을 돌려주고, 아니면 None."""
    if not cfg.get("java_on", True):
        return None
    odds = odds_of(world, aid)
    if odds is None or odds >= LONG_SHOT or odds < IMPOSSIBLE:
        return None
    if world.rng.random() >= FREQ.get(cfg.get("java_freq"), 1.0):
        return None
    qs = make_quiz(world.rng, odds, cfg.get("java_topics") or [])
    world.flags["quiz"] = {"aid": aid, "text": choice_text, "phase": world.phase, "odds": round(odds, 3), "questions": qs,
                           "date": world.date}
    world.phase = "quiz"
    hard = "성공할 가망이 거의 없는 일이다." if odds < 0.06 else "가망이 희박한 일이다." if odds < 0.15 else "쉽지 않은 일이다."
    return {"scene_type": "quiz", "facts": [f"'{choice_text}' — {hard} 머리를 차갑게 하고 수를 헤아려야 한다."]}


def public_quiz(world):
    q = world.flags.get("quiz")
    if not q:
        return None
    return {"text": q["text"], "questions": [{k: v for k, v in x.items() if k not in ("answers", "explain", "_t", "task")}
                                             for x in q["questions"]]}


def answer(world, answers):
    """채점하고 결과를 정한다. 반환: (선택지 id, 결과 보고)"""
    q = world.flags.pop("quiz")
    report, scores = [], []
    pr = load_progress()
    for i, qq in enumerate(q["questions"]):
        a = answers[i] if i < len(answers) else ""
        s, marks, right = grade_one(qq, a)
        scores.append(s)
        report.append({"topic": qq["topic_label"], "score": round(s, 2), "marks": marks, "right": right,
                       "explain": qq.get("explain", ""), "kind": qq["kind"]})
        t = pr["topics"].setdefault(qq["topic"], {"n": 0, "score": 0.0})
        t["n"] += 1
        t["score"] += s
    total = sum(scores) / len(scores)
    res = result_of(total)
    pr["recent"] = (pr.get("recent", []) + [{"topic": [x["topic"] for x in q["questions"]], "score": round(total, 2), "odds": q["odds"]}])[-50:]
    _save_progress(pr)
    world.flags["java_forced"] = {"aid": q["aid"], "result": res}
    world.phase = q["phase"]
    world.log_event("java", [world.player_id], [f"Java 문제 {len(scores)}개, 점수 {round(total * 100)}점 → {res} (가능성 {q['odds']})"],
                    visibility="secret", source="학습")
    return q["aid"], q["text"], {"result": res, "score": round(total * 100), "items": report,
                                 "label": {"success": "성공", "partial": "일부만 성공", "fail": "실패"}[res]}


def take(world, aid):
    """그 행동에 걸린 결과(문제를 풀어 정해진 것)를 꺼낸다. 없으면 None."""
    f = world.flags.get("java_forced")
    if f and f["aid"] == aid:
        world.flags.pop("java_forced", None)
        return f["result"]
    return None
