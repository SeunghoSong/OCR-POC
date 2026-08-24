import { startWatcher } from './watcher.js';
import { startGitSync } from './git-sync.js';

startGitSync();
startWatcher();