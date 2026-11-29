# 저장 구조와 SQL 정리

저장은 **SQLite**로 합니다. 따로 DB 서버를 띄우지 않고, `.db` 파일 하나가 곧 데이터베이스입니다.

- 인물 하나 = 파일 하나: `saves/chars/<인물번호>.db`
- 예전 칸 저장: `saves/auto.db`, `saves/1.db` ~ `saves/5.db`
- 코드: `server/save.py`

---

## 1. 테이블 만들기 (CREATE TABLE)

```sql
CREATE TABLE meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE characters (
    id   INTEGER PRIMARY KEY,
    data TEXT NOT NULL
);

CREATE TABLE appearances (
    character_id INTEGER PRIMARY KEY REFERENCES characters(id),
    data         TEXT NOT NULL
);

CREATE TABLE relationships (
    src  INTEGER NOT NULL,
    dst  INTEGER NOT NULL,
    data TEXT NOT NULL,
    PRIMARY KEY (src, dst)
);

CREATE TABLE regions (
    id   TEXT PRIMARY KEY,
    data TEXT NOT NULL
);

CREATE TABLE events (
    id   INTEGER PRIMARY KEY,
    date INTEGER NOT NULL,
    type TEXT NOT NULL,
    data TEXT NOT NULL
);
CREATE INDEX events_date ON events(date);

CREATE TABLE chronicle (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    data TEXT NOT NULL
);
```

| 테이블 | 무엇을 담나 | 키 |
|---|---|---|
| `meta` | 세계 전체 값(날짜, 난수 상태, 플래그), 지금 장면, 목록에 보일 요약 | `key` (PK) |
| `characters` | 인물 한 명(능력치, 성격, 위치, 소속 ...) | `id` (PK) |
| `appearances` | 인물의 외모(얼굴, 수염, 흉터 ...) | `character_id` (PK이면서 FK → characters) |
| `relationships` | A가 B를 어떻게 여기나(호감, 원한, 아는 사이) | `(src, dst)` 복합 PK |
| `regions` | 고을(주인, 인구, 이웃 고을) | `id` 예: `"zhuo"` |
| `events` | 일어난 일 기록 | `id` (PK), `date`에 인덱스 |
| `chronicle` | 주인공의 연대기 | 자동 증가 `id` |

### 설계에서 고른 것과 그 까닭
- **PRIMARY KEY:** 같은 인물이 두 번 들어가지 않게 막습니다.
- **복합 PK `(src, dst)`:** 관계는 "누가 누구를"이 한 쌍으로 하나뿐입니다. 유비→관우와 관우→유비는 서로 다른 줄입니다(서로 여기는 마음이 다를 수 있음).
- **FK `REFERENCES characters(id)`:** 외모는 반드시 있는 인물의 것이어야 합니다. 외모를 따로 뗀 까닭은 장면마다 AI에게 외모만 따로 넘기기 쉽게 하려는 것입니다.
- **INDEX `events_date`:** "최근 30일 안에 일어난 일"처럼 날짜로 찾는 일이 많아서 날짜에 색인을 걸었습니다.
- **`data` 칸에 JSON 문자열:** 인물 한 명의 정보가 수십 가지이고 개발하면서 계속 늘어납니다. 칸을 하나하나 만들면 바꿀 때마다 테이블을 고쳐야 해서, 자주 찾는 키(id, date, type)만 칸으로 빼고 나머지는 JSON으로 넣었습니다. (정규화와 유연성 사이의 타협)

---

## 2. 저장하기 (INSERT)

```python
tmp = final + ".tmp"                      # ① 임시 파일에 먼저 쓴다
con = sqlite3.connect(tmp)
try:
    con.executescript(SCHEMA)             # ② 테이블 만들기
    con.executemany("INSERT INTO meta VALUES (?, ?)",
                    [(k, _j(v)) for k, v in meta.items()])        # ③ 여러 줄 한 번에
    for cid, ch in w.characters.items():
        con.execute("INSERT INTO characters VALUES (?, ?)", (cid, _j(body)))
        con.execute("INSERT INTO appearances VALUES (?, ?)", (cid, _j(app)))
    for key, r in w.relationships.items():
        a, b = key.split(">")
        con.execute("INSERT INTO relationships VALUES (?, ?, ?)", (int(a), int(b), _j(r)))
    ...
    con.execute("INSERT INTO chronicle (data) VALUES (?)", (_j(c),))  # id는 자동
    con.commit()                          # ④ 한꺼번에 확정 (트랜잭션)
finally:
    con.close()                           # ⑤ 오류가 나도 반드시 닫기
os.replace(tmp, final)                    # ⑥ 다 쓴 뒤에 진짜 파일과 바꿔치기
```

