import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import type { AppState, Chapter } from '../types';

type TabType = 'live' | 'editor';

export default function OperatorConsole() {
  const [activeTab, setActiveTab] = useState<TabType>('live');
  const [state, setState] = useState<AppState | null>(null);
  const [playbook, setPlaybook] = useState<Chapter[]>([]);
  const [selectedChapter, setSelectedChapter] = useState<Chapter | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);

  // Fetch current state
  useEffect(() => {
    const fetchState = async () => {
      try {
        const res = await fetch('/api/state');
        if (res.ok) {
          const data: AppState = await res.json();
          setState(data);
        }
      } catch (err) {
        console.error('Failed to fetch state:', err);
      }
    };

    fetchState();
    const interval = setInterval(fetchState, 1000);
    return () => clearInterval(interval);
  }, []);

  // Fetch playbook
  useEffect(() => {
    const fetchPlaybook = async () => {
      try {
        const res = await fetch('/api/playbook');
        if (res.ok) {
          const data: Chapter[] = await res.json();
          setPlaybook(data);
          if (data.length > 0 && !selectedChapter) {
            setSelectedChapter(data[0]);
          }
        }
      } catch (err) {
        console.error('Failed to fetch playbook:', err);
      }
    };

    fetchPlaybook();
  }, []);

  // Control handlers
  const handleStart = async () => {
    try {
      await fetch('/api/start', { method: 'POST' });
    } catch (err) {
      console.error('Failed to start:', err);
    }
  };

  const handleNext = async () => {
    try {
      await fetch('/api/next', { method: 'POST' });
    } catch (err) {
      console.error('Failed to go next:', err);
    }
  };

  const handleStop = async () => {
    try {
      await fetch('/api/stop', { method: 'POST' });
    } catch (err) {
      console.error('Failed to stop:', err);
    }
  };

  // Editor handlers
  const handleChapterChange = (field: keyof Chapter, value: string) => {
    if (!selectedChapter) return;
    const updated = { ...selectedChapter, [field]: value };
    setSelectedChapter(updated);
    setPlaybook(playbook.map(c => c.id === updated.id ? updated : c));
  };

  const handleSavePlaybook = async () => {
    setIsSaving(true);
    setSaveMessage(null);
    try {
      const res = await fetch('/api/playbook', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(playbook),
      });
      if (res.ok) {
        setSaveMessage('저장되었습니다!');
        setTimeout(() => setSaveMessage(null), 3000);
      } else {
        setSaveMessage('저장 실패');
      }
    } catch (err) {
      setSaveMessage('저장 실패');
    } finally {
      setIsSaving(false);
    }
  };

  const currentChapter = state?.playbook.find(c => c.id === state?.currentChapterId);

  return (
    <div className="min-h-screen bg-gray-100">
      {/* Header */}
      <header className="bg-white shadow">
        <div className="max-w-7xl mx-auto px-4 py-4 flex items-center justify-between">
          <h1 className="text-2xl font-bold text-gray-900">운영자 콘솔</h1>
          <Link
            to="/"
            className="px-4 py-2 bg-gray-600 hover:bg-gray-700 text-white rounded-lg transition"
          >
            메인 스테이지
          </Link>
        </div>
      </header>

      {/* Tabs */}
      <div className="max-w-7xl mx-auto px-4 pt-6">
        <div className="flex border-b border-gray-300">
          <button
            onClick={() => setActiveTab('live')}
            className={`px-6 py-3 font-medium transition ${
              activeTab === 'live'
                ? 'text-blue-600 border-b-2 border-blue-600'
                : 'text-gray-500 hover:text-gray-700'
            }`}
          >
            Live Control
          </button>
          <button
            onClick={() => setActiveTab('editor')}
            className={`px-6 py-3 font-medium transition ${
              activeTab === 'editor'
                ? 'text-blue-600 border-b-2 border-blue-600'
                : 'text-gray-500 hover:text-gray-700'
            }`}
          >
            Playbook Editor
          </button>
        </div>
      </div>

      {/* Tab Content */}
      <div className="max-w-7xl mx-auto px-4 py-6">
        {activeTab === 'live' && (
          <LiveControlTab
            state={state}
            currentChapter={currentChapter}
            onStart={handleStart}
            onNext={handleNext}
            onStop={handleStop}
          />
        )}
        {activeTab === 'editor' && (
          <PlaybookEditorTab
            playbook={playbook}
            selectedChapter={selectedChapter}
            onSelectChapter={setSelectedChapter}
            onChapterChange={handleChapterChange}
            onSave={handleSavePlaybook}
            isSaving={isSaving}
            saveMessage={saveMessage}
          />
        )}
      </div>
    </div>
  );
}

