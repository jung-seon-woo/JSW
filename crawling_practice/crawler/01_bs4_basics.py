"""
01. BeautifulSoup 기초 - 서버 없이 HTML 문자열로 연습

실행: uv run crawler/01_bs4_basics.py
"""

from bs4 import BeautifulSoup

html = """
<html>
  <body>
    <h1 id="title">과일 가게</h1>
    <ul class="fruits">
      <li class="fruit red" data-price="3000">사과</li>
      <li class="fruit yellow" data-price="2000">바나나</li>
      <li class="fruit red" data-price="5000">딸기</li>
    </ul>
    <a href="https://example.com" class="link">예제 링크</a>
    <p>   공백이   섞인   문장   </p>
  </body>
</html>
"""

# 1) 파싱: 문자열 -> BeautifulSoup 객체
soup = BeautifulSoup(html, "html.parser")

# 2) find: 조건에 맞는 "첫 번째" 태그 하나 (없으면 None)
h1 = soup.find("h1")
print("[find] h1 태그:", h1)
print("[find] h1 텍스트:", h1.text)
print("[find] id로 찾기:", soup.find(id="title").get_text())

# 3) find_all: 조건에 맞는 "모든" 태그 리스트
print("\n[find_all] 모든 li:")
for li in soup.find_all("li"):
    print("  -", li.get_text())

# class 로 찾을 때는 class_ (class 는 파이썬 예약어)
print("\n[find_all] class='red' 인 li:", [li.text for li in soup.find_all("li", class_="red")])

# 4) 속성(attribute) 읽기
a = soup.find("a")
print("\n[속성] href:", a["href"])           # 없으면 KeyError
print("[속성] target:", a.get("target"))      # 없으면 None (안전)
print("[속성] class:", a["class"])            # class 는 리스트로 나옴
print("[속성] 전체:", a.attrs)

# data-* 속성
for li in soup.find_all("li"):
    print(f"  {li.text}: {int(li['data-price']):,}원")

# 5) select / select_one: CSS 선택자 (실무에서 가장 많이 씀)
print("\n[select] ul.fruits > li.red :", [t.text for t in soup.select("ul.fruits > li.red")])
print("[select_one] #title :", soup.select_one("#title").text)
print("[select] 속성 선택자 li[data-price='2000'] :", soup.select_one("li[data-price='2000']").text)

# 6) 텍스트 다듬기
p = soup.find("p")
print("\n[텍스트] 그대로:", repr(p.text))
print("[텍스트] strip=True:", repr(p.get_text(strip=True)))
print("[텍스트] 공백 정리:", repr(" ".join(p.text.split())))

# 7) 트리 이동 (부모/형제)
banana = soup.find("li", string="바나나")
print("\n[이동] 바나나의 부모 태그:", banana.parent.name, banana.parent["class"])
print("[이동] 다음 형제:", banana.find_next_sibling("li").text)
print("[이동] 이전 형제:", banana.find_previous_sibling("li").text)
