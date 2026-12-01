# 팀 경진대회 스타터 키트

- `TeamN/diagnoser.py`: 제출 양식. 폴더 이름은 조 번호로 (예: `Team3`)
- `samples/`: 샘플 시나리오 2개와 정답표 `scenarios.csv`
- `contest.py`: 점검·로컬 채점 프로그램 (경진대회와 같은 채점 기준·실행 방식, 자세한 내용은 파일 첫머리)

```
python contest.py check TeamN
python contest.py score TeamN samples/scenarios.csv
```

- 11/26 갱신: 제출 양식에 선택 메서드 `probs()` 추가 (경진대회 화면 그래프용, 채점에는 쓰지 않음)
- 11/30 갱신: 샘플 시나리오 2개 추가 (평가 데이터와 같은 형식, CNS 변수 전체)