// Live Control Tab Component
function LiveControlTab({
  state,
  currentChapter,
  onStart,
  onNext,
  onStop,
}: {
  state: AppState | null;
  currentChapter: Chapter | undefined;
  onStart: () => void;
  onNext: () => void;
  onStop: () => void;
}) {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* Control Panel */}
      <div className="bg-white rounded-xl p-6 shadow">
        <h2 className="text-lg font-semibold mb-4">진행 제어</h2>

        {/* Status */}
        <div className="mb-6">
          <span className={`inline-flex items-center gap-2 px-4 py-2 rounded-full ${
            state?.isRunning ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-gray-600'
          }`}>
            <span className={`h-3 w-3 rounded-full ${
              state?.isRunning ? 'bg-green-500 animate-pulse' : 'bg-gray-400'
            }`}></span>
            {state?.isRunning ? '진행 중' : '대기'}
          </span>
        </div>

        {/* Current Chapter Display */}
        {currentChapter && (
          <div className="mb-6 p-4 bg-blue-50 rounded-lg border border-blue-200">
            <div className="flex items-center gap-2 mb-2">
              <span className={`px-2 py-1 rounded text-xs font-medium ${
                currentChapter.mode === 'INTERACTIVE' ? 'bg-purple-100 text-purple-700' :
                currentChapter.mode === 'LISTENING' ? 'bg-blue-100 text-blue-700' :
                'bg-gray-100 text-gray-700'
              }`}>
                {currentChapter.mode}
              </span>
            </div>
            <h3 className="text-lg font-bold text-gray-900">{currentChapter.title}</h3>
            <p className="text-gray-600 text-sm mt-2">{currentChapter.baseScript}</p>
          </div>
        )}

        {/* Control Buttons */}
        <div className="flex gap-3">
          {!state?.isRunning ? (
            <button
              onClick={onStart}
              className="px-6 py-3 bg-green-600 hover:bg-green-700 text-white rounded-lg font-medium transition flex-1"
            >
              Start
            </button>
          ) : (
            <>
              <button
                onClick={onNext}
                className="px-6 py-3 bg-blue-600 hover:bg-blue-700 text-white rounded-lg font-medium transition flex-1"
              >
                Next Chapter
              </button>
              <button
                onClick={onStop}
                className="px-6 py-3 bg-red-600 hover:bg-red-700 text-white rounded-lg font-medium transition"
              >
                Stop
              </button>
            </>
          )}
        </div>

        {/* Chapter List */}
        <div className="mt-6">
          <h3 className="text-sm font-medium text-gray-500 mb-3">진행 순서</h3>
          <div className="space-y-2">
            {state?.playbook.map((chapter) => (
              <div
                key={chapter.id}
                className={`p-3 rounded-lg border transition ${
                  chapter.id === state?.currentChapterId
                    ? 'bg-blue-50 border-blue-300'
                    : 'bg-gray-50 border-gray-200'
                }`}
              >
                <span className={`text-sm ${
                  chapter.id === state?.currentChapterId ? 'text-blue-700 font-medium' : 'text-gray-600'
                }`}>
                  {chapter.title}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Logs Panel */}
      <div className="bg-white rounded-xl p-6 shadow">
        <h2 className="text-lg font-semibold mb-4">로그</h2>
        <div className="bg-gray-900 rounded-lg p-4 h-96 overflow-y-auto">
          {state?.logs.length === 0 ? (
            <p className="text-gray-500 text-sm">로그가 없습니다.</p>
          ) : (
            <div className="space-y-2">
              {state?.logs.slice().reverse().map((log, idx) => (
                <div key={idx} className="text-sm font-mono">
                  <span className="text-gray-500">
                    {new Date(log.time).toLocaleTimeString()}
                  </span>
                  <span className="text-green-400 ml-2">{log.message}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

// Playbook Editor Tab Component
function PlaybookEditorTab({
  playbook,
  selectedChapter,
  onSelectChapter,
  onChapterChange,
  onSave,
  isSaving,
  saveMessage,
}: {
  playbook: Chapter[];
  selectedChapter: Chapter | null;
  onSelectChapter: (chapter: Chapter) => void;
  onChapterChange: (field: keyof Chapter, value: string) => void;
  onSave: () => void;
  isSaving: boolean;
  saveMessage: string | null;
}) {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      {/* Chapter List */}
      <div className="bg-white rounded-xl p-6 shadow">
        <h2 className="text-lg font-semibold mb-4">챕터 목록</h2>
        <div className="space-y-2">
          {playbook.map((chapter) => (
            <button
              key={chapter.id}
              onClick={() => onSelectChapter(chapter)}
              className={`w-full text-left p-3 rounded-lg border transition ${
                selectedChapter?.id === chapter.id
                  ? 'bg-blue-50 border-blue-300'
                  : 'bg-gray-50 border-gray-200 hover:bg-gray-100'
              }`}
            >
              <span className={`text-sm ${
                selectedChapter?.id === chapter.id ? 'text-blue-700 font-medium' : 'text-gray-700'
              }`}>
                {chapter.title}
              </span>
            </button>
          ))}
        </div>
      </div>

      {/* Editor Form */}
      <div className="lg:col-span-2 bg-white rounded-xl p-6 shadow">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-lg font-semibold">편집</h2>
          <div className="flex items-center gap-3">
            {saveMessage && (
              <span className={`text-sm ${
                saveMessage.includes('성공') || saveMessage.includes('되었')
                  ? 'text-green-600'
                  : 'text-red-600'
              }`}>
                {saveMessage}
              </span>
            )}
            <button
              onClick={onSave}
              disabled={isSaving}
              className="px-6 py-2 bg-blue-600 hover:bg-blue-700 disabled:bg-blue-400 text-white rounded-lg font-medium transition"
            >
              {isSaving ? '저장 중...' : 'Save Changes'}
            </button>
          </div>
        </div>

        {selectedChapter ? (
          <div className="space-y-6">
            {/* Title */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                제목
              </label>
              <input
                type="text"
                value={selectedChapter.title}
                onChange={(e) => onChapterChange('title', e.target.value)}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              />
            </div>

            {/* Mode */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                모드
              </label>
              <select
                value={selectedChapter.mode}
                onChange={(e) => onChapterChange('mode', e.target.value)}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              >
                <option value="INTERACTIVE">INTERACTIVE</option>
                <option value="LISTENING">LISTENING</option>
                <option value="PASSIVE">PASSIVE</option>
              </select>
            </div>

            {/* Base Script */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                기본 스크립트 (Base Script)
              </label>
              <textarea
                value={selectedChapter.baseScript}
                onChange={(e) => onChapterChange('baseScript', e.target.value)}
                rows={4}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 resize-none"
              />
            </div>

            {/* System Instruction */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                AI 행동 지침 (System Instruction)
              </label>
              <textarea
                value={selectedChapter.systemInstruction}
                onChange={(e) => onChapterChange('systemInstruction', e.target.value)}
                rows={4}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 resize-none"
              />
            </div>
          </div>
        ) : (
          <div className="text-center py-12 text-gray-500">
            편집할 챕터를 선택해주세요.
          </div>
        )}
      </div>
    </div>
  );
}
