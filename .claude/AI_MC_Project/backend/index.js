const express = require('express');
const cors = require('cors');
const fs = require('fs');
const path = require('path');
const axios = require('axios');
require('dotenv').config();

const app = express();
const PORT = process.env.PORT || 3001;

// Middleware
app.use(cors());
app.use(express.json());

// Data file path (cross-platform compatible)
const DATA_DIR = path.join(__dirname, 'data');
const PLAYBOOK_PATH = path.join(DATA_DIR, 'playbook.json');

// Default playbook data
const DEFAULT_PLAYBOOK = [
  {
    id: 'chap_1',
    title: '1. 오프닝',
    mode: 'INTERACTIVE',
    baseScript: '안녕하세요, 여러분! 오늘 행사의 사회를 맡게 된 AI MC입니다. 함께 즐거운 시간 보내시길 바랍니다.',
    systemInstruction: '밝고 활기찬 톤으로 인사하며 청중의 관심을 끌어야 합니다. 자연스럽게 행사 소개로 이어가세요.'
  },
  {
    id: 'chap_2',
    title: '2. 행사 소개',
    mode: 'PASSIVE',
    baseScript: '오늘 진행될 행사에 대해 간단히 소개해 드리겠습니다. 먼저 기조연설이 있고, 이어서 패널 토론이 진행됩니다.',
    systemInstruction: '정보 전달에 집중하고, 명확하고 간결하게 설명하세요.'
  },
  {
    id: 'chap_3',
    title: '3. 기조연설',
    mode: 'LISTENING',
    baseScript: '그럼 지금부터 기조연설을 시작하겠습니다. 연사를 소개해 드립니다.',
    systemInstruction: '연사를 존경하는 톤으로 소개하고, 청중이 경청할 수 있도록 분위기를 조성하세요.'
  },
  {
    id: 'chap_4',
    title: '4. Q&A 세션',
    mode: 'INTERACTIVE',
    baseScript: '이제 질의응답 시간입니다. 궁금하신 점이 있으시면 질문해 주세요.',
    systemInstruction: '청중의 질문을 경청하고, 연사에게 질문을 전달하는 중개자 역할을 하세요.'
  },
  {
    id: 'chap_5',
    title: '5. 마무리',
    mode: 'INTERACTIVE',
    baseScript: '오늘 행사에 참석해 주셔서 감사합니다. 다음에 또 뵙겠습니다!',
    systemInstruction: '따뜻하고 감사하는 마음을 담아 마무리 인사를 하세요.'
  }
];

// State Management
let currentState = {
  currentChapterId: null,
  isRunning: false,
  logs: []
};

// Ensure data directory exists
function ensureDataDir() {
  if (!fs.existsSync(DATA_DIR)) {
    fs.mkdirSync(DATA_DIR, { recursive: true });
  }
}

// Load playbook from file
function loadPlaybook() {
  ensureDataDir();
  if (!fs.existsSync(PLAYBOOK_PATH)) {
    fs.writeFileSync(PLAYBOOK_PATH, JSON.stringify(DEFAULT_PLAYBOOK, null, 2), 'utf-8');
    return DEFAULT_PLAYBOOK;
  }
  const data = fs.readFileSync(PLAYBOOK_PATH, 'utf-8');
  return JSON.parse(data);
}

// Save playbook to file
function savePlaybook(playbook) {
  ensureDataDir();
  fs.writeFileSync(PLAYBOOK_PATH, JSON.stringify(playbook, null, 2), 'utf-8');
}

// Initialize playbook on server start
let playbook = loadPlaybook();
console.log('Playbook loaded:', playbook.length, 'chapters');

// ============ API Routes ============

// GET /api/playbook - Get all chapters
app.get('/api/playbook', (req, res) => {
  playbook = loadPlaybook(); // Always read fresh data
  res.json(playbook);
});

// POST /api/playbook - Save/Update playbook
app.post('/api/playbook', (req, res) => {
  try {
    const newPlaybook = req.body;
    if (!Array.isArray(newPlaybook)) {
      return res.status(400).json({ error: 'Playbook must be an array' });
    }
    savePlaybook(newPlaybook);
    playbook = newPlaybook;
    currentState.logs.push({
      time: new Date().toISOString(),
      message: 'Playbook updated'
    });
    res.json({ success: true, message: 'Playbook saved successfully' });
  } catch (error) {
    res.status(500).json({ error: 'Failed to save playbook' });
  }
});

// GET /api/state - Get current state
app.get('/api/state', (req, res) => {
  const currentChapter = playbook.find(c => c.id === currentState.currentChapterId);
  res.json({
    ...currentState,
    currentChapter,
    playbook
  });
});

// POST /api/start - Start the session
app.post('/api/start', (req, res) => {
  playbook = loadPlaybook();
  if (playbook.length === 0) {
    return res.status(400).json({ error: 'Playbook is empty' });
  }
  currentState.isRunning = true;
  currentState.currentChapterId = playbook[0].id;
  currentState.logs.push({
    time: new Date().toISOString(),
    message: `Session started - ${playbook[0].title}`
  });
  res.json({ success: true, state: currentState });
});

