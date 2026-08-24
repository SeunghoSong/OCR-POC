import 'dotenv/config';
import chokidar from 'chokidar';
import fs from 'fs/promises';
import { insertOcrRecord } from './db.js';

const watchFolder = process.env.WATCH_FOLDER;

export function startWatcher() {
  const watcher = chokidar.watch(watchFolder, {
    ignoreInitial: false,
    awaitWriteFinish: {
      stabilityThreshold: 500,
      pollInterval: 100,
    },
  });

  watcher.on('add', async (filePath) => {
    console.log(`새 파일 감지: ${filePath}`);
    try {
      const raw = await fs.readFile(filePath, 'utf-8');
      const payload = JSON.parse(raw);

      const fileName = filePath.split('/').pop().split('\\').pop();
      const match = fileName.match(/card_(\d+)_(\d+)\.json/);
      const seq = match ? match[2] : fileName;

      await insertOcrRecord(payload, seq);
      console.log(`DB 저장 완료: ${fileName}`);
    } catch (err) {
      console.error(`처리 실패 (${filePath}):`, err.message);
    }
  });

  watcher.on('error', (err) => console.error('Watcher 에러:', err));

  console.log(`감시 시작: ${watchFolder}`);
}