### 짚을 점
1. **`?` 자리표시자:** 값을 문자열로 이어 붙이지 않고 `?`로 넘깁니다. Java의 `PreparedStatement`와 같습니다. 이름에 따옴표(`'`)가 들어가도 깨지지 않고, SQL 주입도 막습니다.
   ```java
   PreparedStatement ps = con.prepareStatement("INSERT INTO characters VALUES (?, ?)");
   ps.setInt(1, cid);
   ps.setString(2, json);
   ps.executeUpdate();
   ```
2. **`executemany`:** 여러 줄을 한 번에 넣습니다. Java의 `addBatch()` + `executeBatch()`와 같습니다.
3. **`commit()`:** 넣은 것을 한꺼번에 확정합니다. 중간에 오류가 나면 확정되지 않습니다.
4. **`finally: con.close()`:** Java의 `try { } finally { con.close(); }`와 같고, try-with-resources로 쓰면 더 짧아집니다.
5. **임시 파일 → `os.replace`(원자적 저장):** 저장하다 컴퓨터가 꺼져도 예전 저장은 멀쩡합니다. 다 쓴 뒤에만 한 번에 바꿔치기하기 때문입니다.

---

## 3. 불러오기 (SELECT)

```sql
SELECT key, value FROM meta;
SELECT character_id, data FROM appearances;
SELECT id, data FROM characters;
SELECT src, dst, data FROM relationships;
SELECT id, data FROM regions;
SELECT data FROM events ORDER BY id;
SELECT data FROM chronicle ORDER BY id;
```

```python
con = sqlite3.connect(path)
try:
    meta = {k: json.loads(v) for k, v in con.execute("SELECT key, value FROM meta")}
    apps = {cid: json.loads(d) for cid, d in con.execute("SELECT character_id, data FROM appearances")}
    for cid, d in con.execute("SELECT id, data FROM characters"):
        ch = json.loads(d)
        ch["appearance"] = apps.get(cid, {})      # 인물과 외모를 다시 합침 (JOIN을 코드에서)
        w.characters[cid] = ch
    w.events = [json.loads(d) for (d,) in con.execute("SELECT data FROM events ORDER BY id")]
finally:
    con.close()
```

- `ORDER BY id`: 사건과 연대기가 일어난 순서대로 돌아오게 합니다.
- 인물과 외모를 SQL `JOIN` 대신 코드에서 합쳤습니다. 한 번에 다 읽어 메모리에 올리는 게임이라 이 편이 간단합니다. SQL로 쓰면 이렇습니다.
  ```sql
  SELECT c.id, c.data, a.data
  FROM characters c
  LEFT JOIN appearances a ON a.character_id = c.id;
  ```

---

## 4. 저장 목록 보기 (WHERE)

```sql
SELECT value FROM meta WHERE key = 'summary';
SELECT key, value FROM meta WHERE key IN ('world', 'summary');
```
저장 목록 화면에는 파일 전체가 아니라 요약 한 줄(이름, 날짜, 고을, 나이)만 필요합니다. 그래서 `WHERE`로 그 줄만 읽습니다.

```python
try:
    con = sqlite3.connect(os.path.join(d, fn))
    row = con.execute("SELECT value FROM meta WHERE key='summary'").fetchone()
    con.close()
    info.update(json.loads(row[0]))
except (sqlite3.Error, TypeError):     # 깨진 파일이면
    info["broken"] = True              # 목록에 "깨짐"으로 표시하고 계속
```
파일 하나가 깨져도 목록 전체가 멈추지 않도록 예외를 잡습니다.

---

## 5. 예전 저장과의 호환
- 게임이 커지면서 고을이 늘었습니다. 예전 저장을 불러오면 없는 고을을 기본값으로 채웁니다.
- 인물별 저장이 생기기 전의 칸 저장(auto, 1~5)은 처음 목록을 열 때 인물별 파일로 **복사**합니다. 원본은 건드리지 않습니다.
- `meta`에 `"version": 1`을 넣어 두어, 나중에 구조가 바뀌면 버전으로 가를 수 있게 했습니다.
