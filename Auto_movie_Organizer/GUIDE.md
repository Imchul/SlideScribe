# SlideScribe — 영상 슬라이드 분석 에이전트 사용 가이드

---

## 🤖 에이전트 소개

> **에이전트 이름: SlideScribe — 영상 슬라이드 분석 에이전트**
>
> *"강의 영상을 넣으면 정리된 보고서가 나온다"*

**SlideScribe 에이전트**는 유튜브·로컬 파일 등 어떤 강의·세미나 영상이든 입력받아, 별도의 수동 작업 없이 아래 6단계를 자율적으로 수행합니다:

| 단계 | 작업 | 기술 |
|------|------|------|
| 1️⃣ Ingest | 영상·자막 수집 | yt-dlp / 로컬 파일 |
| 2️⃣ Transcribe | 음성 → 텍스트 자동 변환 | Whisper STT (faster-whisper) |
| 3️⃣ Detect | 슬라이드 전환 시점 감지 | OpenCV + pHash |
| 4️⃣ Align | 자막 ↔ 슬라이드 구간 정렬 | 시간 기반 매핑 |
| 5️⃣ Summarize | 슬라이드별 AI 요약 (한국어) | Claude (Anthropic) |
| 6️⃣ Report | 보고서 자동 생성 | MD + HTML + PDF |

각 단계는 캐시를 통해 불필요한 재처리를 방지하며, 중간 단계부터 재개하거나 특정 단계를 건너뛸 수도 있습니다.

---

## 개요

SlideScribe는 유튜브·로컬 파일 등 다양한 강의·세미나 영상을 자동으로 분석하여
**슬라이드 전환 감지 → 자막 정렬 → AI 요약 → 보고서 생성** 까지 6단계 파이프라인으로 처리합니다.

출력물:
- **`{영상제목}_report.md`** — 슬라이드 이미지 + 한국어 요약 + 원문/번역 스크립트가 담긴 마크다운 보고서
- **`{영상제목}_report.html`** — 슬라이드 이미지가 내장된 단독 공유 가능 HTML 파일
- **`{영상제목}_report.pdf`** — 인쇄·배포용 PDF (`--pdf` 플래그 사용 시)
- **`timeline.json`** — 모든 데이터를 담은 머신 리더블 타임라인

---

## 설치

```bash
# 1. 저장소 클론 후 프로젝트 루트로 이동
cd Auto_movie_Organizer

# 2. 패키지 설치 (가상환경 권장)
pip install -e .

# 3. 환경 변수 설정 (AI 요약 사용 시 필수)
export ANTHROPIC_API_KEY="sk-ant-..."
```

> **ffmpeg** 및 **yt-dlp** 가 설치되어 있어야 합니다.
> - macOS: `brew install ffmpeg yt-dlp`
> - Ubuntu: `apt install ffmpeg && pip install yt-dlp`

---

## 기본 사용법

### 유튜브 URL로 처리
```bash
ytsb run --url "https://youtube.com/watch?v=VIDEO_ID" --out ./output
```

### 로컬 파일로 처리
```bash
ytsb run --video path/to/video.mp4 --sub path/to/subs.vtt --out ./output
```

### AI 요약 없이 빠르게 실행 (슬라이드 + 스크립트만)
```bash
ytsb run --url "..." --out ./output --skip-summary
```

---

## 전체 옵션 설명

| 옵션 | 단축키 | 기본값 | 설명 |
|------|--------|--------|------|
| `--url` | `-u` | — | 처리할 유튜브 URL |
| `--video` | `-v` | — | 로컬 영상 파일 경로 |
| `--sub` | `-s` | — | 로컬 자막 파일 경로 (VTT 형식) |
| `--out` | `-o` | `./output` | 결과물 저장 디렉토리 |
| `--fps` | — | `1.0` | 슬라이드 감지용 프레임 샘플링 속도 (fps) |
| `--threshold` | `-t` | `12` | 슬라이드 전환 감도 (낮을수록 민감, 8~20 권장) |
| `--min-duration` | `-d` | `10` | 이 초(秒) 미만의 슬라이드는 이전 슬라이드에 병합 |
| `--backend` | `-b` | `anthropic` | LLM 백엔드: `anthropic` 또는 `claude_cli` |
| `--model` | `-m` | `claude-sonnet-4-20250514` | anthropic 백엔드 사용 시 모델명 |
| `--transcribe` | `-T` | `false` | 자막 없을 때 Whisper로 자동 음성 인식 실행 |
| `--whisper-model` | — | `small` | Whisper 모델 크기: `tiny` / `base` / `small` / `medium` / `large` |
| `--language` | `-l` | 자동 | Whisper 언어 힌트 (예: `ko`, `en`, `ja`) |
| `--no-cache` | — | `false` | 캐시 무시하고 전체 재처리 |
| `--skip-summary` | — | `false` | AI 요약 단계 건너뜀 |
| `--pdf` | — | `false` | HTML 외에 PDF 파일도 추가 생성 |

