export interface Chapter {
  id: string;
  title: string;
  mode: 'INTERACTIVE' | 'LISTENING' | 'PASSIVE';
  baseScript: string;
  systemInstruction: string;
}

export interface AppState {
  currentChapterId: string | null;
  isRunning: boolean;
  logs: LogEntry[];
  currentChapter?: Chapter;
  playbook: Chapter[];
}

export interface LogEntry {
  time: string;
  message: string;
}
