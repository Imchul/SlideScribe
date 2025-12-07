# AI MC Project - HeyGen 아바타 디버깅

## 현재 상태
- HeyGen 아바타 컴포넌트 수정 완료
- 디버깅 로그 추가됨 (브라우저 콘솔에서 `[HeyGen]` 로그 확인)
- OpenAI Realtime -> HeyGen 연동 로직 확인 완료

## 수정된 사항
1. **HeyGenAvatar.tsx**
   - 이벤트 구조 처리 개선 (`event.detail` 또는 `event.stream`)
   - 비디오 재생 시작 메서드 추가 (`play()`)
   - 상태 메시지 표시 추가
   - 추가 이벤트 리스너 (AVATAR_START_TALKING, AVATAR_STOP_TALKING)
   - 세션 정보 로깅

2. **연동 흐름**
   ```
   OpenAI Realtime (음성 입력)
         ↓
   텍스트 응답 (response.audio_transcript.done)
         ↓
   handleTextResponse 콜백
         ↓
   avatarRef.current.speak(text)
         ↓
   HeyGen 아바타가 텍스트를 말함
   ```

## 디버깅 방법
1. 브라우저에서 http://localhost:5173 접속
2. F12 > Console 탭 열기
3. `[HeyGen]` 로그 확인:
   - `[HeyGen] Initializing avatar...`
   - `[HeyGen] Token response: {...}`
   - `[HeyGen] Creating StreamingAvatar instance...`
   - `[HeyGen] Starting avatar with ID: Wayne_20240711`
   - `[HeyGen] Stream ready!` (성공 시)
   - `[HeyGen] Error: {...}` (실패 시)

## 예상 에러 원인
1. HeyGen API 키가 유효하지 않거나 만료됨
2. HeyGen 계정의 크레딧/할당량 부족
3. SDK 버전 호환성 문제
4. 네트워크/CORS 문제

## 해결 후 테스트
1. 아바타가 화면에 표시되는지 확인
2. 운영자 콘솔에서 "Start" 버튼 클릭
3. 아바타가 첫 번째 챕터의 baseScript를 말하는지 확인