---

## 각 기능 상세 설명

### 1단계: Ingest (영상 수집)
유튜브 URL 또는 로컬 파일에서 영상과 자막을 가져옵니다.
- 유튜브: `pytubefix` → 실패 시 `yt-dlp`로 자동 폴백
- 자막: 한국어(ko) → 영어(en) → 자동 자막 순으로 탐색
- **캐시**: 이미 다운로드된 영상은 재다운로드하지 않습니다

### 2단계: Transcript (자막 파싱 / 자동 생성)

#### Whisper 자동 음성 인식 (`--transcribe`)
자막 파일(.vtt)이 없을 때 `--transcribe` 플래그를 사용하면 Whisper AI가 영상의 음성을 자동으로 텍스트로 변환합니다.

```bash
ytsb run --video lecture.mp4 --out ./output --transcribe
```

- **시스템 ffmpeg 불필요** — PyAV(av 패키지)로 오디오를 직접 추출
- **완전 무료** — 로컬에서 실행 (인터넷 연결 불필요, API 키 불필요)
- **최초 실행 시** 선택한 모델 가중치 파일을 자동 다운로드 (~460MB for `small`)

| 모델 | 속도 | 정확도 | 다운로드 크기 |
|------|------|--------|--------------|
| `tiny` | 매우 빠름 | 낮음 | ~75 MB |
| `base` | 빠름 | 보통 | ~145 MB |
| `small` *(기본)* | 균형 | 좋음 | ~460 MB |
| `medium` | 느림 | 높음 | ~1.5 GB |
| `large` | 매우 느림 | 최고 | ~3.1 GB |

```bash
# 한국어 영상, 정확도 우선
ytsb run --video lecture.mp4 --out ./output --transcribe --whisper-model medium --language ko

# 영어 영상, 빠른 처리
ytsb run --video lecture.mp4 --out ./output --transcribe --whisper-model base --language en
```

> 생성된 VTT 파일은 `output/download/` 에 캐시됩니다. 다음 실행 시 재사용됩니다.

### 2단계 (기본): Transcript (자막 파싱)
VTT 자막 파일을 파싱하여 시간-텍스트 쌍의 목록으로 변환합니다.
- HTML 태그 자동 제거
- 연속 중복 자막 제거

### 3단계: Slide Detection (슬라이드 감지)
영상을 초당 `--fps` 장으로 샘플링하여 pHash(Perceptual Hash)로 프레임 간 유사도를 비교합니다.
- 연속 프레임 간 해시 차이가 `--threshold` 이상이면 새 슬라이드로 판단
- 최소 3초 간격 강제 적용 (빠른 전환 노이즈 방지)
- 감지된 슬라이드 이미지를 `slides/` 폴더에 PNG로 저장
- **캐시**: `slides_cache.json`으로 재처리 방지

**팁**: 슬라이드가 너무 많이 감지되면 `--threshold`를 높이고, 너무 적으면 낮추세요.

### 4단계: Alignment (자막 정렬)
각 슬라이드의 시간 범위에 해당하는 자막 세그먼트를 매핑합니다.

#### 짧은 슬라이드 병합 (`--min-duration`)
강의 중 잠깐 나타났다 사라지는 전환 슬라이드(예: 3초짜리)는 내용이 거의 없어
AI 요약이 의미 없습니다. `--min-duration`(기본 10초) 미만 슬라이드는 **이전 슬라이드에 자동 병합**되어:
- 보고서에서 빈 슬라이드가 사라집니다
- 이전 슬라이드의 내용이 풍부해져 더 좋은 AI 요약을 생성합니다

### 5단계: Summarization (AI 요약)
Claude AI가 각 슬라이드 섹션의 스크립트를 분석하여 다음을 생성합니다:
- **제목** — 슬라이드 핵심 내용 (한국어)
- **핵심 포인트** — 2~5개 불릿 포인트 (한국어)
- **핵심 용어** — 중요 기술 용어 (3~8개)
- **한국어 번역** — 원문 스크립트의 한국어 번역

> 영문 영상도 요약은 항상 한국어로 제공됩니다.
> 스크립트는 원문과 한국어 번역 모두 포함됩니다.

- **캐시**: `summaries_cache.json`으로 API 비용 절약 (재실행 시 LLM 호출 생략)

#### LLM 백엔드 선택
| 백엔드 | 설명 | 요구사항 |
|--------|------|----------|
| `anthropic` (기본) | Anthropic Python SDK 사용 | `ANTHROPIC_API_KEY` |
| `claude_cli` | `claude` CLI 서브프로세스 사용 | claude CLI 설치 |

