# =====================================================================
# 05. 여러 가지 파일 입출력 방법
# =====================================================================
# 기본 공식
#     with open("파일이름", "모드", encoding="utf-8") as f:
#         f.write(...)  또는  f.read()
#
#   with 를 쓰면 블록이 끝날 때 파일이 "자동으로 닫힌다" (close 깜빡해도 OK)
#
# 파일 모드 정리
# ---------------------------------------------------------------------
# | 모드 | 의미                     | 파일이 없으면 | 파일이 있으면       |
# |------|--------------------------|---------------|---------------------|
# | "r"  | 읽기 (read, 기본값)      | 에러          | 처음부터 읽기       |
# | "w"  | 쓰기 (write)             | 새로 만듦     | 내용 전부 지우고 씀 |
# | "a"  | 이어쓰기 (append)        | 새로 만듦     | 맨 뒤에 덧붙임      |
# | "x"  | 새 파일 만들기 전용      | 새로 만듦     | 에러                |
# | "b"  | 바이너리 (rb, wb 처럼)   | 이미지, 음악 등 글자가 아닌 파일 |    |
# | "+"  | 읽기+쓰기 (r+, w+)       |               |                     |
# ---------------------------------------------------------------------
# ※ 한글이 깨지지 않도록 텍스트 파일은 encoding="utf-8" 을 꼭 써 주세요!
#
# 이 프로그램은 실행하면 "file_io_practice" 폴더 안에 예제 파일들을 만듭니다.
# =====================================================================

import os
import csv
import json
import pickle
from pathlib import Path


def 제목(text):
    """구분선과 함께 제목을 출력하는 도우미 함수"""
    print("\n" + "=" * 60)
    print(f"  {text}")
    print("=" * 60)


# 예제 파일들을 모아 둘 폴더 (이 .py 파일과 같은 위치에 생성)
BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "file_io_practice")
os.makedirs(BASE, exist_ok=True)          # 폴더가 없으면 만들고, 있으면 그냥 넘어감


def path(name):
    """예제 폴더 안의 파일 경로를 만들어 주는 도우미 함수"""
    return os.path.join(BASE, name)


# ---------------------------------------------------------------------
# 1. 텍스트 파일 쓰기 : write / writelines
# ---------------------------------------------------------------------
제목("1. 텍스트 파일 쓰기 (w 모드)")

with open(path("memo.txt"), "w", encoding="utf-8") as f:
    f.write("첫 번째 줄입니다.\n")             # write 는 줄바꿈(\n)을 직접 넣어야 함
    f.write("두 번째 줄입니다.\n")
    lines = ["세 번째 줄\n", "네 번째 줄\n"]
    f.writelines(lines)                        # 리스트를 한 번에 쓰기
    print("파이썬", "print로도", "쓸 수 있어요", file=f)   # print 의 file= 옵션

print("memo.txt 작성 완료 →", path("memo.txt"))


# ---------------------------------------------------------------------
# 2. 텍스트 파일 읽기 : 4가지 방법
# ---------------------------------------------------------------------
제목("2. 텍스트 파일 읽기 (r 모드) - 4가지 방법")

# (1) read() : 파일 전체를 하나의 문자열로
with open(path("memo.txt"), "r", encoding="utf-8") as f:
    content = f.read()
print("[read()] 전체를 문자열 하나로:")
print(content)

# (2) readline() : 한 줄씩 직접 읽기 (빈 문자열이 나오면 끝)
print("[readline()] 한 줄씩:")
with open(path("memo.txt"), encoding="utf-8") as f:   # 모드 생략 시 기본값 "r"
    while True:
        line = f.readline()
        if not line:                                   # 더 이상 읽을 줄이 없음
            break
        print("  →", line.strip())                     # strip() 으로 \n 제거

# (3) readlines() : 모든 줄을 리스트로
with open(path("memo.txt"), encoding="utf-8") as f:
    all_lines = f.readlines()
print("[readlines()] 리스트로:", all_lines)

# (4) for 문으로 바로 읽기 ← 가장 추천! (큰 파일도 메모리 적게 사용)
print("[for line in f] 반복문으로:")
with open(path("memo.txt"), encoding="utf-8") as f:
    for num, line in enumerate(f, start=1):
        print(f"  {num}: {line.rstrip()}")


# ---------------------------------------------------------------------
# 3. 이어 쓰기 : a 모드
# ---------------------------------------------------------------------
제목("3. 이어 쓰기 (a 모드)")

with open(path("log.txt"), "w", encoding="utf-8") as f:
    f.write("[로그 시작]\n")
for i in range(1, 4):
    with open(path("log.txt"), "a", encoding="utf-8") as f:   # 기존 내용 유지 + 뒤에 추가
        f.write(f"{i}번째 기록 추가\n")

with open(path("log.txt"), encoding="utf-8") as f:
    print(f.read())


# ---------------------------------------------------------------------
# 4. 예외 처리 : 없는 파일을 읽을 때 / x 모드
# ---------------------------------------------------------------------
제목("4. 파일 관련 예외 처리")

try:
    with open(path("없는파일.txt"), encoding="utf-8") as f:
        f.read()
except FileNotFoundError:
    print("FileNotFoundError : 파일이 없어요!")

try:
    with open(path("memo.txt"), "x", encoding="utf-8") as f:   # 이미 있는 파일
        f.write("덮어쓰기 방지")
except FileExistsError:
    print("FileExistsError   : 이미 있는 파일이라 x 모드로 못 만들어요 (덮어쓰기 방지)")

# 파일이 있는지 미리 확인하는 방법
print("memo.txt 존재?    :", os.path.exists(path("memo.txt")))


