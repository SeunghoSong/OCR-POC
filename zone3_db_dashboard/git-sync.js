import { exec } from 'child_process';

const REPO_PATH = process.env.GIT_REPO_PATH;
const PULL_INTERVAL_MS = 5000;

export function startGitSync() {
  setInterval(() => {
    exec('git pull origin dev', { cwd: REPO_PATH }, (err, stdout, stderr) => {
      if (err) {
        console.error('git pull 실패:', err.message);
        return;
      }
      if (!stdout.includes('Already up to date')) {
        console.log('git pull 결과:', stdout.trim());
      }
    });
  }, PULL_INTERVAL_MS);

  console.log(`git pull(dev) 동기화 시작 (${PULL_INTERVAL_MS / 1000}초마다)`);
}