### 6단계: Report (보고서 생성)
두 가지 파일을 생성합니다:

#### `{영상제목}_report.md`
각 슬라이드별로 다음을 포함하는 마크다운 문서:
- 슬라이드 이미지
- 시간 범위
- 한국어 요약 (불릿 포인트)
- 핵심 용어
- 원문 스크립트 (전체)
- 한국어 번역 스크립트 (영문 영상인 경우)

#### `timeline.json`
모든 데이터를 담은 JSON 파일 (자동화/추가 가공에 활용 가능)

---

## 출력 디렉토리 구조

```
output/
├── download/                    # 캐시된 영상 + 자막 파일
│   ├── VIDEO_ID.mp4
│   └── VIDEO_ID.vtt
├── slides/                      # 슬라이드 대표 이미지
│   ├── slide_000.png
│   ├── slide_001.png
│   └── ...
├── slides_cache.json            # 슬라이드 감지 캐시
├── summaries_cache.json         # AI 요약 캐시
├── timeline.json                # 전체 타임라인 데이터
├── {영상제목}_report.md         # 마크다운 보고서
├── {영상제목}_report.html       # 단독 공유 가능 HTML (이미지 내장)
└── {영상제목}_report.pdf        # PDF (--pdf 플래그 사용 시)
```

---

## 캐시 시스템

SlideScribe는 3단계 캐시로 불필요한 재처리를 방지합니다:

| 캐시 파일 | 캐시 내용 | 무효화 시점 |
|-----------|-----------|-------------|
| `download/VIDEO_ID.mp4` | 다운로드된 영상 | 파일 삭제 시 |
| `slides_cache.json` | 슬라이드 감지 결과 | `--no-cache` 또는 파일 삭제 |
| `summaries_cache.json` | AI 요약 결과 | `--no-cache` 또는 파일 삭제 |

**캐시를 무효화해야 하는 경우:**
- `--threshold`, `--fps`, `--min-duration` 값을 변경했을 때
- LLM 요약 포맷이 바뀌었을 때 (예: 코드 업데이트 후)
- 다른 AI 모델로 재요약하고 싶을 때

```bash
# 전체 재처리 (슬라이드 감지 + AI 요약 모두)
ytsb run --url "..." --out ./output --no-cache

# AI 요약만 재처리 (summaries_cache.json 삭제 후)
rm output/summaries_cache.json
ytsb run --url "..." --out ./output
```

---

## AI 요약을 위한 ANTHROPIC_API_KEY 설정

슬라이드 요약(제목, 핵심 포인트, 한국어 번역)은 Anthropic Claude API를 사용합니다.
반드시 `ANTHROPIC_API_KEY` 환경변수를 설정해야 합니다.

```bash
# ~/.zshrc 또는 ~/.bashrc에 추가
export ANTHROPIC_API_KEY="sk-ant-..."

# 또는 실행 시 직접 지정
ANTHROPIC_API_KEY="sk-ant-..." ytsb run --url "..."
```

API 키는 [Anthropic Console](https://console.anthropic.com/) 에서 발급받을 수 있습니다.

---

## 자주 사용하는 예시

```bash
# 기본 실행 (캐시 활용)
ytsb run --url "https://youtube.com/watch?v=ABC123" --out ./output

# 자막 없는 로컬 영상 → Whisper 자동 자막 생성 후 AI 요약
ytsb run --video lecture.mp4 --out ./output --transcribe

# 한국어 강의 영상, 정확도 높게
ytsb run --video lecture.mp4 --out ./output --transcribe --whisper-model medium --language ko

# 짧은 슬라이드 병합 기준을 15초로 조정
ytsb run --url "..." --out ./output --min-duration 15

# 슬라이드 감지 민감도 높이기 (더 많은 슬라이드 감지)
ytsb run --url "..." --out ./output --threshold 8

# 전체 재처리 (설정 바꿨을 때)
ytsb run --url "..." --out ./output --no-cache

# AI 요약 없이 슬라이드 + 스크립트만 빠르게
ytsb run --url "..." --out ./output --skip-summary

# 로컬 영상 파일 처리
ytsb run --video ./lecture.mp4 --sub ./lecture.vtt --out ./output

# 버전 확인
ytsb version
```

---

## 환경 변수

| 변수 | 설명 |
|------|------|
| `ANTHROPIC_API_KEY` | Anthropic API 키 (AI 요약 기본 백엔드에 필수) |

---

## 요구사항

- Python 3.9+
- `ffmpeg` — 영상 프레임 추출
- `yt-dlp` — 유튜브 다운로드 (pytubefix 폴백)
- `ANTHROPIC_API_KEY` — AI 요약 사용 시