# ---------------------------------------------------------------------
# 5. 파일 위치 이동 : tell / seek
# ---------------------------------------------------------------------
제목("5. 커서 위치 tell() / seek()")

with open(path("abc.txt"), "w", encoding="utf-8") as f:
    f.write("ABCDEFGHIJ")

with open(path("abc.txt"), "r", encoding="utf-8") as f:
    print("처음 위치 tell()   :", f.tell())
    print("3글자 읽기 read(3) :", f.read(3))
    print("현재 위치 tell()   :", f.tell())
    f.seek(0)                                          # 맨 앞으로 되돌리기
    print("seek(0) 후 read()  :", f.read())


# ---------------------------------------------------------------------
# 6. CSV 파일 (엑셀처럼 표 형태의 데이터)
# ---------------------------------------------------------------------
제목("6. CSV 파일 - csv 모듈")

students = [
    ["이름", "국어", "수학"],
    ["철수", 90, 80],
    ["영희", 85, 95],
    ["민수", 70, 88],
]

# newline="" 를 넣어야 윈도우에서 빈 줄이 생기지 않는다
# utf-8-sig 를 쓰면 엑셀로 열어도 한글이 깨지지 않는다
with open(path("scores.csv"), "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.writer(f)
    writer.writerows(students)                         # 여러 줄 한 번에 쓰기
print("scores.csv 작성 완료")

# (1) 리스트로 읽기
print("[csv.reader] 한 줄 = 리스트")
with open(path("scores.csv"), newline="", encoding="utf-8-sig") as f:
    for row in csv.reader(f):
        print("  ", row)

# (2) 딕셔너리로 읽기 (첫 줄이 키가 됨) ← 열 이름으로 접근 가능해서 편리
print("[csv.DictReader] 한 줄 = 딕셔너리")
with open(path("scores.csv"), newline="", encoding="utf-8-sig") as f:
    for row in csv.DictReader(f):
        avg = (int(row["국어"]) + int(row["수학"])) / 2   # CSV 값은 모두 문자열 → int 변환
        print(f"   {row['이름']} 평균: {avg}")


# ---------------------------------------------------------------------
# 7. JSON 파일 (딕셔너리/리스트를 그대로 저장, 웹에서 많이 사용)
# ---------------------------------------------------------------------
제목("7. JSON 파일 - json 모듈")

config = {
    "user": "철수",
    "level": 5,
    "items": ["칼", "방패"],
    "sound_on": True,
}

with open(path("config.json"), "w", encoding="utf-8") as f:
    # ensure_ascii=False → 한글 그대로 저장 / indent=2 → 보기 좋게 들여쓰기
    json.dump(config, f, ensure_ascii=False, indent=2)
print("config.json 작성 완료")

with open(path("config.json"), encoding="utf-8") as f:
    loaded = json.load(f)                              # 파일 → 딕셔너리
print("불러온 데이터     :", loaded)
print("items 의 첫 번째 :", loaded["items"][0])


# ---------------------------------------------------------------------
# 8. pickle (파이썬 객체를 통째로 저장) - 바이너리 모드 wb / rb
# ---------------------------------------------------------------------
제목("8. pickle - 파이썬 객체 그대로 저장")

game_data = {"점수": 1200, "좌표": (3, 7), "방문": {"마을", "숲"}}   # 튜플, 셋도 저장 가능

with open(path("save.pkl"), "wb") as f:                # 바이너리는 encoding 을 쓰지 않음
    pickle.dump(game_data, f)

with open(path("save.pkl"), "rb") as f:
    restored = pickle.load(f)
print("복원된 데이터     :", restored)
print("좌표 자료형       :", type(restored["좌표"]), "← JSON과 달리 튜플도 그대로!")
# ※ 남이 준 pickle 파일은 위험할 수 있으니 열지 마세요 (악성 코드 실행 가능)


# ---------------------------------------------------------------------
# 9. 바이너리 파일 복사 (이미지, 음악 등)
# ---------------------------------------------------------------------
제목("9. 바이너리 파일 읽기/쓰기")

with open(path("save.pkl"), "rb") as src, open(path("save_copy.pkl"), "wb") as dst:
    data = src.read()                                  # bytes 자료형으로 읽힘
    dst.write(data)
print("읽은 데이터 자료형:", type(data), "/ 크기:", len(data), "바이트")
print("복사본 생성 완료  : save_copy.pkl")


# ---------------------------------------------------------------------
# 10. pathlib (최신 방식) : 경로를 객체로 다루기
# ---------------------------------------------------------------------
제목("10. pathlib - 간단하고 현대적인 방법")

p = Path(BASE) / "hello.txt"                           # / 연산자로 경로 합치기
p.write_text("pathlib 으로 한 줄에 쓰기!", encoding="utf-8")   # open 없이 바로 쓰기
print("read_text()       :", p.read_text(encoding="utf-8"))
print("파일 이름 / 확장자:", p.name, "/", p.suffix)
print("존재 여부         :", p.exists())

print("\n[file_io_practice 폴더의 파일 목록]")
for file in sorted(Path(BASE).iterdir()):
    print(f"  {file.name:15} {file.stat().st_size:>5} 바이트")


print("""
[정리]
  텍스트  : open(..., "w"/"r"/"a", encoding="utf-8")  + write / read / for
  CSV     : csv.writer / csv.reader / csv.DictReader  (newline="")
  JSON    : json.dump / json.load   → 딕셔너리, 리스트 저장 (사람이 읽기 쉬움)
  pickle  : pickle.dump / pickle.load (wb/rb) → 파이썬 객체 그대로 저장
  바이너리: "rb" / "wb"  → 이미지, 음악 등
  pathlib : Path.write_text / read_text  → 짧고 간편
""")
