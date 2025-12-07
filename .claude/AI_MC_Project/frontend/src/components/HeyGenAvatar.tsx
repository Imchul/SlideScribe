import { useEffect, useRef, useImperativeHandle, forwardRef, useState } from 'react';
import StreamingAvatar, { StreamingEvents, TaskType, AvatarQuality } from '@heygen/streaming-avatar';

// 기본 스트리밍 아바타 사용 (HeyGen에서 제공)
const AVATAR_ID = 'default';

export interface HeyGenAvatarRef {
  speak: (text: string) => void;
}

interface HeyGenAvatarProps {
  onReady?: () => void;
  onError?: (error: string) => void;
}

const HeyGenAvatar = forwardRef<HeyGenAvatarRef, HeyGenAvatarProps>((props, ref) => {
  const { onReady, onError } = props;
  const videoRef = useRef<HTMLVideoElement>(null);
  const avatarRef = useRef<StreamingAvatar | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState('아바타 초기화 중...');
  const [isMuted, setIsMuted] = useState(true); // 처음에는 muted로 시작
  const [showUnmuteButton, setShowUnmuteButton] = useState(false);

  useImperativeHandle(ref, () => ({
    speak(text: string) {
      if (avatarRef.current) {
        console.log('[HeyGen] Speaking:', text);
        avatarRef.current.speak({ text, taskType: TaskType.REPEAT });
      } else {
        console.warn('[HeyGen] Avatar not ready, cannot speak');
      }
    }
  }));

  // 음소거 해제 핸들러
  const handleUnmute = () => {
    if (videoRef.current) {
      videoRef.current.muted = false;
      setIsMuted(false);
      setShowUnmuteButton(false);
    }
  };

  useEffect(() => {
    let mounted = true;

    async function init() {
      try {
        setIsLoading(true);
        setError(null);
        setStatusMessage('토큰 가져오는 중...');
        console.log('[HeyGen] Initializing avatar...');

        // Get HeyGen token from backend
        const res = await fetch('/api/getToken');
        if (!res.ok) {
          const errorText = await res.text();
          console.error('[HeyGen] Token fetch failed:', errorText);
          throw new Error('Failed to get HeyGen token');
        }
        const responseData = await res.json();
        console.log('[HeyGen] Token response:', responseData);

        // Handle different response structures
        const token = responseData.data?.token || responseData.token;
        if (!token) {
          throw new Error('No token in response');
        }

        if (!mounted) return;

        setStatusMessage('아바타 인스턴스 생성 중...');
        console.log('[HeyGen] Creating StreamingAvatar instance...');
        const avatar = new StreamingAvatar({ token });
        avatarRef.current = avatar;

        // STREAM_READY 이벤트
        avatar.on(StreamingEvents.STREAM_READY, (event: any) => {
          console.log('[HeyGen] Stream ready! Event:', event);
          if (videoRef.current && mounted) {
            const stream = event.detail || event.stream || event;
            console.log('[HeyGen] Setting video srcObject:', stream);
            videoRef.current.srcObject = stream;

            // muted 상태로 재생 시작 (autoplay 정책 우회)
            videoRef.current.muted = true;
            videoRef.current.play()
              .then(() => {
                console.log('[HeyGen] Video playback started (muted)');
                setIsLoading(false);
                setShowUnmuteButton(true); // 음소거 해제 버튼 표시
                onReady?.();
              })
              .catch((playError) => {
                console.error('[HeyGen] Video play error:', playError);
                setIsLoading(false);
                onReady?.();
              });
          }
        });

        avatar.on(StreamingEvents.STREAM_DISCONNECTED, () => {
          console.log('[HeyGen] Stream disconnected');
          if (mounted) {
            setError('Stream disconnected');
            onError?.('Stream disconnected');
          }
        });

        // 추가 이벤트 리스너
        avatar.on(StreamingEvents.AVATAR_START_TALKING, () => {
          console.log('[HeyGen] Avatar started talking');
        });

        avatar.on(StreamingEvents.AVATAR_STOP_TALKING, () => {
          console.log('[HeyGen] Avatar stopped talking');
        });

        setStatusMessage('아바타 세션 시작 중...');
        console.log('[HeyGen] Starting avatar with ID:', AVATAR_ID);

        const sessionInfo = await avatar.createStartAvatar({
          quality: AvatarQuality.Low,
          avatarName: AVATAR_ID,
        });

        console.log('[HeyGen] Avatar session started:', sessionInfo);

      } catch (err) {
        console.error('[HeyGen] Error:', err);
        if (mounted) {
          const errorMessage = err instanceof Error ? err.message : 'Failed to initialize avatar';
          setError(errorMessage);
          setIsLoading(false);
          onError?.(errorMessage);
        }
      }
    }

    init();

    return () => {
      mounted = false;
      if (avatarRef.current) {
        console.log('[HeyGen] Stopping avatar...');
        avatarRef.current.stopAvatar();
      }
    };
  }, [onReady, onError]);

  return (
    <div className="relative w-full aspect-video bg-gray-900 rounded-lg overflow-hidden">
      {isLoading && !error && (
        <div className="absolute inset-0 flex items-center justify-center">
          <div className="text-white text-center">
            <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-white mx-auto mb-4"></div>
            <p>{statusMessage}</p>
          </div>
        </div>
      )}
      {error && (
        <div className="absolute inset-0 flex items-center justify-center">
          <div className="text-red-400 text-center p-4">
            <p className="text-lg mb-2">아바타 연결 실패</p>
            <p className="text-sm">{error}</p>
            <p className="text-xs mt-2 text-gray-500">콘솔(F12)에서 자세한 로그를 확인하세요</p>
          </div>
        </div>
      )}

      {/* 음소거 해제 버튼 - 비디오 위에 오버레이 */}
      {showUnmuteButton && isMuted && (
        <div className="absolute inset-0 flex items-center justify-center bg-black/50 z-10">
          <button
            onClick={handleUnmute}
            className="px-6 py-3 bg-blue-600 hover:bg-blue-700 text-white rounded-lg font-medium transition flex items-center gap-2"
          >
            <svg xmlns="http://www.w3.org/2000/svg" className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15.536 8.464a5 5 0 010 7.072m2.828-9.9a9 9 0 010 12.728M5.586 15H4a1 1 0 01-1-1v-4a1 1 0 011-1h1.586l4.707-4.707C10.923 3.663 12 4.109 12 5v14c0 .891-1.077 1.337-1.707.707L5.586 15z" />
            </svg>
            소리 켜기
          </button>
        </div>
      )}

      <video
        ref={videoRef}
        autoPlay
        playsInline
        muted={isMuted}
        className={`w-full h-full object-cover ${isLoading || error ? 'hidden' : ''}`}
      />
    </div>
  );
});

HeyGenAvatar.displayName = 'HeyGenAvatar';

export default HeyGenAvatar;
