"""후한 말(184년 무렵) 관직 데이터.

- rank: 질록(秩祿). 관직의 높낮이를 가늠하는 녹봉 등급.
- appointer: 누가 임명하는가.
    "황제": 황제가 직접 / "조정": 조정(상서·삼공을 거쳐 황제 이름으로) /
    "장관 벽소": 그 관청의 장(태수·자사·장군 등)이 스스로 뽑아 씀(벽소·벽召) /
    "자칭": 스스로 칭함 / "추대": 무리가 떠받듦
- legal: "정식" / "임시"(일이 끝나면 없어지는 자리) / "비공식"
- note: 시대 변화나 주의할 점.
- 확실하지 않은 내용은 note에 '불확실'이라고 적었다. 관직은 하나의 사다리가 아니라 계통이 여럿이다.
"""

OFFICES = {
    # ---------------- 중앙
    "emperor": {"name": "황제", "branch": "중앙", "rank": "-", "appointer": "세습", "legal": "정식", "scope": "천하",
                "desc": "천하의 주인. 실제 권력은 외척과 환관에게 휘둘리고 있다."},
    "daejanggun": {"name": "대장군", "branch": "중앙·군사", "rank": "삼공보다 위", "appointer": "황제", "legal": "정식", "scope": "천하",
                   "desc": "전군을 거느리는 최고 무관. 후한에서는 주로 황후의 친족(외척)이 맡았다."},
    "taewi": {"name": "태위", "branch": "중앙", "rank": "만석(삼공)", "appointer": "황제", "legal": "정식", "scope": "천하",
              "desc": "삼공의 하나. 군사를 맡는다고 하나 후한에서는 명예직에 가깝고, 재해가 나면 책임을 지고 물러나기도 했다."},
    "sado": {"name": "사도", "branch": "중앙", "rank": "만석(삼공)", "appointer": "황제", "legal": "정식", "scope": "천하",
             "desc": "삼공의 하나. 백성과 교화를 맡는다."},
    "sagong": {"name": "사공", "branch": "중앙", "rank": "만석(삼공)", "appointer": "황제", "legal": "정식", "scope": "천하",
               "desc": "삼공의 하나. 토목과 수리를 맡는다."},
    "sangseoryeong": {"name": "상서령", "branch": "중앙", "rank": "천석", "appointer": "조정", "legal": "정식", "scope": "천하",
                      "desc": "상서대의 우두머리. 질록은 낮지만 황제의 문서를 다루어 실권이 크다."},
    "sangseo": {"name": "상서", "branch": "중앙", "rank": "육백석", "appointer": "조정", "legal": "정식", "scope": "천하",
                "desc": "상서대에서 정무 문서를 나누어 맡는 관리."},
    "jungsangsi": {"name": "중상시", "branch": "중앙·궁중", "rank": "비이천석", "appointer": "황제", "legal": "정식", "scope": "궁중",
                   "desc": "황제 곁에서 시중드는 환관의 우두머리들. 영제 때 장양·조충 등 십상시가 권세를 휘둘렀다."},
    "uirang": {"name": "의랑", "branch": "중앙", "rank": "비육백석", "appointer": "조정", "legal": "정식", "scope": "궁중",
               "desc": "황제의 자문에 응하는 낭관."},
    "nangjung": {"name": "낭중", "branch": "중앙", "rank": "비삼백석", "appointer": "조정", "legal": "정식", "scope": "궁중",
                 "desc": "궁궐을 지키고 시중드는 낭관. 효렴으로 천거된 이가 처음 받는 자리이기도 하다."},
    "ganuidaebu": {"name": "간의대부", "branch": "중앙", "rank": "육백석", "appointer": "조정", "legal": "정식", "scope": "천하",
                   "desc": "황제에게 간언하는 관직."},
    "sambo": {"name": "장관", "branch": "지방", "rank": "중이천석", "appointer": "조정", "legal": "정식", "scope": "군",
              "desc": "옛 도읍 장안 둘레 세 고을(경조윤·좌풍익·우부풍, 삼보)의 장관. 고을 이름이 곧 관직 이름이다."},
    "hanamyun": {"name": "하남윤", "branch": "지방", "rank": "중이천석", "appointer": "조정", "legal": "정식", "scope": "군",
                 "desc": "도읍 낙양이 있는 하남의 장관. 보통 태수보다 격이 높다."},
    "daejanggunyeon": {"name": "대장군 연(掾)", "branch": "속관", "rank": "비삼백석 안팎", "appointer": "장관 벽소", "legal": "정식", "scope": "대장군부",
                       "desc": "대장군부의 속관. 대장군이 직접 불러 쓴다(벽소). 이름난 선비들이 여기서 벼슬을 시작했다."},

    # ---------------- 185년 이후에 생기거나 쓰이는 자리
    "sangguk": {"name": "상국", "branch": "중앙", "rank": "삼공 위", "appointer": "황제", "legal": "정식", "scope": "천하",
                "desc": "한 초 소하·조참 이후 비워 두던 자리. 189년 동탁이 스스로 올라 조정을 쥐었다."},
    "seungsang": {"name": "승상", "branch": "중앙", "rank": "삼공을 대신함", "appointer": "황제", "legal": "정식", "scope": "천하",
                  "desc": "208년 삼공을 없애고 다시 둔 자리. 조조가 올라 조정의 모든 일을 쥐었다."},
    "taesa": {"name": "태사", "branch": "중앙", "rank": "제후왕 위", "appointer": "황제", "legal": "정식", "scope": "천하",
              "desc": "191년 동탁이 칭한 자리. 제후왕보다 위에 섰다."},
    "janggun": {"name": "장군", "branch": "군사", "rank": "삼공에 버금", "appointer": "조정", "legal": "정식", "scope": "원정군",
                "desc": "거기장군·파로장군·분무장군처럼 이름이 붙는다. 이름 앞에 '행(行)'이 붙으면 임시로 그 일을 맡는다는 뜻이다."},
    "sijung": {"name": "시중", "branch": "중앙·궁중", "rank": "비이천석", "appointer": "황제", "legal": "정식", "scope": "궁중",
               "desc": "황제 곁에서 고문에 응하는 자리."},
    "jumok": {"name": "주목", "branch": "지방", "rank": "이천석 이상", "appointer": "조정", "legal": "정식", "scope": "주",
              "desc": "188년 유언의 건의로 생긴 자리. 자사와 달리 한 주의 군사와 행정을 모두 쥐었다. 군웅할거의 씨앗이 되었다."},

    # ---------------- 지방
    "jasa": {"name": "자사", "branch": "지방", "rank": "육백석", "appointer": "조정", "legal": "정식", "scope": "주",
             "desc": "한 주의 군·국을 돌며 태수와 국상을 감찰하는 관리. 질록은 태수보다 낮지만 감찰권이 있다. "
                     "184년에는 아직 '주목(州牧)' 제도가 없다(188년에 생김)."},
    "taesu": {"name": "태수", "branch": "지방", "rank": "이천석", "appointer": "조정", "legal": "정식", "scope": "군",
              "desc": "군(郡)의 장관. 행정·재판·군사를 모두 쥐고, 속관을 직접 뽑는다."},
    "guksang": {"name": "국상", "branch": "지방", "rank": "이천석", "appointer": "조정", "legal": "정식", "scope": "국",
                "desc": "제후왕의 나라(國)를 실제로 다스리는 관리. 왕은 이름뿐이고 국상이 태수와 같은 일을 한다."},
    "gunseung": {"name": "승(丞)", "branch": "지방", "rank": "육백석", "appointer": "조정", "legal": "정식", "scope": "군·국",
                 "desc": "태수·국상을 돕는 부관. 변경의 군에서는 '장사(長史)'라 부른다."},
    "jangsa": {"name": "장사", "branch": "지방·군사", "rank": "육백석", "appointer": "조정", "legal": "정식", "scope": "군·속국",
               "desc": "변경 군이나 속국에서 태수를 돕는 관리. 군사 일을 많이 맡는다."},
    "gongjo": {"name": "공조(功曹)", "branch": "속관", "rank": "백석 안팎", "appointer": "장관 벽소", "legal": "정식", "scope": "군",
               "desc": "군의 인사를 맡는 으뜸 속관. 태수가 그 고을의 명망가를 직접 뽑아 쓴다."},
    "jubu": {"name": "주부(主簿)", "branch": "속관", "rank": "백석 안팎", "appointer": "장관 벽소", "legal": "정식", "scope": "군·주·부",
             "desc": "문서와 장부를 맡는 속관. 장관의 비서 노릇을 한다."},
    "jongsa": {"name": "종사(從事)", "branch": "속관", "rank": "백석 안팎", "appointer": "장관 벽소", "legal": "정식", "scope": "주",
               "desc": "자사 밑에서 일을 나누어 맡는 속관. 별가종사·치중종사 등이 있다."},
    "hyeonryeong": {"name": "현령", "branch": "지방", "rank": "천석~육백석", "appointer": "조정", "legal": "정식", "scope": "현",
                    "desc": "만 호가 넘는 큰 현의 장관. 작은 현은 현장(縣長)이라 한다."},
    "hyeonwi": {"name": "현위", "branch": "지방·치안", "rank": "이백석~사백석", "appointer": "조정", "legal": "정식", "scope": "현",
                "desc": "현의 도적과 치안을 맡는 관리. 전공을 세운 이에게 처음 주어지기도 했다."},
    "gunri": {"name": "군리(郡吏)", "branch": "속관", "rank": "백석 미만", "appointer": "장관 벽소", "legal": "정식", "scope": "군",
              "desc": "군 관아의 하급 관리. 서좌(書佐)로 문서를 베끼는 일부터 한다."},
    "dogu": {"name": "독우(督郵)", "branch": "속관", "rank": "백석 안팎", "appointer": "장관 벽소", "legal": "정식", "scope": "군",
             "desc": "태수를 대신해 속현을 돌며 현의 관리들을 살피는 속관. 위세가 커서 현리들이 두려워했다."},
    "hyeonjang": {"name": "현장(縣長)", "branch": "지방", "rank": "사백석~삼백석", "appointer": "조정", "legal": "정식", "scope": "현",
                  "desc": "만 호가 안 되는 작은 현의 장관. 효렴으로 낭관을 지낸 이가 흔히 처음 받는 자리다."},
    "byeolga": {"name": "별가종사(別駕從事)", "branch": "속관", "rank": "백석 안팎", "appointer": "장관 벽소", "legal": "정식", "scope": "주",
                "desc": "주의 으뜸 속관. 자사·주목이 순행할 때 따로 수레를 타고 따른다 하여 별가라 했다."},
    "chijung": {"name": "치중종사(治中從事)", "branch": "속관", "rank": "백석 안팎", "appointer": "장관 벽소", "legal": "정식", "scope": "주",
                "desc": "주의 문서와 인사를 맡는 속관. 별가와 함께 주의 살림을 꾸린다."},

    # ---------------- 군사
    "junglangjang": {"name": "중랑장", "branch": "군사", "rank": "비이천석", "appointer": "조정", "legal": "임시", "scope": "원정군",
                     "desc": "184년 황건을 치기 위해 좌·우·북중랑장을 두었다. 원정이 끝나면 거두는 임시 지휘관이다."},
    "gidoui": {"name": "기도위", "branch": "군사", "rank": "비이천석", "appointer": "조정", "legal": "정식", "scope": "기병",
               "desc": "기병을 거느리는 무관."},
    "gyowi": {"name": "교위", "branch": "군사", "rank": "비이천석", "appointer": "조정", "legal": "정식", "scope": "부대",
              "desc": "한 부대를 거느리는 무관. 북군 오교위 등 여러 종류가 있다."},
    "gunsama": {"name": "군사마", "branch": "군사", "rank": "천석", "appointer": "장관 벽소", "legal": "임시", "scope": "부대",
                "desc": "장군 밑에서 한 부(部)를 거느리는 지휘관. 장군이 뽑아 쓰고 조정에 아뢴다."},
    "gunhu": {"name": "군후(軍候)", "branch": "군사", "rank": "비육백석", "appointer": "장관 벽소", "legal": "임시", "scope": "곡(曲)",
              "desc": "부(部) 밑의 곡(曲)을 거느리는 하급 지휘관."},
    "dunjang": {"name": "둔장(屯長)", "branch": "군사", "rank": "비이백석", "appointer": "장관 벽소", "legal": "임시", "scope": "둔(屯)",
                "desc": "곡 밑의 둔을 거느리는 가장 낮은 지휘관. 백 명 안팎을 맡는다."},

    # ---------------- 비공식
    "uibyeongsu": {"name": "의용군 수령", "branch": "비공식", "rank": "-", "appointer": "추대", "legal": "비공식", "scope": "의용군",
                   "desc": "스스로 의병을 모아 이끄는 사람. 관의 인정을 받기 전까지는 벼슬이 아니다."},
    "cheongong": {"name": "천공장군", "branch": "비공식", "rank": "-", "appointer": "자칭", "legal": "비공식", "scope": "황건",
                  "desc": "장각이 스스로 칭한 칭호. 아우 장보는 지공장군, 장량은 인공장군이라 했다."},
    "jigong": {"name": "지공장군", "branch": "비공식", "rank": "-", "appointer": "자칭", "legal": "비공식", "scope": "황건", "desc": "장보의 칭호."},
    "ingong": {"name": "인공장군", "branch": "비공식", "rank": "-", "appointer": "자칭", "legal": "비공식", "scope": "황건", "desc": "장량의 칭호."},
    "geosu": {"name": "거수(渠帥)", "branch": "비공식", "rank": "-", "appointer": "장각의 임명", "legal": "비공식", "scope": "방(方)",
              "desc": "태평도 36방 각각의 우두머리. 큰 방은 만여 명, 작은 방은 육칠천 명을 거느렸다."},
}


def office_title(off):
    """'유주 탁군 태수'처럼 읽기 좋은 이름."""
    if not off:
        return ""
    base = OFFICES.get(off["pos"], {}).get("name", off["pos"])
    where = off.get("where_label") or ""
    title = off.get("title") or f"{where} {base}".strip()
    if off.get("legal") == "자칭":
        title += " (자칭)"
    elif off.get("legal") == "임시":
        title += " (임시)"
    return title
