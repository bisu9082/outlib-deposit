"""LaTeX 본문 처리 공통 함수. 같은 정규식을 여러 스크립트에 복제하지 않는다.
이스케이프된 \% 를 주석으로 오인하는 버그가 즉석 스크립트에서 실제로 발생했다."""
import re

def strip_comments(t):
    """주석 제거. \\% 는 주석이 아니다."""
    return re.sub(r'(?m)(?<!\\)%.*', '', t)

def plain(t):
    """매크로를 제거한 평문. 인용은 자리표시자 한 단어로 센다."""
    t = strip_comments(t)
    t = re.sub(r'\\cite[pt]?\{[^}]*\}', ' X ', t)
    t = re.sub(r'\\[a-zA-Z]+\*?(\{[^}]*\})?', ' ', t)
    return t

def words(t):
    return [w for w in plain(t).split() if any(c.isalnum() for c in w)]