// POST /api/next - Move to next chapter
app.post('/api/next', (req, res) => {
  if (!currentState.isRunning) {
    return res.status(400).json({ error: 'Session not running' });
  }
  playbook = loadPlaybook();
  const currentIndex = playbook.findIndex(c => c.id === currentState.currentChapterId);
  if (currentIndex === -1 || currentIndex >= playbook.length - 1) {
    return res.status(400).json({ error: 'No more chapters' });
  }
  const nextChapter = playbook[currentIndex + 1];
  currentState.currentChapterId = nextChapter.id;
  currentState.logs.push({
    time: new Date().toISOString(),
    message: `Moved to - ${nextChapter.title}`
  });
  res.json({ success: true, state: currentState, chapter: nextChapter });
});

// POST /api/stop - Stop the session
app.post('/api/stop', (req, res) => {
  currentState.isRunning = false;
  currentState.currentChapterId = null;
  currentState.logs.push({
    time: new Date().toISOString(),
    message: 'Session stopped'
  });
  res.json({ success: true, state: currentState });
});

// POST /api/session - OpenAI Realtime Session (Ephemeral Token)
app.post('/api/session', async (req, res) => {
  try {
    const response = await axios.post(
      'https://api.openai.com/v1/realtime/sessions',
      {
        model: 'gpt-4o-realtime-preview-2024-12-17',
        voice: 'verse'
      },
      {
        headers: {
          'Authorization': `Bearer ${process.env.OPENAI_API_KEY}`,
          'Content-Type': 'application/json'
        }
      }
    );
    res.json(response.data);
  } catch (error) {
    console.error('OpenAI Session Error:', error.response?.data || error.message);
    res.status(500).json({ error: 'Failed to create session' });
  }
});

// GET /api/session - Also support GET for frontend compatibility
app.get('/api/session', async (req, res) => {
  try {
    const response = await axios.post(
      'https://api.openai.com/v1/realtime/sessions',
      {
        model: 'gpt-4o-realtime-preview-2024-12-17',
        voice: 'verse'
      },
      {
        headers: {
          'Authorization': `Bearer ${process.env.OPENAI_API_KEY}`,
          'Content-Type': 'application/json'
        }
      }
    );
    res.json(response.data);
  } catch (error) {
    console.error('OpenAI Session Error:', error.response?.data || error.message);
    res.status(500).json({ error: 'Failed to create session' });
  }
});

// GET /api/getToken - HeyGen Token
app.get('/api/getToken', async (req, res) => {
  try {
    // 먼저 기존 세션들을 정리
    try {
      const listResponse = await axios.get(
        'https://api.heygen.com/v1/streaming.list',
        {
          headers: {
            'x-api-key': process.env.HEYGEN_API_KEY
          }
        }
      );

      const sessions = listResponse.data?.data?.sessions || [];
      console.log('[HeyGen] Found', sessions.length, 'existing sessions');

      // 기존 세션들 모두 종료
      for (const session of sessions) {
        try {
          await axios.post(
            'https://api.heygen.com/v1/streaming.stop',
            { session_id: session.session_id },
            {
              headers: {
                'x-api-key': process.env.HEYGEN_API_KEY,
                'Content-Type': 'application/json'
              }
            }
          );
          console.log('[HeyGen] Stopped session:', session.session_id);
        } catch (stopErr) {
          console.error('[HeyGen] Failed to stop session:', session.session_id);
        }
      }
    } catch (listErr) {
      console.error('[HeyGen] Failed to list sessions:', listErr.message);
    }

    // 새 토큰 생성
    const response = await axios.post(
      'https://api.heygen.com/v1/streaming.create_token',
      {},
      {
        headers: {
          'x-api-key': process.env.HEYGEN_API_KEY,
          'Content-Type': 'application/json'
        }
      }
    );
    res.json(response.data);
  } catch (error) {
    console.error('HeyGen Token Error:', error.response?.data || error.message);
    res.status(500).json({ error: 'Failed to get HeyGen token' });
  }
});

// POST /api/cleanupHeyGen - HeyGen 세션 정리 (수동)
app.post('/api/cleanupHeyGen', async (req, res) => {
  try {
    const listResponse = await axios.get(
      'https://api.heygen.com/v1/streaming.list',
      {
        headers: {
          'x-api-key': process.env.HEYGEN_API_KEY
        }
      }
    );

    const sessions = listResponse.data?.data?.sessions || [];
    let stopped = 0;

    for (const session of sessions) {
      try {
        await axios.post(
          'https://api.heygen.com/v1/streaming.stop',
          { session_id: session.session_id },
          {
            headers: {
              'x-api-key': process.env.HEYGEN_API_KEY,
              'Content-Type': 'application/json'
            }
          }
        );
        stopped++;
      } catch (stopErr) {
        console.error('[HeyGen] Failed to stop session:', session.session_id);
      }
    }

    res.json({ success: true, message: `Stopped ${stopped} of ${sessions.length} sessions` });
  } catch (error) {
    console.error('HeyGen Cleanup Error:', error.response?.data || error.message);
    res.status(500).json({ error: 'Failed to cleanup HeyGen sessions' });
  }
});

// Start server
app.listen(PORT, () => {
  console.log(`Backend server running on http://localhost:${PORT}`);
});
