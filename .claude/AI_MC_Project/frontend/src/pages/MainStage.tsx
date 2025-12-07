import { useEffect, useState, useRef, useCallback } from 'react';
import { Link } from 'react-router-dom';
import HeyGenAvatar from '../components/HeyGenAvatar';
import type { HeyGenAvatarRef } from '../components/HeyGenAvatar';
import { useRealtimeSession } from '../hooks/useRealtimeSession';
import type { AppState, Chapter } from '../types';

export default function MainStage() {
  const [state, setState] = useState<AppState | null>(null);
  const [currentChapter, setCurrentChapter] = useState<Chapter | null>(null);
  const [lastSpokenScript, setLastSpokenScript] = useState<string>('');
  const avatarRef = useRef<HeyGenAvatarRef>(null);

  const handleTextResponse = useCallback((text: string) => {
    console.log('AI Response:', text);
    // When AI responds, make avatar speak
    if (avatarRef.current) {
      avatarRef.current.speak(text);
    }
  }, []);

  const {
    isConnected,
    isConnecting,
    error: sessionError,
    startSession,
    stopSession,
    updateSessionConfig,
  } = useRealtimeSession(undefined, handleTextResponse);

  // Poll backend state every second
  useEffect(() => {
    const fetchState = async () => {
      try {
        const res = await fetch('/api/state');
        if (res.ok) {
          const data: AppState = await res.json();
          setState(data);

          // Check for chapter change
          if (data.currentChapter && data.currentChapter.id !== currentChapter?.id) {
            setCurrentChapter(data.currentChapter);

            // Update AI session config and speak base script
            if (isConnected) {
              updateSessionConfig(data.currentChapter.systemInstruction);

              // Speak the base script when chapter changes
              if (data.currentChapter.baseScript !== lastSpokenScript) {
                setLastSpokenScript(data.currentChapter.baseScript);
                if (avatarRef.current) {
                  avatarRef.current.speak(data.currentChapter.baseScript);
                }
              }
            }
          }
        }
      } catch (err) {
        console.error('Failed to fetch state:', err);
      }
    };

    fetchState();
    const interval = setInterval(fetchState, 1000);
    return () => clearInterval(interval);
  }, [currentChapter?.id, isConnected, updateSessionConfig, lastSpokenScript]);

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-900 to-gray-800">
      {/* Header */}
      <header className="bg-black/30 backdrop-blur-sm border-b border-gray-700">
        <div className="max-w-7xl mx-auto px-4 py-4 flex items-center justify-between">
          <h1 className="text-2xl font-bold text-white">AI MC Stage</h1>
          <div className="flex items-center gap-4">
            <span className={`px-3 py-1 rounded-full text-sm ${
              state?.isRunning ? 'bg-green-500/20 text-green-400' : 'bg-gray-500/20 text-gray-400'
            }`}>
              {state?.isRunning ? 'LIVE' : 'STANDBY'}
            </span>
            <Link
              to="/operator"
              className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg transition"
            >
              운영자 콘솔
            </Link>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 py-8">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Avatar Section */}
          <div className="lg:col-span-2">
            <div className="bg-gray-800 rounded-xl p-6 shadow-xl">
              <HeyGenAvatar ref={avatarRef} />

              {/* Connection Controls */}
              <div className="mt-4 flex items-center gap-4">
                {!isConnected && !isConnecting && (
                  <button
                    onClick={startSession}
                    className="px-6 py-3 bg-green-600 hover:bg-green-700 text-white rounded-lg font-medium transition"
                  >
                    음성 세션 시작
                  </button>
                )}
                {isConnecting && (
                  <div className="flex items-center gap-2 text-yellow-400">
                    <div className="animate-spin h-5 w-5 border-2 border-yellow-400 border-t-transparent rounded-full"></div>
                    <span>연결 중...</span>
                  </div>
                )}
                {isConnected && (
                  <>
                    <span className="flex items-center gap-2 text-green-400">
                      <span className="h-3 w-3 bg-green-400 rounded-full animate-pulse"></span>
                      음성 세션 활성화
                    </span>
                    <button
                      onClick={stopSession}
                      className="px-4 py-2 bg-red-600 hover:bg-red-700 text-white rounded-lg text-sm transition"
                    >
                      세션 종료
                    </button>
                  </>
                )}
              </div>
              {sessionError && (
                <p className="mt-2 text-red-400 text-sm">{sessionError}</p>
              )}
            </div>
          </div>

          {/* Info Panel */}
          <div className="space-y-6">
            {/* Current Chapter */}
            <div className="bg-gray-800 rounded-xl p-6 shadow-xl">
              <h2 className="text-lg font-semibold text-white mb-4">현재 진행</h2>
              {currentChapter ? (
                <div className="space-y-3">
                  <div className="flex items-center gap-2">
                    <span className={`px-2 py-1 rounded text-xs font-medium ${
                      currentChapter.mode === 'INTERACTIVE' ? 'bg-purple-500/20 text-purple-400' :
                      currentChapter.mode === 'LISTENING' ? 'bg-blue-500/20 text-blue-400' :
                      'bg-gray-500/20 text-gray-400'
                    }`}>
                      {currentChapter.mode}
                    </span>
                  </div>
                  <h3 className="text-xl font-bold text-white">{currentChapter.title}</h3>
                  <p className="text-gray-400 text-sm leading-relaxed">
                    {currentChapter.baseScript}
                  </p>
                </div>
              ) : (
                <p className="text-gray-500">대기 중...</p>
              )}
            </div>

            {/* Playbook Overview */}
            <div className="bg-gray-800 rounded-xl p-6 shadow-xl">
              <h2 className="text-lg font-semibold text-white mb-4">진행 순서</h2>
              <div className="space-y-2">
                {state?.playbook.map((chapter) => (
                  <div
                    key={chapter.id}
                    className={`p-3 rounded-lg transition ${
                      chapter.id === currentChapter?.id
                        ? 'bg-blue-600/30 border border-blue-500'
                        : 'bg-gray-700/50'
                    }`}
                  >
                    <span className={`text-sm ${
                      chapter.id === currentChapter?.id ? 'text-blue-300 font-medium' : 'text-gray-400'
                    }`}>
                      {chapter.title}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
